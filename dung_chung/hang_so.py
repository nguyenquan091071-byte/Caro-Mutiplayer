"""Các hằng số, mã sự kiện và hàm tạo gói tin dùng chung cho Máy chủ và Máy khách."""

from typing import Any, Dict, Optional

# --- Tham số mạng & luật cơ bản ---
HOST_MAC_DINH = "127.0.0.1"
PORT_MAC_DINH = 5000

KICH_THUOC_BAN_CO = 19
SO_QUAN_THANG = 5
THOI_GIAN_KHOI_PHUC_S = 60
THOI_HAN_PHIEN_GIO = 24
THOI_GIAN_NHANH_GIAY = 420  # 7 phút cho Đấu xếp hạng / Giải đấu

THOI_GIAN_CHO_NUOC_DI_S = 2.5
THOI_GIAN_CHO_CHAT_S = 5.0
DO_DAI_TIN_NHAN_TOI_DA = 300
CHU_KY_HEARTBEAT_S = 5.0

THU_TU_BAC_RANK = ("E", "D", "C", "B", "A")

# --- Mã loại gói tin (type) Máy khách -> Máy chủ ---
LOAI_ECHO = "ECHO"
LOAI_PING = "PING"
LOAI_PONG = "PONG"

LOAI_DANG_NHAP = "DANG_NHAP"
LOAI_DANG_KY = "DANG_KY"
LOAI_KHOI_PHUC_PHIEN = "KHOI_PHUC_PHIEN"
LOAI_DOI_TEN = "DOI_TEN"

LOAI_TAO_PHONG = "TAO_PHONG"
LOAI_VAO_PHONG = "VAO_PHONG"
LOAI_SAN_SANG = "SAN_SANG"
LOAI_CHON_QUAN = "CHON_QUAN"
LOAI_CHON_THOI_GIAN = "CHON_THOI_GIAN"
LOAI_ROI_PHONG = "ROI_PHONG"

LOAI_TIM_TRAN = "TIM_TRAN"
LOAI_HUY_TIM_TRAN = "HUY_TIM_TRAN"

LOAI_LAY_PHONG_DANG_DAU = "LAY_PHONG_DANG_DAU"
LOAI_XEM_DAU = "XEM_DAU"
LOAI_THOAT_XEM = "THOAT_XEM"

LOAI_CHOI_VOI_MAY = "CHOI_VOI_MAY"
LOAI_DANH_CO = "DANH_CO"
LOAI_GUI_CHAT = "TRO_CHUYEN"
LOAI_CHOI_LAI = "CHOI_LAI"
LOAI_PHAN_HOI_CHOI_LAI = "PHAN_HOI_CHOI_LAI"
LOAI_LAY_BXH = "LAY_BANG_XEP_HANG"
LOAI_LAY_GIAI_DAU = "LAY_GIAI_DAU"
LOAI_DANG_KY_GIAI = "DANG_KY_GIAI"
LOAI_HUY_DANG_KY_GIAI = "HUY_DANG_KY_GIAI"
LOAI_VAO_TRAN_GIAI = "VAO_TRAN_GIAI"

# --- Mã loại gói tin (type) Máy chủ -> Máy khách ---
SV_ECHO_RESULT = "ECHO_RESULT"
SV_DANG_NHAP_OK = "DANG_NHAP_RESULT"
SV_DANG_KY_OK = "DANG_KY_RESULT"
SV_KHOI_PHUC_OK = "KHOI_PHUC_PHIEN_RESULT"
SV_DOI_TEN_OK = "DOI_TEN_RESULT"

SV_TRANG_THAI_PHONG = "TRANG_THAI_PHONG"
SV_BAT_DAU_TRAN = "BAT_DAU_TRAN"
SV_CAP_NHAT_BAN_CO = "CAP_NHAT_BAN_CO"
SV_CAP_NHAT_DONG_HO = "CAP_NHAT_DONG_HO"
SV_KET_THUC_TRAN = "KET_THUC_TRAN"
SV_TIN_NHAN_MOI = "TIN_NHAN_MOI"
SV_DS_KHAN_GIA = "DANH_SACH_KHAN_GIA"

SV_DS_PHONG_DANG_DAU = "PHONG_DANG_DAU_RESULT"
SV_DU_LIEU_BXH = "BANG_XEP_HANG_RESULT"
SV_DU_LIEU_GIAI = "GIAI_DAU_RESULT"
SV_DOI_THU_ROT_MANG = "DOI_THU_MAT_KET_NOI"
SV_DOI_THU_KET_NOI_LAI = "DOI_THU_KET_NOI_LAI"
SV_THONG_BAO = "THONG_BAO"
SV_CAP_NHAT_HO_SO = "CAP_NHAT_HO_SO"
SV_DE_NGHI_CHOI_LAI = "DE_NGHI_CHOI_LAI"
SV_LOI = "ERROR"

SU_KIEN_KHONG_CAN_PHIEN = {
    LOAI_ECHO,
    LOAI_PING,
    LOAI_DANG_NHAP,
    LOAI_DANG_KY,
    LOAI_KHOI_PHUC_PHIEN,
}


def tao_phan_hoi(
    loai: str,
    du_lieu: Optional[Dict[str, Any]] = None,
    ma_yeu_cau: Optional[str] = None,
) -> Dict[str, Any]:
    """Tạo gói tin phản hồi thành công theo chuẩn dung_chung/dinh_dang_goi_tin.md."""
    return {
        "request_id": ma_yeu_cau,
        "type": loai,
        "status": "SUCCESS",
        "data": du_lieu if du_lieu is not None else {},
        "error": None,
    }


def tao_loi(
    ma_loi: str,
    thong_diep: str,
    ma_yeu_cau: Optional[str] = None,
    loai: str = SV_LOI,
) -> Dict[str, Any]:
    """Tạo gói tin lỗi theo chuẩn dung_chung/dinh_dang_goi_tin.md."""
    return {
        "request_id": ma_yeu_cau,
        "type": loai,
        "status": "ERROR",
        "data": {},
        "error": {"code": ma_loi, "message": thong_diep},
    }
