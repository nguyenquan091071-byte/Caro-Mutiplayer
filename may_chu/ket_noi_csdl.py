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

    def lay_bang_xep_hang(self, gioi_han: int = 100) -> List[Dict[str, Any]]:
        """Lay BXH theo diem rank, doc duoc ca MySQL va kho RAM."""
        gioi_han = max(1, min(int(gioi_han), 500))
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    "SELECT ma_nguoi_choi,ten_hien_thi,bac_xep_hang,diem_xep_hang,diem_kinh_nghiem,cap_do,so_tran_thang,so_tran_thua FROM nguoi_choi ORDER BY diem_xep_hang DESC, diem_kinh_nghiem DESC, ten_hien_thi LIMIT %s",
                    (gioi_han,),
                )
                rows = cur.fetchall()
                cur.close()
        else:
            with self.khoa:
                rows = [self._chuan_hoa_ho_so(nc) for nc in self._nguoi_choi.values()]
            rows.sort(key=lambda nc: (-nc["diem_xep_hang"], -nc["diem_kinh_nghiem"], nc["ten_hien_thi"].casefold()))
            rows = rows[:gioi_han]
        for hang, row in enumerate(rows, 1):
            row["thu_hang"] = hang
        return rows

    def lay_thu_hang(self, ma_nguoi_choi: str) -> Optional[int]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT COUNT(*) + 1 FROM nguoi_choi p JOIN nguoi_choi t ON t.ma_nguoi_choi=%s WHERE p.diem_xep_hang>t.diem_xep_hang OR (p.diem_xep_hang=t.diem_xep_hang AND p.diem_kinh_nghiem>t.diem_kinh_nghiem) OR (p.diem_xep_hang=t.diem_xep_hang AND p.diem_kinh_nghiem=t.diem_kinh_nghiem AND p.ten_hien_thi<t.ten_hien_thi)",
                    (ma_nguoi_choi,),
                )
                row = cur.fetchone()
                cur.close()
                return int(row[0]) if row else None
        with self.khoa:
            ds = sorted(self._nguoi_choi.values(), key=lambda nc: (-nc["diem_xep_hang"], -nc["diem_kinh_nghiem"], nc["ten_hien_thi"].casefold()))
            return next((i for i, nc in enumerate(ds, 1) if nc["ma_nguoi_choi"] == ma_nguoi_choi), None)

    def cap_nhat_ket_qua_tran(self, ma_nguoi_thang: str, ma_nguoi_thua: str) -> None:
        """Cong XP va thong ke sau mot tran thuong hoac tran giai."""
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute("UPDATE nguoi_choi SET so_tran_thang=so_tran_thang+1, diem_kinh_nghiem=diem_kinh_nghiem+20 WHERE ma_nguoi_choi=%s", (ma_nguoi_thang,))
                if cur.rowcount == 0:
                    raise ValueError("khong tim thay nguoi thang")
                cur.execute("UPDATE nguoi_choi SET so_tran_thua=so_tran_thua+1, diem_kinh_nghiem=diem_kinh_nghiem+10 WHERE ma_nguoi_choi=%s", (ma_nguoi_thua,))
                if cur.rowcount == 0:
                    raise ValueError("khong tim thay nguoi choi")
                cur.close()
            return
        with self.khoa:
            thang = self._nguoi_choi.get(ma_nguoi_thang)
            thua = self._nguoi_choi.get(ma_nguoi_thua)
            if thang:
                thang["so_tran_thang"] += 1
                thang["diem_kinh_nghiem"] += 20
                thang["cap_do"] = min(10, thang["diem_kinh_nghiem"] // 100 + 1)
            if thua:
                thua["so_tran_thua"] += 1
                thua["diem_kinh_nghiem"] += 10
                thua["cap_do"] = min(10, thua["diem_kinh_nghiem"] // 100 + 1)

    def cap_nhat_thong_ke_tran_xep_hang(self, ma_nguoi_thang: str, ma_nguoi_thua: str) -> None:
        """Cap nhat so tran ma khong cong XP them lan nua sau khi RankXP da tinh."""
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute("UPDATE nguoi_choi SET so_tran_thang=so_tran_thang+1 WHERE ma_nguoi_choi=%s", (ma_nguoi_thang,))
                if cur.rowcount == 0:
                    raise ValueError("khong tim thay nguoi thang")
                cur.execute("UPDATE nguoi_choi SET so_tran_thua=so_tran_thua+1 WHERE ma_nguoi_choi=%s", (ma_nguoi_thua,))
                if cur.rowcount == 0:
                    raise ValueError("khong tim thay nguoi thua")
                cur.close()
            return
        with self.khoa:
            if ma_nguoi_thang in self._nguoi_choi:
                self._nguoi_choi[ma_nguoi_thang]["so_tran_thang"] += 1
            if ma_nguoi_thua in self._nguoi_choi:
                self._nguoi_choi[ma_nguoi_thua]["so_tran_thua"] += 1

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

    def cap_nhat_rank_xp(self, ma_nguoi_choi: str, bac: str, diem: int, xp: int, cap_do: int) -> None:
        """Luu cac chi so rank/XP do nghiep vu tinh vao ho so nguoi choi."""
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE nguoi_choi SET bac_xep_hang=%s, diem_xep_hang=%s, diem_kinh_nghiem=%s, cap_do=%s WHERE ma_nguoi_choi=%s",
                    (bac, diem, xp, cap_do, ma_nguoi_choi),
                )
                if cur.rowcount == 0:
                    raise ValueError("khong tim thay nguoi choi")
                cur.close()
            return
        with self.khoa:
            nguoi = self._nguoi_choi.get(ma_nguoi_choi)
            if nguoi is None:
                # Cho phep lop nghiep vu giai doan 4 chay doc lap trong RAM.
                return
            nguoi.update({"bac_xep_hang": bac, "diem_xep_hang": diem, "diem_kinh_nghiem": xp, "cap_do": cap_do})

    def cap_nhat_rank_xp_batch(self, thay_doi: Dict[str, Dict[str, Any]]) -> None:
        """Luu cap nhat rank cua hai nguoi trong mot giao dich."""
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                for ma, tt in thay_doi.items():
                    cur.execute(
                        "UPDATE nguoi_choi SET bac_xep_hang=%s, diem_xep_hang=%s, diem_kinh_nghiem=%s, cap_do=%s WHERE ma_nguoi_choi=%s",
                        (tt["bac"], tt["diem"], tt["xp"], tt["cap_do"], ma),
                    )
                    if cur.rowcount == 0:
                        raise ValueError("khong tim thay nguoi choi")
                cur.close()
            return
        with self.khoa:
            for ma in thay_doi:
                if ma in self._nguoi_choi:
                    tt = thay_doi[ma]
                    self._nguoi_choi[ma].update({"bac_xep_hang": tt["bac"], "diem_xep_hang": tt["diem"], "diem_kinh_nghiem": tt["xp"], "cap_do": tt["cap_do"]})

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
