"""MOD-01 & MOD-04: Quản lý phiên đăng nhập, băm khóa phiên và cửa sổ khôi phục 60 giây."""

from datetime import datetime, timedelta
import hashlib
import hmac
import re
import secrets
import threading
from typing import Any, Callable, Dict, Optional, Tuple
import uuid

from dung_chung.hang_so import THOI_GIAN_KHOI_PHUC_S, THOI_HAN_PHIEN_GIO
from may_chu.ket_noi_csdl import KhoDuLieu


def bam_khoa_phien(khoa_phien: str) -> str:
    """Băm khóa phiên bằng SHA-256 trước khi lưu hoặc tra cứu trong CSDL."""
    return hashlib.sha256(khoa_phien.encode("utf-8")).hexdigest()


def _bam_mat_khau(mat_khau: str, muoi: str) -> str:
    """Băm mật khẩu bằng PBKDF2-HMAC-SHA256."""
    return hashlib.pbkdf2_hmac(
        "sha256", mat_khau.encode("utf-8"), muoi.encode("utf-8"), 100_000
    ).hex()


class LoiNghiepVu(Exception):
    """Lỗi nghiệp vụ có mã lỗi và thông điệp gửi về Máy khách."""

    def __init__(self, ma_loi: str, thong_diep: str) -> None:
        super().__init__(thong_diep)
        self.ma_loi = ma_loi
        self.thong_diep = thong_diep


class QuanLyPhien:
    """Quản lý đăng nhập nhanh, xác thực phiên, đổi tên và khôi phục kết nối 60s."""

    def __init__(self, csdl: KhoDuLieu) -> None:
        self.csdl = csdl
        self._khoa = threading.RLock()
        # Ánh xạ kết nối socket <-> ma_nguoi_choi
        self._ket_noi_theo_nguoi: Dict[str, Any] = {}
        self._nguoi_theo_ket_noi: Dict[Any, str] = {}
        # Bộ đếm thời gian 60s khi người chơi rớt mạng giữa trận
        self._hen_gio_mat_ket_noi: Dict[str, threading.Timer] = {}

    def dang_ky(
        self, ten_dang_nhap: str, mat_khau: str, ten_hien_thi: str, sock: Any
    ) -> Dict[str, Any]:
        """Đăng ký tài khoản mới (tên đăng nhập + mật khẩu + tên hiển thị) và cấp phiên ngay."""
        user = (ten_dang_nhap or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", user):
            raise LoiNghiepVu(
                "INVALID_USERNAME",
                "Tên đăng nhập phải dài 3–30 ký tự, chỉ gồm chữ cái, số và '_', '.', '-'.",
            )
        pw = mat_khau or ""
        if not (6 <= len(pw) <= 64):
            raise LoiNghiepVu("INVALID_PASSWORD", "Mật khẩu phải dài từ 6 đến 64 ký tự.")

        ten = (ten_hien_thi or user[:20]).strip()
        if not (1 <= len(ten) <= 20):
            raise LoiNghiepVu("INVALID_NAME", "Tên hiển thị phải từ 1 đến 20 ký tự.")

        if self.csdl.tim_tai_khoan(user):
            raise LoiNghiepVu("USERNAME_EXISTS", "Tên đăng nhập đã tồn tại.")
        if self.csdl.tim_nguoi_choi_theo_ten(ten):
            raise LoiNghiepVu("NAME_EXISTS", "Tên hiển thị đã tồn tại. Vui lòng chọn tên khác.")

        ma_nguoi_choi = str(uuid.uuid4())
        muoi = secrets.token_hex(16)
        mat_khau_bam = _bam_mat_khau(pw, muoi)
        try:
            ho_so = self.csdl.tao_tai_khoan(ma_nguoi_choi, user, ten, mat_khau_bam, muoi)
        except Exception as loi:
            if "DUPLICATE" in str(loi).upper() or "1062" in str(loi):
                raise LoiNghiepVu("USERNAME_EXISTS", "Tên đăng nhập hoặc tên hiển thị đã tồn tại.") from loi
            raise

        khoa_phien = self._cap_phien_moi(ma_nguoi_choi)
        self.gan_ket_noi(ma_nguoi_choi, sock)

        return {
            "nguoi_choi": ho_so,
            "session_token": khoa_phien,
            "khoa_phien": khoa_phien,
            "phong_hoac_tran": None,
        }

    def dang_nhap(
        self,
        ten_hien_thi: str = "",
        sock: Any = None,
        ten_dang_nhap: str = "",
        mat_khau: str = "",
    ) -> Dict[str, Any]:
        # Chế độ 1: Đăng nhập bằng tài khoản + mật khẩu
        user = (ten_dang_nhap or "").strip()
        if user or mat_khau:
            if not user or not mat_khau:
                raise LoiNghiepVu("INVALID_CREDENTIALS", "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.")
            tk = self.csdl.tim_tai_khoan(user)
            if not tk:
                raise LoiNghiepVu("INVALID_CREDENTIALS", "Tên đăng nhập hoặc mật khẩu không đúng.")
            bam_kiem_tra = _bam_mat_khau(mat_khau, tk["muoi_bam"])
            if not hmac.compare_digest(bam_kiem_tra, tk["mat_khau_bam"]):
                raise LoiNghiepVu("INVALID_CREDENTIALS", "Tên đăng nhập hoặc mật khẩu không đúng.")

            ma_nguoi_choi = tk["ma_nguoi_choi"]
            ho_so = self.csdl.lay_nguoi_choi(ma_nguoi_choi)
            if not ho_so:
                raise LoiNghiepVu("PLAYER_NOT_FOUND", "Không tìm thấy hồ sơ người chơi.")

            self._huy_hen_gio_mat_ket_noi(ma_nguoi_choi)
            khoa_phien = self._cap_phien_moi(ma_nguoi_choi)
            self.gan_ket_noi(ma_nguoi_choi, sock)
            self.csdl.cap_nhat_hoat_dong(ma_nguoi_choi)
            return {
                "nguoi_choi": ho_so,
                "session_token": khoa_phien,
                "khoa_phien": khoa_phien,
                "phong_hoac_tran": None,
            }

        # Chế độ 2: Chơi nhanh bằng tên hiển thị (tương thích ngược)
        ten = (ten_hien_thi or "").strip()
        if not (1 <= len(ten) <= 20):
            raise LoiNghiepVu("INVALID_NAME", "Tên hiển thị phải từ 1 đến 20 ký tự.")

        if self.csdl.tim_nguoi_choi_theo_ten(ten):
            raise LoiNghiepVu(
                "NAME_EXISTS",
                "Tên hiển thị đã tồn tại. Vui lòng chọn tên khác hoặc dùng Khôi phục phiên.",
            )

        ma_nguoi_choi = str(uuid.uuid4())
        try:
            ho_so = self.csdl.tao_nguoi_choi(ma_nguoi_choi, ten)
        except Exception as loi:
            if "DUPLICATE" in str(loi).upper() or "1062" in str(loi):
                raise LoiNghiepVu("NAME_EXISTS", "Tên hiển thị đã được sử dụng.") from loi
            raise

        khoa_phien = self._cap_phien_moi(ma_nguoi_choi)
        self.gan_ket_noi(ma_nguoi_choi, sock)

        return {
            "nguoi_choi": ho_so,
            "session_token": khoa_phien,
            "khoa_phien": khoa_phien,
            "phong_hoac_tran": None,
        }

    def khoi_phuc_phien(self, khoa_phien: str, sock: Any) -> Tuple[Dict[str, Any], bool]:
        """Khôi phục phiên từ khóa phiên; trả về (dữ_liệu_trả_về, vừa_hủy_hẹn_giờ_rớt_mạng)."""
        token = (khoa_phien or "").strip()
        if not token:
            raise LoiNghiepVu("INVALID_SESSION", "Thiếu khóa phiên để khôi phục.")

        phien = self.csdl.tim_phien_theo_bam(bam_khoa_phien(token))
        if not phien:
            raise LoiNghiepVu("SESSION_EXPIRED", "Khóa phiên không hợp lệ hoặc đã hết hạn.")

        ma_nguoi_choi = phien["ma_nguoi_choi"]
        ho_so = self.csdl.lay_nguoi_choi(ma_nguoi_choi)
        if not ho_so:
            raise LoiNghiepVu("PLAYER_NOT_FOUND", "Không tìm thấy hồ sơ người chơi.")

        vua_huy_timer = self._huy_hen_gio_mat_ket_noi(ma_nguoi_choi)
        self.gan_ket_noi(ma_nguoi_choi, sock)
        self.csdl.cap_nhat_hoat_dong(ma_nguoi_choi)

        return (
            {
                "nguoi_choi": ho_so,
                "session_token": token,
                "khoa_phien": token,
                "phong_hoac_tran": None,
            },
            vua_huy_timer,
        )

    def xac_thuc_phien(self, khoa_phien: Optional[str]) -> str:
        token = (khoa_phien or "").strip()
        if not token:
            raise LoiNghiepVu("UNAUTHORIZED", "Thiếu session_token xác thực.")

        phien = self.csdl.tim_phien_theo_bam(bam_khoa_phien(token))
        if not phien:
            raise LoiNghiepVu("SESSION_EXPIRED", "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")

        ma_nguoi_choi = phien["ma_nguoi_choi"]
        self.csdl.cap_nhat_hoat_dong(ma_nguoi_choi)
        return ma_nguoi_choi

    def doi_ten(self, ma_nguoi_choi: str, ten_moi: str, dang_tim_tran: bool = False) -> Dict[str, Any]:
        if dang_tim_tran:
            raise LoiNghiepVu("IN_QUEUE", "Không thể đổi tên khi đang tìm trận.")

        ten = (ten_moi or "").strip()
        if not (1 <= len(ten) <= 20):
            raise LoiNghiepVu("INVALID_NAME", "Tên hiển thị mới phải từ 1 đến 20 ký tự.")

        nguoi_trung = self.csdl.tim_nguoi_choi_theo_ten(ten)
        if nguoi_trung and nguoi_trung["ma_nguoi_choi"] != ma_nguoi_choi:
            raise LoiNghiepVu("NAME_EXISTS", "Tên hiển thị này đã có người sử dụng.")

        try:
            self.csdl.cap_nhat_ten_hien_thi(ma_nguoi_choi, ten)
        except Exception as loi:
            if "DUPLICATE" in str(loi).upper() or "1062" in str(loi):
                raise LoiNghiepVu("NAME_EXISTS", "Tên hiển thị này đã có người sử dụng.") from loi
            raise

        return {"ten_hien_thi": ten}

    def gan_ket_noi(self, ma_nguoi_choi: str, sock: Any) -> None:
        with self._khoa:
            cu = self._ket_noi_theo_nguoi.get(ma_nguoi_choi)
            if cu is not None and cu is not sock:
                self._nguoi_theo_ket_noi.pop(cu, None)
            self._ket_noi_theo_nguoi[ma_nguoi_choi] = sock
            self._nguoi_theo_ket_noi[sock] = ma_nguoi_choi

    def go_ket_noi(self, sock: Any) -> Optional[str]:
        with self._khoa:
            ma = self._nguoi_theo_ket_noi.pop(sock, None)
            if ma and self._ket_noi_theo_nguoi.get(ma) is sock:
                self._ket_noi_theo_nguoi.pop(ma, None)
            return ma

    def lay_ket_noi(self, ma_nguoi_choi: str) -> Optional[Any]:
        with self._khoa:
            return self._ket_noi_theo_nguoi.get(ma_nguoi_choi)

    def dat_hen_gio_mat_ket_noi(
        self,
        ma_nguoi_choi: str,
        ham_xu_ly_het_han: Callable[[str], None],
        giay: int = THOI_GIAN_KHOI_PHUC_S,
    ) -> None:
        with self._khoa:
            self._huy_hen_gio_mat_ket_noi(ma_nguoi_choi)
            timer = threading.Timer(giay, ham_xu_ly_het_han, args=(ma_nguoi_choi,))
            timer.daemon = True
            self._hen_gio_mat_ket_noi[ma_nguoi_choi] = timer
            timer.start()

    def _huy_hen_gio_mat_ket_noi(self, ma_nguoi_choi: str) -> bool:
        with self._khoa:
            timer = self._hen_gio_mat_ket_noi.pop(ma_nguoi_choi, None)
            if timer:
                timer.cancel()
                return True
            return False

    def _cap_phien_moi(self, ma_nguoi_choi: str) -> str:
        ma_phien = str(uuid.uuid4())
        khoa_phien = secrets.token_urlsafe(32)
        ma_bam = bam_khoa_phien(khoa_phien)
        het_han = datetime.now() + timedelta(hours=THOI_HAN_PHIEN_GIO)
        self.csdl.luu_phien_dang_nhap(ma_phien, ma_nguoi_choi, ma_bam, het_han)
        return khoa_phien
