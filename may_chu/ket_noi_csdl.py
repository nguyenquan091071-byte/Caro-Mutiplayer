"""Quản lý kết nối CSDL MySQL (Connection Pool) và bộ lưu trữ dự phòng trên RAM."""

from contextlib import contextmanager
from datetime import datetime, timedelta
import os
import threading
from typing import Any, Dict, Iterator, List, Optional, Tuple
import uuid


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
        self._tai_khoan: Dict[str, Dict[str, Any]] = {}  # key: ten_dang_nhap.lower()
        self._phien: Dict[str, Dict[str, Any]] = {}  # key: ma_bam_khoa_phien
        self._hinh_phat: Dict[str, List[Dict[str, Any]]] = {}  # key: ma_nguoi_choi
        self._lich_su_diem_rank: List[Dict[str, Any]] = []
        self._lich_su_xp: List[Dict[str, Any]] = []
        self._lich_su_cap_dau: List[Tuple[str, str, Optional[str], datetime]] = []
        self._giai_dau: Dict[str, Dict[str, Any]] = {}
        self._giai_dau_nguoi: Dict[str, Dict[str, Dict[str, Any]]] = {}  # ma_giai -> ma_nguoi -> row
        self._giai_dau_bang: Dict[int, Dict[str, Any]] = {}
        self._giai_dau_tran: Dict[str, Dict[str, Any]] = {}
        self._dem_ma_bang = 0
        self._cache_bac_rank: Optional[List[Dict[str, Any]]] = None
        self._cache_cap_do: Optional[List[int]] = None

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

    # --- Tài khoản đăng nhập / đăng ký ---
    def tao_tai_khoan(
        self,
        ma_nguoi_choi: str,
        ten_dang_nhap: str,
        ten_hien_thi: str,
        mat_khau_bam: str,
        muoi_bam: str,
    ) -> Dict[str, Any]:
        """Tạo mới người chơi và tài khoản đăng nhập tương ứng."""
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO nguoi_choi (ma_nguoi_choi, ten_hien_thi) VALUES (%s, %s)",
                    (ma_nguoi_choi, ten_hien_thi),
                )
                cur.execute(
                    "INSERT INTO tai_khoan (ma_nguoi_choi, ten_dang_nhap, mat_khau_bam, muoi_bam) VALUES (%s, %s, %s, %s)",
                    (ma_nguoi_choi, ten_dang_nhap, mat_khau_bam, muoi_bam),
                )
                cur.close()
            return self.lay_nguoi_choi(ma_nguoi_choi) or {}

        with self.khoa:
            ho_so = self.tao_nguoi_choi(ma_nguoi_choi, ten_hien_thi)
            self._tai_khoan[ten_dang_nhap.lower()] = {
                "ma_nguoi_choi": ma_nguoi_choi,
                "ten_dang_nhap": ten_dang_nhap,
                "mat_khau_bam": mat_khau_bam,
                "muoi_bam": muoi_bam,
            }
            return ho_so

    def tim_tai_khoan(self, ten_dang_nhap: str) -> Optional[Dict[str, Any]]:
        """Tìm tài khoản theo tên đăng nhập (không phân biệt hoa thường)."""
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    "SELECT ma_nguoi_choi, ten_dang_nhap, mat_khau_bam, muoi_bam FROM tai_khoan WHERE LOWER(ten_dang_nhap) = LOWER(%s) LIMIT 1",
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

    def ap_dung_hinh_phat_roi_tran(
        self, ma_nguoi_choi: str, ma_tran: Optional[str] = None, giay_cam: int = 30
    ) -> None:
        """Ghi nhận hình phạt rời trận với người: cấm xếp hạng `giay_cam` giây và bắt buộc đấu 1 trận thường."""
        hien_tai = datetime.now()
        cam_den = hien_tai + timedelta(seconds=giay_cam)
        ma_hp = str(uuid.uuid4())
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO hinh_phat (ma_hinh_phat, ma_nguoi_choi, ma_tran, cam_den_luc, bat_buoc_dau_thuong)
                    VALUES (%s, %s, %s, %s, 1)
                    """,
                    (ma_hp, ma_nguoi_choi, ma_tran, cam_den),
                )
                cur.close()
            return

        with self.khoa:
            self._hinh_phat.setdefault(ma_nguoi_choi, []).append(
                {
                    "ma_hinh_phat": ma_hp,
                    "ma_nguoi_choi": ma_nguoi_choi,
                    "ma_tran": ma_tran,
                    "cam_den_luc": cam_den,
                    "bat_buoc_dau_thuong": True,
                    "go_luc": None,
                }
            )

    def go_hinh_phat_dau_thuong(self, ma_nguoi_choi: str) -> None:
        """Gỡ yêu cầu bắt buộc đấu thường sau khi người chơi hoàn thành 1 trận Đấu thường bình thường."""
        hien_tai = datetime.now()
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    UPDATE hinh_phat
                    SET bat_buoc_dau_thuong = 0,
                        go_luc = CASE WHEN cam_den_luc <= %s THEN %s ELSE go_luc END
                    WHERE ma_nguoi_choi = %s AND go_luc IS NULL AND bat_buoc_dau_thuong = 1
                    """,
                    (hien_tai, hien_tai, ma_nguoi_choi),
                )
                cur.close()
            return

        with self.khoa:
            for hp in self._hinh_phat.get(ma_nguoi_choi, []):
                if hp.get("go_luc") is None and hp.get("bat_buoc_dau_thuong"):
                    hp["bat_buoc_dau_thuong"] = False
                    if hp["cam_den_luc"] <= hien_tai:
                        hp["go_luc"] = hien_tai

    # --- Cấu hình Rank/XP (MOD-05) ---
    def lay_bac_rank(self) -> List[Dict[str, Any]]:
        if self._cache_bac_rank is not None:
            return self._cache_bac_rank
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute("SELECT bac, diem_toi_thieu, diem_thang, diem_thua FROM bac_rank ORDER BY diem_toi_thieu")
                rows = cur.fetchall()
                cur.close()
            self._cache_bac_rank = rows
            return rows
        self._cache_bac_rank = [
            {"bac": "E", "diem_toi_thieu": 0, "diem_thang": 5, "diem_thua": 3},
            {"bac": "D", "diem_toi_thieu": 250, "diem_thang": 10, "diem_thua": 5},
            {"bac": "C", "diem_toi_thieu": 500, "diem_thang": 15, "diem_thua": 7},
            {"bac": "B", "diem_toi_thieu": 750, "diem_thang": 20, "diem_thua": 10},
            {"bac": "A", "diem_toi_thieu": 1000, "diem_thang": 30, "diem_thua": 15},
        ]
        return self._cache_bac_rank

    def lay_nguong_cap_do(self) -> List[int]:
        if self._cache_cap_do is not None:
            return self._cache_cap_do
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute("SELECT xp_toi_thieu FROM cap_do ORDER BY xp_toi_thieu")
                rows = [r[0] for r in cur.fetchall()]
                cur.close()
            self._cache_cap_do = rows
            return rows
        self._cache_cap_do = [0, 100, 200, 300, 400, 500, 600, 700, 800, 900]
        return self._cache_cap_do

    def _bac_tu_diem(self, diem: int) -> str:
        bac = "E"
        for row in self.lay_bac_rank():
            if diem >= row["diem_toi_thieu"]:
                bac = row["bac"]
        return bac

    def _cap_tu_xp(self, xp: int) -> int:
        cap = 1
        for i, nguong in enumerate(self.lay_nguong_cap_do(), start=1):
            if xp >= nguong:
                cap = i
        return cap

    def lay_bang_xep_hang(self, so_luong: int = 50) -> List[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    """
                    SELECT ma_nguoi_choi, ten_hien_thi, bac_xep_hang, diem_xep_hang,
                           diem_kinh_nghiem, cap_do, so_tran_thang, so_tran_thua
                    FROM nguoi_choi
                    ORDER BY diem_xep_hang DESC, diem_kinh_nghiem DESC
                    LIMIT %s
                    """,
                    (so_luong,),
                )
                rows = cur.fetchall()
                cur.close()
            for i, row in enumerate(rows, start=1):
                row["thu_hang"] = i
            return rows
        with self.khoa:
            ds = sorted(
                self._nguoi_choi.values(),
                key=lambda n: (n["diem_xep_hang"], n["diem_kinh_nghiem"]),
                reverse=True,
            )[:so_luong]
            return [
                {**self._chuan_hoa_ho_so(nc), "thu_hang": i}
                for i, nc in enumerate(ds, start=1)
            ]

    def lay_hang_xep_hang(self, ma_nguoi_choi: str) -> Optional[int]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT diem_xep_hang, diem_kinh_nghiem FROM nguoi_choi WHERE ma_nguoi_choi=%s",
                    (ma_nguoi_choi,),
                )
                row = cur.fetchone()
                cur.close()
            if not row:
                return None
            diem, xp = row
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT COUNT(*) FROM nguoi_choi WHERE diem_xep_hang>%s OR (diem_xep_hang=%s AND diem_kinh_nghiem>%s)",
                    (diem, diem, xp),
                )
                n = cur.fetchone()[0]
                cur.close()
            return n + 1
        with self.khoa:
            nc = self._nguoi_choi.get(ma_nguoi_choi)
            if not nc:
                return None
            diem, xp = nc["diem_xep_hang"], nc["diem_kinh_nghiem"]
            n = sum(
                1
                for k in self._nguoi_choi.values()
                if (k["diem_xep_hang"], k["diem_kinh_nghiem"]) > (diem, xp)
            )
            return n + 1

    def _tinh_chenh_rank_va_xp(
        self,
        bac_truoc: str,
        che_do: str,
        ket_qua_rieng: str,
        vuot_gioi_han_24h: bool = False,
    ) -> Tuple[int, int]:
        """Tính chênh lệch điểm Rank và XP theo chế độ đấu & giới hạn 3 ván/24h."""
        if che_do == "may" or vuot_gioi_han_24h:
            return 0, 0
        chenh_rank = 0
        if che_do in ("xep_hang", "giai"):
            cfg = next((r for r in self.lay_bac_rank() if r["bac"] == bac_truoc), None)
            if cfg:
                if ket_qua_rieng == "thang":
                    chenh_rank = cfg["diem_thang"]
                elif ket_qua_rieng == "thua":
                    chenh_rank = -cfg["diem_thua"]
        chenh_xp = {"thang": 30, "hoa": 15, "thua": 10}.get(ket_qua_rieng, 0)
        return chenh_rank, chenh_xp

    def _da_vuot_3_van_24h(self, ma_1: str, ma_2: Optional[str]) -> bool:
        if not ma_2:
            return False
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT so_van FROM v_cap_dau_rank_24h WHERE nguoi_1=%s AND nguoi_2=%s LIMIT 1",
                    (ma_1, ma_2),
                )
                row = cur.fetchone()
                cur.close()
                return bool(row and row[0] >= 3)
        moc = datetime.now() - timedelta(hours=24)
        cap = tuple(sorted((ma_1, ma_2)))
        with self.khoa:
            so_van = sum(
                1
                for n1, n2, _mt, luc in self._lich_su_cap_dau
                if (n1, n2) == cap and luc >= moc
            )
            return so_van >= 3

    def cap_nhat_diem_sau_tran(
        self,
        ma_nguoi_choi: str,
        che_do: str,
        ket_qua_rieng: str,
        ma_tran: Optional[str],
        ly_do_ket_thuc: Optional[str] = None,
        doi_thu: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Cộng/trừ Rank & XP sau một trận. ket_qua_rieng: 'thang'|'thua'|'hoa'."""
        if ket_qua_rieng not in ("thang", "thua", "hoa"):
            raise ValueError("ket_qua_rieng phải là thang/thua/hoa.")
        # Đấu với Bot không tính Rank, XP hay thành tích Thắng/Thua
        if che_do == "may":
            return self.lay_nguoi_choi(ma_nguoi_choi)

        vuot_24h = che_do == "xep_hang" and self._da_vuot_3_van_24h(ma_nguoi_choi, doi_thu)

        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    "SELECT diem_xep_hang, diem_kinh_nghiem, bac_xep_hang, cap_do, so_tran_thang, so_tran_thua FROM nguoi_choi WHERE ma_nguoi_choi=%s",
                    (ma_nguoi_choi,),
                )
                nc = cur.fetchone()
                if not nc:
                    cur.close()
                    return None
                diem_truoc, xp_truoc, bac_truoc = nc["diem_xep_hang"], nc["diem_kinh_nghiem"], nc["bac_xep_hang"]
                thang = 1 if ket_qua_rieng == "thang" else 0
                thua = 1 if ket_qua_rieng == "thua" else 0
                chenh_rank, chenh_xp = self._tinh_chenh_rank_va_xp(bac_truoc, che_do, ket_qua_rieng, vuot_24h)
                diem_sau = max(0, diem_truoc + chenh_rank)
                bac_sau = self._bac_tu_diem(diem_sau)
                xp_sau = xp_truoc + chenh_xp
                cap_sau = self._cap_tu_xp(xp_sau)
                cur.execute(
                    "UPDATE nguoi_choi SET diem_xep_hang=%s, diem_kinh_nghiem=%s, bac_xep_hang=%s, cap_do=%s, so_tran_thang=so_tran_thang+%s, so_tran_thua=so_tran_thua+%s WHERE ma_nguoi_choi=%s",
                    (diem_sau, xp_sau, bac_sau, cap_sau, thang, thua, ma_nguoi_choi),
                )
                if chenh_rank:
                    if ket_qua_rieng == "thua" and ly_do_ket_thuc == "mat_ket_noi":
                        ly_do = "thua_do_mat_ket_noi"
                    else:
                        ly_do = ket_qua_rieng
                    cur.execute(
                        "INSERT INTO lich_su_diem_rank (ma_nguoi_choi, ma_tran, ly_do, chenh_lech, diem_truoc, diem_sau, bac_truoc, bac_sau) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                        (ma_nguoi_choi, ma_tran, ly_do, chenh_rank, diem_truoc, diem_sau, bac_truoc, bac_sau),
                    )
                if chenh_xp:
                    cur.execute(
                        "INSERT INTO lich_su_xp (ma_nguoi_choi, ma_tran, chenh_lech, kinh_nghiem_sau, cap_do_sau) VALUES (%s,%s,%s,%s,%s)",
                        (ma_nguoi_choi, ma_tran, chenh_xp, xp_sau, cap_sau),
                    )
                cur.close()
            return self.lay_nguoi_choi(ma_nguoi_choi)

        with self.khoa:
            nc = self._nguoi_choi.get(ma_nguoi_choi)
            if not nc:
                return None
            diem_truoc, xp_truoc, bac_truoc = nc["diem_xep_hang"], nc["diem_kinh_nghiem"], nc["bac_xep_hang"]
            thang = 1 if ket_qua_rieng == "thang" else 0
            thua = 1 if ket_qua_rieng == "thua" else 0
            chenh_rank, chenh_xp = self._tinh_chenh_rank_va_xp(bac_truoc, che_do, ket_qua_rieng, vuot_24h)
            diem_sau = max(0, diem_truoc + chenh_rank)
            bac_sau = self._bac_tu_diem(diem_sau)
            xp_sau = xp_truoc + chenh_xp
            cap_sau = self._cap_tu_xp(xp_sau)
            nc["diem_xep_hang"] = diem_sau
            nc["diem_kinh_nghiem"] = xp_sau
            nc["bac_xep_hang"] = bac_sau
            nc["cap_do"] = cap_sau
            nc["so_tran_thang"] += thang
            nc["so_tran_thua"] += thua
            if che_do == "xep_hang" and not vuot_24h and doi_thu:
                cap = tuple(sorted((ma_nguoi_choi, doi_thu)))
                if not any(
                    n1 == cap[0] and n2 == cap[1] and mt == ma_tran
                    for n1, n2, mt, _ in self._lich_su_cap_dau
                ):
                    self._lich_su_cap_dau.append((cap[0], cap[1], ma_tran, datetime.now()))
            if chenh_rank:
                if ket_qua_rieng == "thua" and ly_do_ket_thuc == "mat_ket_noi":
                    ly_do = "thua_do_mat_ket_noi"
                else:
                    ly_do = ket_qua_rieng
                self._lich_su_diem_rank.append(
                    {
                        "ma_nguoi_choi": ma_nguoi_choi,
                        "ma_tran": ma_tran,
                        "ly_do": ly_do,
                        "chenh_lech": chenh_rank,
                        "diem_truoc": diem_truoc,
                        "diem_sau": diem_sau,
                        "bac_truoc": bac_truoc,
                        "bac_sau": bac_sau,
                    }
                )
            if chenh_xp:
                self._lich_su_xp.append(
                    {
                        "ma_nguoi_choi": ma_nguoi_choi,
                        "ma_tran": ma_tran,
                        "chenh_lech": chenh_xp,
                        "kinh_nghiem_sau": xp_sau,
                        "cap_do_sau": cap_sau,
                    }
                )
            return self._chuan_hoa_ho_so(nc)

    # --- Giải đấu (MOD-06) ---
    def lay_giai_dau(self, ma_giai_dau: str) -> Optional[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute("SELECT * FROM giai_dau WHERE ma_giai_dau=%s", (ma_giai_dau,))
                row = cur.fetchone()
                cur.close()
            return row
        with self.khoa:
            g = self._giai_dau.get(ma_giai_dau)
            return dict(g) if g else None

    def lay_giai_dau_hien_tai(self, bac_xep_hang: str) -> Optional[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    "SELECT * FROM giai_dau WHERE bac_xep_hang=%s AND trang_thai IN ('dang_ky','vong_bang','loai_truc_tiep') ORDER BY ngay_tao DESC LIMIT 1",
                    (bac_xep_hang,),
                )
                row = cur.fetchone()
                cur.close()
            return row
        with self.khoa:
            ds = [
                g
                for g in self._giai_dau.values()
                if g["bac_xep_hang"] == bac_xep_hang and g["trang_thai"] in ("dang_ky", "vong_bang", "loai_truc_tiep")
            ]
            if not ds:
                return None
            return dict(max(ds, key=lambda g: g["ngay_tao"]))

    def tao_giai_dau(self, ten_giai: str, bac_xep_hang: str) -> Dict[str, Any]:
        ma = str(uuid.uuid4())
        hien_tai = datetime.now()
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO giai_dau (ma_giai_dau, ten_giai, bac_xep_hang, trang_thai, so_nguoi_toi_da) VALUES (%s,%s,%s,'dang_ky',8)",
                    (ma, ten_giai, bac_xep_hang),
                )
                cur.close()
        else:
            with self.khoa:
                self._giai_dau[ma] = {
                    "ma_giai_dau": ma,
                    "ten_giai": ten_giai,
                    "bac_xep_hang": bac_xep_hang,
                    "trang_thai": "dang_ky",
                    "so_nguoi_toi_da": 8,
                    "ma_nguoi_vo_dich": None,
                    "ngay_tao": hien_tai,
                    "bat_dau_luc": None,
                    "ket_thuc_luc": None,
                }
        return self.lay_giai_dau(ma) or {}

    def lay_danh_sach_nguoi_giai(self, ma_giai_dau: str) -> List[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    "SELECT * FROM giai_dau_nguoi_choi WHERE ma_giai_dau=%s ORDER BY dang_ky_luc",
                    (ma_giai_dau,),
                )
                rows = cur.fetchall()
                cur.close()
            return rows
        with self.khoa:
            return [dict(r) for r in self._giai_dau_nguoi.get(ma_giai_dau, {}).values()]

    def lay_danh_sach_fixture(self, ma_giai_dau: str) -> List[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    "SELECT * FROM giai_dau_tran WHERE ma_giai_dau=%s ORDER BY vong, ma_tran_giai",
                    (ma_giai_dau,),
                )
                rows = cur.fetchall()
                cur.close()
            return rows
        with self.khoa:
            return [dict(f) for f in self._giai_dau_tran.values() if f["ma_giai_dau"] == ma_giai_dau]

    def lay_fixture_giai(self, ma_tran_giai: str) -> Optional[Dict[str, Any]]:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute("SELECT * FROM giai_dau_tran WHERE ma_tran_giai=%s", (ma_tran_giai,))
                row = cur.fetchone()
                cur.close()
            return row
        with self.khoa:
            f = self._giai_dau_tran.get(ma_tran_giai)
            return dict(f) if f else None

    def dang_ky_giai(self, ma_giai_dau: str, ma_nguoi_choi: str) -> Dict[str, Any]:
        giai = self.lay_giai_dau(ma_giai_dau)
        if not giai:
            raise ValueError("Giải đấu không tồn tại.")
        if giai["trang_thai"] != "dang_ky":
            raise ValueError("Giải đã bắt đầu, không thể đăng ký thêm.")
        hs = self.lay_nguoi_choi(ma_nguoi_choi)
        if not hs:
            raise ValueError("Không tìm thấy người chơi.")
        if hs["cap_do"] < 5:
            raise ValueError("Bạn cần đạt Cấp độ 5 trở lên mới được đăng ký giải.")
        if hs["bac_xep_hang"] != giai["bac_xep_hang"]:
            raise ValueError("Chỉ người chơi cùng hạng mới được đăng ký giải này.")
        ds = self.lay_danh_sach_nguoi_giai(ma_giai_dau)
        if any(p["ma_nguoi_choi"] == ma_nguoi_choi for p in ds):
            raise ValueError("Bạn đã đăng ký giải này rồi.")
        if len(ds) >= giai["so_nguoi_toi_da"]:
            raise ValueError("Giải đã đủ 8 người tham gia.")

        hien_tai = datetime.now()
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO giai_dau_nguoi_choi (ma_giai_dau, ma_nguoi_choi, dang_ky_luc) VALUES (%s,%s,%s)",
                    (ma_giai_dau, ma_nguoi_choi, hien_tai),
                )
                cur.close()
        else:
            with self.khoa:
                self._giai_dau_nguoi.setdefault(ma_giai_dau, {})[ma_nguoi_choi] = {
                    "ma_giai_dau": ma_giai_dau,
                    "ma_nguoi_choi": ma_nguoi_choi,
                    "ma_bang": None,
                    "diem_bang": 0,
                    "so_tran_thang": 0,
                    "so_tran_thua": 0,
                    "thoi_gian_da_dung_ms": 0,
                    "hang_trong_bang": None,
                    "thu_hang_cuoi": None,
                    "bo_giai": 0,
                    "dang_ky_luc": hien_tai,
                }

        ds_moi = self.lay_danh_sach_nguoi_giai(ma_giai_dau)
        if len(ds_moi) >= giai["so_nguoi_toi_da"]:
            self._khoi_dong_vong_bang(ma_giai_dau)
        return {"ma_giai_dau": ma_giai_dau, "so_nguoi_dang_ky": len(ds_moi)}

    def huy_dang_ky_giai(self, ma_giai_dau: str, ma_nguoi_choi: str) -> bool:
        giai = self.lay_giai_dau(ma_giai_dau)
        if not giai or giai["trang_thai"] != "dang_ky":
            return False
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "DELETE FROM giai_dau_nguoi_choi WHERE ma_giai_dau=%s AND ma_nguoi_choi=%s",
                    (ma_giai_dau, ma_nguoi_choi),
                )
                so_xoa = cur.rowcount
                cur.close()
            return so_xoa > 0
        with self.khoa:
            return self._giai_dau_nguoi.get(ma_giai_dau, {}).pop(ma_nguoi_choi, None) is not None

    @staticmethod
    def _vong_tron_4(nguoi: List[str]) -> List[List[Tuple[str, str]]]:
        """Vòng tròn 4 người: 3 vòng, mỗi vòng 2 trận (đủ 6 cặp)."""
        a, b, c, d = nguoi
        return [
            [(a, d), (b, c)],
            [(a, c), (d, b)],
            [(a, b), (c, d)],
        ]

    def _khoi_dong_vong_bang(self, ma_giai_dau: str) -> None:
        giai = self.lay_giai_dau(ma_giai_dau)
        if not giai:
            return
        ds = self.lay_danh_sach_nguoi_giai(ma_giai_dau)
        ds.sort(key=lambda p: p["dang_ky_luc"])
        nguoi = [p["ma_nguoi_choi"] for p in ds[:8]]
        bang_a, bang_b = nguoi[:4], nguoi[4:]
        bat_dau = datetime.now()
        han_vao = bat_dau + timedelta(days=7)

        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                ma_bang_a = self._tao_bang_mysql(cur, ma_giai_dau, "A")
                ma_bang_b = self._tao_bang_mysql(cur, ma_giai_dau, "B")
                for ma_bang, nhom in ((ma_bang_a, bang_a), (ma_bang_b, bang_b)):
                    for ma_nguoi in nhom:
                        cur.execute(
                            "UPDATE giai_dau_nguoi_choi SET ma_bang=%s WHERE ma_giai_dau=%s AND ma_nguoi_choi=%s",
                            (ma_bang, ma_giai_dau, ma_nguoi),
                        )
                    for vong_idx, cap in enumerate(self._vong_tron_4(nhom), start=1):
                        for n1, n2 in cap:
                            self._tao_fixture_mysql(cur, ma_giai_dau, "vong_bang", ma_bang, vong_idx, n1, n2, han_vao)
                cur.execute(
                    "UPDATE giai_dau SET trang_thai='vong_bang', bat_dau_luc=%s WHERE ma_giai_dau=%s",
                    (bat_dau, ma_giai_dau),
                )
                cur.close()
        else:
            with self.khoa:
                self._dem_ma_bang += 1
                ma_bang_a = self._dem_ma_bang
                self._dem_ma_bang += 1
                ma_bang_b = self._dem_ma_bang
                self._giai_dau_bang[ma_bang_a] = {"ma_bang": ma_bang_a, "ma_giai_dau": ma_giai_dau, "ten_bang": "A"}
                self._giai_dau_bang[ma_bang_b] = {"ma_bang": ma_bang_b, "ma_giai_dau": ma_giai_dau, "ten_bang": "B"}
                for ma_bang, nhom in ((ma_bang_a, bang_a), (ma_bang_b, bang_b)):
                    for ma_nguoi in nhom:
                        self._giai_dau_nguoi[ma_giai_dau][ma_nguoi]["ma_bang"] = ma_bang
                    for vong_idx, cap in enumerate(self._vong_tron_4(nhom), start=1):
                        for n1, n2 in cap:
                            self._tao_fixture_ram(ma_giai_dau, "vong_bang", ma_bang, vong_idx, n1, n2, han_vao)
                self._giai_dau[ma_giai_dau]["trang_thai"] = "vong_bang"
                self._giai_dau[ma_giai_dau]["bat_dau_luc"] = bat_dau

    def _tao_bang_mysql(self, cur: Any, ma_giai_dau: str, ten_bang: str) -> int:
        cur.execute(
            "INSERT INTO giai_dau_bang (ma_giai_dau, ten_bang) VALUES (%s,%s)",
            (ma_giai_dau, ten_bang),
        )
        return cur.lastrowid

    def _tao_fixture_mysql(
        self,
        cur: Any,
        ma_giai_dau: str,
        vong: str,
        ma_bang: Optional[int],
        so_luot: int,
        n1: str,
        n2: str,
        han_vao: datetime,
    ) -> str:
        ma_tran_giai = str(uuid.uuid4())
        cur.execute(
            "INSERT INTO giai_dau_tran (ma_tran_giai, ma_giai_dau, vong, ma_bang, so_luot, ma_nguoi_choi_1, ma_nguoi_choi_2, han_vao_tran, trang_thai) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'cho')",
            (ma_tran_giai, ma_giai_dau, vong, ma_bang, so_luot, n1, n2, han_vao),
        )
        return ma_tran_giai

    def _tao_fixture_ram(
        self,
        ma_giai_dau: str,
        vong: str,
        ma_bang: Optional[int],
        so_luot: int,
        n1: str,
        n2: str,
        han_vao: datetime,
    ) -> str:
        ma_tran_giai = str(uuid.uuid4())
        self._giai_dau_tran[ma_tran_giai] = {
            "ma_tran_giai": ma_tran_giai,
            "ma_giai_dau": ma_giai_dau,
            "vong": vong,
            "ma_bang": ma_bang,
            "so_luot": so_luot,
            "ma_nguoi_choi_1": n1,
            "ma_nguoi_choi_2": n2,
            "ma_tran": None,
            "ma_nguoi_thang": None,
            "ket_qua": None,
            "han_vao_tran": han_vao,
            "san_sang_1_luc": None,
            "san_sang_2_luc": None,
            "trang_thai": "cho",
        }
        return ma_tran_giai

    def cap_nhat_ket_qua_giai_dau(self, ma_tran_giai: str, tran: Any, ket_qua: str) -> None:
        """Cập nhật fixture + điểm bảng + tiến triển nhánh đấu sau mỗi trận giải."""
        fixture = self.lay_fixture_giai(ma_tran_giai)
        if not fixture or fixture["trang_thai"] == "xong":
            return
        ma_giai_dau = fixture["ma_giai_dau"]

        if ket_qua == "X_THANG":
            kq_fixture, ma_thang = "nguoi_1_thang", fixture["ma_nguoi_choi_1"]
        elif ket_qua == "O_THANG":
            kq_fixture, ma_thang = "nguoi_2_thang", fixture["ma_nguoi_choi_2"]
        else:
            kq_fixture, ma_thang = "ca_hai_bo_cuoc", None

        # Thời gian đã dùng (ms) của từng phe
        tg_giay = getattr(tran, "thoi_luong_giay", None) or 0
        tg_x = getattr(tran, "thoi_gian_x_con_lai", None)
        tg_o = getattr(tran, "thoi_gian_o_con_lai", None)
        ms_x = max(0, (tg_giay - tg_x) * 1000) if tg_giay and tg_x is not None else 0
        ms_o = max(0, (tg_giay - tg_o) * 1000) if tg_giay and tg_o is not None else 0

        cap_nhat = {
            fixture["ma_nguoi_choi_1"]: ("nguoi_1_thang" == kq_fixture, ms_x),
            fixture["ma_nguoi_choi_2"]: ("nguoi_2_thang" == kq_fixture, ms_o),
        }
        if kq_fixture == "ca_hai_bo_cuoc":
            cap_nhat = {n: (False, ms) for n, (_, ms) in cap_nhat.items()}

        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE giai_dau_tran SET trang_thai='xong', ket_qua=%s, ma_nguoi_thang=%s, ma_tran=%s WHERE ma_tran_giai=%s",
                    (kq_fixture, ma_thang, getattr(tran, "ma_tran", None), ma_tran_giai),
                )
                for ma_nguoi, (thang, ms) in cap_nhat.items():
                    diem = 3 if thang else (1 if kq_fixture == "ca_hai_bo_cuoc" else 0)
                    cur.execute(
                        "UPDATE giai_dau_nguoi_choi SET diem_bang=diem_bang+%s, so_tran_thang=so_tran_thang+%s, so_tran_thua=so_tran_thua+%s, thoi_gian_da_dung_ms=thoi_gian_da_dung_ms+%s WHERE ma_giai_dau=%s AND ma_nguoi_choi=%s",
                        (diem, 1 if thang else 0, 0 if (thang or kq_fixture == "ca_hai_bo_cuoc") else 1, ms, ma_giai_dau, ma_nguoi),
                    )
                cur.close()
        else:
            with self.khoa:
                f = self._giai_dau_tran[ma_tran_giai]
                f["trang_thai"] = "xong"
                f["ket_qua"] = kq_fixture
                f["ma_nguoi_thang"] = ma_thang
                f["ma_tran"] = getattr(tran, "ma_tran", None)
                for ma_nguoi, (thang, ms) in cap_nhat.items():
                    p = self._giai_dau_nguoi.get(ma_giai_dau, {}).get(ma_nguoi)
                    if not p:
                        continue
                    p["diem_bang"] += 3 if thang else (1 if kq_fixture == "ca_hai_bo_cuoc" else 0)
                    if thang:
                        p["so_tran_thang"] += 1
                    elif kq_fixture != "ca_hai_bo_cuoc":
                        p["so_tran_thua"] += 1
                    p["thoi_gian_da_dung_ms"] += ms

        self._tien_trien_giai_dau(ma_giai_dau)

    def _tien_trien_giai_dau(self, ma_giai_dau: str) -> None:
        giai = self.lay_giai_dau(ma_giai_dau)
        if not giai:
            return
        fixtures = self.lay_danh_sach_fixture(ma_giai_dau)
        trang_thai = giai["trang_thai"]

        if trang_thai == "vong_bang":
            vb = [f for f in fixtures if f["vong"] == "vong_bang"]
            if vb and all(f["trang_thai"] == "xong" for f in vb):
                self._chot_vong_bang(ma_giai_dau)
        elif trang_thai == "loai_truc_tiep":
            bk = [f for f in fixtures if f["vong"] == "ban_ket"]
            ck = [f for f in fixtures if f["vong"] == "chung_ket"]
            if not ck and len(bk) >= 2 and all(f["trang_thai"] == "xong" for f in bk):
                self._tao_chung_ket(ma_giai_dau, bk)
            elif ck and ck[0]["trang_thai"] == "xong":
                self._ket_thuc_giai_dau(ma_giai_dau, ck[0])

    def _chot_vong_bang(self, ma_giai_dau: str) -> None:
        """Xếp hạng vòng bảng A/B rồi tạo 2 trận bán kết chéo bảng."""
        ds = self.lay_danh_sach_nguoi_giai(ma_giai_dau)
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    "SELECT ma_bang, ma_nguoi_choi, diem_bang, thoi_gian_da_dung_ms, so_tran_thang FROM giai_dau_nguoi_choi WHERE ma_giai_dau=%s AND ma_bang IS NOT NULL",
                    (ma_giai_dau,),
                )
                rows = cur.fetchall()
                cur.close()
        else:
            with self.khoa:
                rows = [dict(p) for p in self._giai_dau_nguoi.get(ma_giai_dau, {}).values() if p.get("ma_bang")]

        def xep_hang(p):
            return (-p["diem_bang"], p["thoi_gian_da_dung_ms"], -p["so_tran_thang"])

        hang_theo_bang: Dict[int, List[Dict[str, Any]]] = {}
        for p in rows:
            hang_theo_bang.setdefault(p["ma_bang"], []).append(p)
        for bang, nhom in hang_theo_bang.items():
            nhom.sort(key=xep_hang)
            for i, p in enumerate(nhom, start=1):
                self._cap_nhat_hang_trong_bang(ma_giai_dau, p["ma_nguoi_choi"], i)

        # Lấy lại sau khi cập nhật hạng
        ds2 = self.lay_danh_sach_nguoi_giai(ma_giai_dau)
        bang_a = sorted([p for p in ds2 if p.get("ma_bang") and self._ten_bang(p["ma_bang"]) == "A"], key=lambda p: p["hang_trong_bang"] or 99)
        bang_b = sorted([p for p in ds2 if p.get("ma_bang") and self._ten_bang(p["ma_bang"]) == "B"], key=lambda p: p["hang_trong_bang"] or 99)
        if len(bang_a) < 2 or len(bang_b) < 2:
            return
        # BK1: Nhất A vs Nhì B ; BK2: Nhất B vs Nhì A
        cap_bk = [(bang_a[0]["ma_nguoi_choi"], bang_b[1]["ma_nguoi_choi"]), (bang_b[0]["ma_nguoi_choi"], bang_a[1]["ma_nguoi_choi"])]
        han_vao = datetime.now() + timedelta(days=7)
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                for n1, n2 in cap_bk:
                    self._tao_fixture_mysql(cur, ma_giai_dau, "ban_ket", None, 1, n1, n2, han_vao)
                cur.execute("UPDATE giai_dau SET trang_thai='loai_truc_tiep' WHERE ma_giai_dau=%s", (ma_giai_dau,))
                cur.close()
        else:
            with self.khoa:
                for n1, n2 in cap_bk:
                    self._tao_fixture_ram(ma_giai_dau, "ban_ket", None, 1, n1, n2, han_vao)
                self._giai_dau[ma_giai_dau]["trang_thai"] = "loai_truc_tiep"

    def _ten_bang(self, ma_bang: int) -> str:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute("SELECT ten_bang FROM giai_dau_bang WHERE ma_bang=%s", (ma_bang,))
                row = cur.fetchone()
                cur.close()
            return row[0] if row else "?"
        b = self._giai_dau_bang.get(ma_bang)
        return b["ten_bang"] if b else "?"

    def _cap_nhat_hang_trong_bang(self, ma_giai_dau: str, ma_nguoi_choi: str, hang: int) -> None:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE giai_dau_nguoi_choi SET hang_trong_bang=%s WHERE ma_giai_dau=%s AND ma_nguoi_choi=%s",
                    (hang, ma_giai_dau, ma_nguoi_choi),
                )
                cur.close()
        else:
            with self.khoa:
                p = self._giai_dau_nguoi.get(ma_giai_dau, {}).get(ma_nguoi_choi)
                if p:
                    p["hang_trong_bang"] = hang

    def _tao_chung_ket(self, ma_giai_dau: str, bk: List[Dict[str, Any]]) -> None:
        thang = [f["ma_nguoi_thang"] for f in bk if f.get("ma_nguoi_thang")]
        if len(thang) < 2:
            return
        han_vao = datetime.now() + timedelta(days=7)
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                self._tao_fixture_mysql(cur, ma_giai_dau, "chung_ket", None, 1, thang[0], thang[1], han_vao)
                cur.close()
        else:
            with self.khoa:
                self._tao_fixture_ram(ma_giai_dau, "chung_ket", None, 1, thang[0], thang[1], han_vao)

    def _ket_thuc_giai_dau(self, ma_giai_dau: str, ck: Dict[str, Any]) -> None:
        vo_dich = ck.get("ma_nguoi_thang")
        fixtures = self.lay_danh_sach_fixture(ma_giai_dau)
        bk = [f for f in fixtures if f["vong"] == "ban_ket"]

        # Á quân: người vào chung kết nhưng không vô địch
        a_quan = {ck.get("ma_nguoi_choi_1"), ck.get("ma_nguoi_choi_2")} - {vo_dich, None}

        # Bán kết: 2 người thua ở vòng bán kết
        nguoi_bk = {f.get("ma_nguoi_choi_1") for f in bk} | {f.get("ma_nguoi_choi_2") for f in bk}
        ban_ket_thua = nguoi_bk - {vo_dich} - a_quan - {None}

        ds = self.lay_danh_sach_nguoi_giai(ma_giai_dau)
        for p in ds:
            ma = p["ma_nguoi_choi"]
            if ma == vo_dich:
                hang_thuong, thu_hang = "vo_dich", "vo_dich"
            elif ma in a_quan:
                hang_thuong, thu_hang = "a_quan", "a_quan"
            elif ma in ban_ket_thua:
                hang_thuong, thu_hang = "ban_ket", "ban_ket"
            else:
                hang_thuong, thu_hang = "bi_loai_vong_bang", "bi_loai_vong_bang"
            self._cap_nhat_thu_hang_cuoi(ma_giai_dau, ma, thu_hang)
            self.cong_thuong_giai(ma, ma_giai_dau, hang_thuong)

        hien_tai = datetime.now()
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE giai_dau SET trang_thai='ket_thuc', ma_nguoi_vo_dich=%s, ket_thuc_luc=%s WHERE ma_giai_dau=%s",
                    (vo_dich, hien_tai, ma_giai_dau),
                )
                cur.close()
        else:
            with self.khoa:
                self._giai_dau[ma_giai_dau]["trang_thai"] = "ket_thuc"
                self._giai_dau[ma_giai_dau]["ma_nguoi_vo_dich"] = vo_dich
                self._giai_dau[ma_giai_dau]["ket_thuc_luc"] = hien_tai

    def _cap_nhat_thu_hang_cuoi(self, ma_giai_dau: str, ma_nguoi_choi: str, thu_hang: str) -> None:
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE giai_dau_nguoi_choi SET thu_hang_cuoi=%s WHERE ma_giai_dau=%s AND ma_nguoi_choi=%s",
                    (thu_hang, ma_giai_dau, ma_nguoi_choi),
                )
                cur.close()
        else:
            with self.khoa:
                p = self._giai_dau_nguoi.get(ma_giai_dau, {}).get(ma_nguoi_choi)
                if p:
                    p["thu_hang_cuoi"] = thu_hang

    def cong_thuong_giai(self, ma_nguoi_choi: str, ma_giai_dau: str, hang_thuong: str) -> None:
        """Cộng thưởng giải đấu: vo_dich/a_quan/ban_ket/bi_loai_vong_bang."""
        thuong = {
            "vo_dich": (100, 50),
            "a_quan": (50, 30),
            "ban_ket": (25, 15),
            "bi_loai_vong_bang": (10, 5),
        }.get(hang_thuong, (0, 0))
        chenh_rank, chenh_xp = thuong
        if self.dung_mysql:
            with self.ket_noi() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    "SELECT diem_xep_hang, diem_kinh_nghiem, bac_xep_hang, cap_do FROM nguoi_choi WHERE ma_nguoi_choi=%s",
                    (ma_nguoi_choi,),
                )
                nc = cur.fetchone()
                if not nc:
                    cur.close()
                    return
                diem_truoc, xp_truoc, bac_truoc = nc["diem_xep_hang"], nc["diem_kinh_nghiem"], nc["bac_xep_hang"]
                diem_sau = max(0, diem_truoc + chenh_rank)
                bac_sau = self._bac_tu_diem(diem_sau)
                xp_sau = xp_truoc + chenh_xp
                cap_sau = self._cap_tu_xp(xp_sau)
                cur.execute(
                    "UPDATE nguoi_choi SET diem_xep_hang=%s, diem_kinh_nghiem=%s, bac_xep_hang=%s, cap_do=%s WHERE ma_nguoi_choi=%s",
                    (diem_sau, xp_sau, bac_sau, cap_sau, ma_nguoi_choi),
                )
                ly_do = "thang_hang_do_vo_dich" if hang_thuong == "vo_dich" else "thuong_giai"
                cur.execute(
                    "INSERT INTO lich_su_diem_rank (ma_nguoi_choi, ma_giai_dau, ly_do, chenh_lech, diem_truoc, diem_sau, bac_truoc, bac_sau, co_thuong) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,1)",
                    (ma_nguoi_choi, ma_giai_dau, ly_do, chenh_rank, diem_truoc, diem_sau, bac_truoc, bac_sau),
                )
                cur.execute(
                    "INSERT INTO lich_su_xp (ma_nguoi_choi, ma_tran, chenh_lech, kinh_nghiem_sau, cap_do_sau) VALUES (%s,%s,%s,%s,%s)",
                    (ma_nguoi_choi, ma_giai_dau, chenh_xp, xp_sau, cap_sau),
                )
                cur.close()
            return
        with self.khoa:
            nc = self._nguoi_choi.get(ma_nguoi_choi)
            if not nc:
                return
            diem_truoc, xp_truoc, bac_truoc = nc["diem_xep_hang"], nc["diem_kinh_nghiem"], nc["bac_xep_hang"]
            diem_sau = max(0, diem_truoc + chenh_rank)
            bac_sau = self._bac_tu_diem(diem_sau)
            xp_sau = xp_truoc + chenh_xp
            cap_sau = self._cap_tu_xp(xp_sau)
            nc["diem_xep_hang"] = diem_sau
            nc["diem_kinh_nghiem"] = xp_sau
            nc["bac_xep_hang"] = bac_sau
            nc["cap_do"] = cap_sau
            ly_do = "thang_hang_do_vo_dich" if hang_thuong == "vo_dich" else "thuong_giai"
            self._lich_su_diem_rank.append(
                {
                    "ma_nguoi_choi": ma_nguoi_choi,
                    "ma_giai_dau": ma_giai_dau,
                    "ly_do": ly_do,
                    "chenh_lech": chenh_rank,
                    "diem_truoc": diem_truoc,
                    "diem_sau": diem_sau,
                    "bac_truoc": bac_truoc,
                    "bac_sau": bac_sau,
                }
            )
            self._lich_su_xp.append(
                {
                    "ma_nguoi_choi": ma_nguoi_choi,
                    "ma_tran": ma_giai_dau,
                    "chenh_lech": chenh_xp,
                    "kinh_nghiem_sau": xp_sau,
                    "cap_do_sau": cap_sau,
                }
            )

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
