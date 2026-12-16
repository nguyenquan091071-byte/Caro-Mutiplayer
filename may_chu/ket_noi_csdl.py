"""Quản lý kết nối CSDL MySQL (Connection Pool) và bộ lưu trữ dự phòng trên RAM."""

from contextlib import contextmanager
from datetime import datetime
import os
import threading
from typing import Any, Dict, Iterator, List, Optional


def _nap_env(duong_dan: str = ".env") -> None:
    """Nạp biến môi trường từ file .env nếu có."""
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(duong_dan)
        return
    except ImportError:
        pass

    if not os.path.exists(duong_dan):
        return
    try:
        with open(duong_dan, "r", encoding="utf-8") as f:
            for dong in f:
                dong = dong.strip()
                if not dong or dong.startswith("#") or "=" not in dong:
                    continue
                khoa, gia_tri = dong.split("=", 1)
                os.environ.setdefault(khoa.strip(), gia_tri.strip())
    except OSError:
        pass


class KhoDuLieu:
    """Tầng truy cập dữ liệu thống nhất: ưu tiên MySQL Pool, tự động lùi về RAM khi chưa có MySQL."""

    def __init__(self, buoc_in_memory: Optional[bool] = None) -> None:
        _nap_env()
        self.khoa = threading.RLock()
        self._pool = None
        self.dung_mysql = False

        if buoc_in_memory is None:
            buoc_in_memory = os.getenv("CARO_IN_MEMORY", "0") == "1"

        if not buoc_in_memory:
            self._thu_ket_noi_mysql()

        # Bộ lưu trữ RAM (dùng khi chạy test hoặc chưa cấu hình MySQL)
        self._nguoi_choi: Dict[str, Dict[str, Any]] = {}
        self._tai_khoan: Dict[str, Dict[str, Any]] = {}
        self._phien: Dict[str, Dict[str, Any]] = {}  # key: ma_bam_khoa_phien
        self._hinh_phat: Dict[str, List[Dict[str, Any]]] = {}  # key: ma_nguoi_choi

    def _thu_ket_noi_mysql(self) -> None:
        try:
            from mysql.connector import pooling  # type: ignore

            self._pool = pooling.MySQLConnectionPool(
                pool_name="caro_pool",
                pool_size=int(os.getenv("MYSQL_POOL_SIZE", "8")),
                host=os.getenv("MYSQL_HOST", "127.0.0.1"),
                port=int(os.getenv("MYSQL_PORT", "3306")),
                database=os.getenv("MYSQL_DATABASE", "caro_multiplayer"),
                user=os.getenv("MYSQL_USER", "root"),
                password=os.getenv("MYSQL_PASSWORD", ""),
                charset="utf8mb4",
                autocommit=False,
            )
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute("SELECT 1")
                cur.fetchone()
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tai_khoan (
                        ma_nguoi_choi CHAR(36) PRIMARY KEY,
                        ten_dang_nhap VARCHAR(30) NOT NULL UNIQUE,
                        mat_khau_bam VARCHAR(128) NOT NULL,
                        muoi_bam VARCHAR(32) NOT NULL,
                        ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi)
                    ) ENGINE=InnoDB
                    """
                )
                cur.close()
            self.dung_mysql = True
        except Exception as loi:
            self._pool = None
            self.dung_mysql = False
            print(f"[CSDL] Chưa kết nối được MySQL ({loi}). Chạy ở chế độ RAM nội bộ.")

    @contextmanager
    def ket_noi(self) -> Iterator[Any]:
        if not self._pool:
            raise RuntimeError("MySQL Pool chưa được khởi tạo")
        conn = self._pool.get_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # --- Nghiệp vụ Người chơi & Phiên (MOD-01) ---
    def tao_nguoi_choi(self, ma_nguoi_choi: str, ten_hien_thi: str) -> Dict[str, Any]:
        hien_tai = datetime.now()
        ho_so = {
            "ma_nguoi_choi": ma_nguoi_choi,
            "ten_hien_thi": ten_hien_thi,
            "bac_xep_hang": "E",
            "diem_xep_hang": 0,
            "diem_kinh_nghiem": 0,
            "cap_do": 1,
            "so_tran_thang": 0,
            "so_tran_thua": 0,
            "hinh_phat": None,
        }
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO nguoi_choi (ma_nguoi_choi, ten_hien_thi, lan_cuoi_hoat_dong)
                    VALUES (%s, %s, %s)
                    """,
                    (ma_nguoi_choi, ten_hien_thi, hien_tai),
                )
                cur.close()
            return ho_so

        with self.khoa:
            for nc in self._nguoi_choi.values():
                if nc["ten_hien_thi"].lower() == ten_hien_thi.lower():
                    raise ValueError("DUPLICATE_NAME")
            self._nguoi_choi[ma_nguoi_choi] = {**ho_so, "lan_cuoi_hoat_dong": hien_tai}
            return dict(ho_so)

    def tim_nguoi_choi_theo_ten(self, ten_hien_thi: str) -> Optional[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    """
                    SELECT ma_nguoi_choi, ten_hien_thi, bac_xep_hang, diem_xep_hang,
                           diem_kinh_nghiem, cap_do, so_tran_thang, so_tran_thua
                    FROM nguoi_choi WHERE LOWER(ten_hien_thi) = LOWER(%s)
                    """,
                    (ten_hien_thi,),
                )
                row = cur.fetchone()
                cur.close()
                return row

        with self.khoa:
            for nc in self._nguoi_choi.values():
                if nc["ten_hien_thi"].lower() == ten_hien_thi.lower():
                    return self._chuan_hoa_ho_so(nc)
            return None

    def lay_nguoi_choi(self, ma_nguoi_choi: str) -> Optional[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    """
                    SELECT ma_nguoi_choi, ten_hien_thi, bac_xep_hang, diem_xep_hang,
                           diem_kinh_nghiem, cap_do, so_tran_thang, so_tran_thua
                    FROM nguoi_choi WHERE ma_nguoi_choi = %s
                    """,
                    (ma_nguoi_choi,),
                )
                row = cur.fetchone()
                cur.close()
                if row:
                    row["hinh_phat"] = self.lay_hinh_phat_hieu_luc(ma_nguoi_choi)
                return row

        with self.khoa:
            nc = self._nguoi_choi.get(ma_nguoi_choi)
            if not nc:
                return None
            ho_so = self._chuan_hoa_ho_so(nc)
            ho_so["hinh_phat"] = self.lay_hinh_phat_hieu_luc(ma_nguoi_choi)
            return ho_so

    def cap_nhat_ten_hien_thi(self, ma_nguoi_choi: str, ten_moi: str) -> None:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE nguoi_choi SET ten_hien_thi = %s, lan_cuoi_hoat_dong = NOW() WHERE ma_nguoi_choi = %s",
                    (ten_moi, ma_nguoi_choi),
                )
                cur.close()
            return

        with self.khoa:
            for ma, nc in self._nguoi_choi.items():
                if ma != ma_nguoi_choi and nc["ten_hien_thi"].lower() == ten_moi.lower():
                    raise ValueError("DUPLICATE_NAME")
            if ma_nguoi_choi in self._nguoi_choi:
                self._nguoi_choi[ma_nguoi_choi]["ten_hien_thi"] = ten_moi
                self._nguoi_choi[ma_nguoi_choi]["lan_cuoi_hoat_dong"] = datetime.now()

    def tao_tai_khoan(
        self,
        ma_nguoi_choi: str,
        ten_dang_nhap: str,
        ten_hien_thi: str,
        mat_khau_bam: str,
        muoi_bam: str,
    ) -> Dict[str, Any]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO nguoi_choi (ma_nguoi_choi, ten_hien_thi) VALUES (%s, %s)",
                    (ma_nguoi_choi, ten_hien_thi),
                )
                cur.execute(
                    """
                    INSERT INTO tai_khoan
                        (ma_nguoi_choi, ten_dang_nhap, mat_khau_bam, muoi_bam)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (ma_nguoi_choi, ten_dang_nhap, mat_khau_bam, muoi_bam),
                )
                cur.close()
            return self.lay_nguoi_choi(ma_nguoi_choi) or {}

        with self.khoa:
            key = ten_dang_nhap.lower()
            if key in self._tai_khoan:
                raise ValueError("DUPLICATE_USERNAME")
            ho_so = self.tao_nguoi_choi(ma_nguoi_choi, ten_hien_thi)
            self._tai_khoan[key] = {
                "ma_nguoi_choi": ma_nguoi_choi,
                "ten_dang_nhap": ten_dang_nhap,
                "mat_khau_bam": mat_khau_bam,
                "muoi_bam": muoi_bam,
            }
            return ho_so

    def tim_tai_khoan(self, ten_dang_nhap: str) -> Optional[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    """
                    SELECT ma_nguoi_choi, ten_dang_nhap, mat_khau_bam, muoi_bam
                    FROM tai_khoan
                    WHERE LOWER(ten_dang_nhap) = LOWER(%s)
                    LIMIT 1
                    """,
                    (ten_dang_nhap,),
                )
                row = cur.fetchone()
                cur.close()
                return row

        with self.khoa:
            tk = self._tai_khoan.get(ten_dang_nhap.lower())
            return dict(tk) if tk else None

    def luu_phien_dang_nhap(
        self,
        ma_phien: str,
        ma_nguoi_choi: str,
        ma_bam_khoa_phien: str,
        het_han_luc: datetime,
    ) -> None:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO phien_dang_nhap (ma_phien, ma_nguoi_choi, ma_bam_khoa_phien, het_han_luc)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (ma_phien, ma_nguoi_choi, ma_bam_khoa_phien, het_han_luc),
                )
                cur.close()
            return

        with self.khoa:
            self._phien[ma_bam_khoa_phien] = {
                "ma_phien": ma_phien,
                "ma_nguoi_choi": ma_nguoi_choi,
                "ma_bam_khoa_phien": ma_bam_khoa_phien,
                "het_han_luc": het_han_luc,
            }

    def tim_phien_theo_bam(self, ma_bam_khoa_phien: str) -> Optional[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    """
                    SELECT ma_phien, ma_nguoi_choi, ma_bam_khoa_phien, het_han_luc
                    FROM phien_dang_nhap
                    WHERE ma_bam_khoa_phien = %s AND het_han_luc > NOW()
                    """,
                    (ma_bam_khoa_phien,),
                )
                row = cur.fetchone()
                cur.close()
                return row

        with self.khoa:
            phien = self._phien.get(ma_bam_khoa_phien)
            if not phien or phien["het_han_luc"] <= datetime.now():
                return None
            return dict(phien)

    def cap_nhat_hoat_dong(self, ma_nguoi_choi: str) -> None:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE nguoi_choi SET lan_cuoi_hoat_dong = NOW() WHERE ma_nguoi_choi = %s",
                    (ma_nguoi_choi,),
                )
                cur.close()
            return

        with self.khoa:
            if ma_nguoi_choi in self._nguoi_choi:
                self._nguoi_choi[ma_nguoi_choi]["lan_cuoi_hoat_dong"] = datetime.now()

    def lay_hinh_phat_hieu_luc(self, ma_nguoi_choi: str) -> Optional[Dict[str, Any]]:
        hien_tai = datetime.now()
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    """
                    SELECT cam_den_luc, bat_buoc_dau_thuong
                    FROM v_bi_cam_rank
                    WHERE ma_nguoi_choi = %s
                    LIMIT 1
                    """,
                    (ma_nguoi_choi,),
                )
                row = cur.fetchone()
                cur.close()
                if not row:
                    return None
                con_lai = max(0, int((row["cam_den_luc"] - hien_tai).total_seconds()))
                return {
                    "con_lai_giay": con_lai,
                    "bat_buoc_dau_thuong": bool(row["bat_buoc_dau_thuong"]),
                }

        with self.khoa:
            ds = self._hinh_phat.get(ma_nguoi_choi, [])
            for hp in ds:
                if hp.get("go_luc") is not None:
                    continue
                if hp["cam_den_luc"] > hien_tai or hp.get("bat_buoc_dau_thuong"):
                    con_lai = max(0, int((hp["cam_den_luc"] - hien_tai).total_seconds()))
                    return {
                        "con_lai_giay": con_lai,
                        "bat_buoc_dau_thuong": bool(hp.get("bat_buoc_dau_thuong", False)),
                    }
            return None

    def _chuan_hoa_ho_so(self, nc: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "ma_nguoi_choi": nc["ma_nguoi_choi"],
            "ten_hien_thi": nc["ten_hien_thi"],
            "bac_xep_hang": nc["bac_xep_hang"],
            "diem_xep_hang": nc["diem_xep_hang"],
            "diem_kinh_nghiem": nc["diem_kinh_nghiem"],
            "cap_do": nc["cap_do"],
            "so_tran_thang": nc["so_tran_thang"],
            "so_tran_thua": nc["so_tran_thua"],
            "hinh_phat": None,
        }
