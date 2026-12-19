"""MOD-02 & MOD-07: Quản lý Sảnh chờ, Phòng chơi, Ghép trận FIFO và Khán giả."""

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
import random
import threading
from typing import Any, Deque, Dict, List, Optional, Tuple
import uuid

from dung_chung.hang_so import (
    KICH_THUOC_BAN_CO,
    SV_BAT_DAU_TRAN,
    SV_DS_KHAN_GIA,
    SV_KET_THUC_TRAN,
    SV_TIN_NHAN_MOI,
    SV_TRANG_THAI_PHONG,
    THOI_GIAN_NHANH_GIAY,
    THU_TU_BAC_RANK,
)
from may_chu.ket_noi_csdl import KhoDuLieu
from may_chu.quan_ly_phien import LoiNghiepVu


@dataclass
class ThanhVienPhong:
    ma_nguoi_choi: str
    phe_quan: str  # "X" | "O"
    da_san_sang: bool = False


@dataclass
class PhongChoi:
    ma_phong: str
    ma_chu_phong: str
    trang_thai: str = "cho"  # cho | dang_choi | dong
    che_do_thoi_gian: str = "tu_do"  # tu_do | tuy_chinh
    thoi_luong_giay: Optional[int] = None
    thanh_vien: Dict[str, ThanhVienPhong] = field(default_factory=dict)
    ma_tran_hien_tai: Optional[str] = None


@dataclass
class TranDau:
    ma_tran: str
    ma_xem: str
    che_do: str  # thuong | xep_hang | may | giai
    nguoi_choi_x: str
    nguoi_choi_o: Optional[str]
    ma_phong: Optional[str] = None
    che_do_thoi_gian: str = "tu_do"
    thoi_luong_giay: Optional[int] = None
    thoi_gian_x_con_lai: Optional[int] = None
    thoi_gian_o_con_lai: Optional[int] = None
    trang_thai: str = "dang_choi"  # dang_choi | tam_dung | ket_thuc
    luot_hien_tai: str = "X"
    phien_ban: int = 0
    ban_co: List[List[str]] = field(
        default_factory=lambda: [["" for _ in range(KICH_THUOC_BAN_CO)] for _ in range(KICH_THUOC_BAN_CO)]
    )
    nuoc_vua_di: Optional[Tuple[int, int]] = None
    khan_gia: List[str] = field(default_factory=list)
    cap_do_bot: str = "trung_binh"  # de | trung_binh | kho (chỉ dùng khi che_do == "may")
    ma_giai_dau: Optional[str] = None  # liên kết trận giải đấu (che_do == "giai")
    ma_tran_giai: Optional[str] = None  # mã fixture giai_dau_tran


class QuanLySanhVaGhepTran:
    """Quản lý phòng chơi, hàng đợi ghép trận FIFO (Thường & Xếp hạng) và khán giả."""

    def __init__(self, csdl: KhoDuLieu) -> None:
        self.csdl = csdl
        self._khoa = threading.RLock()
        self._phong: Dict[str, PhongChoi] = {}
        self._tran: Dict[str, TranDau] = {}
        self._ma_xem_toi_tran: Dict[str, str] = {}

        # Hàng đợi FIFO cho chế độ Thường và Xếp hạng
        self._hang_doi_thuong: Deque[str] = deque()
        self._hang_doi_xep_hang: Deque[str] = deque()

        # Chỉ mục nhanh theo người chơi
        self._phong_cua_nguoi: Dict[str, str] = {}
        self._tran_cua_nguoi: Dict[str, str] = {}
        self._xem_cua_nguoi: Dict[str, str] = {}

    def dang_trong_hang_doi(self, ma_nguoi_choi: str) -> bool:
        with self._khoa:
            return ma_nguoi_choi in self._hang_doi_thuong or ma_nguoi_choi in self._hang_doi_xep_hang

    # --- Tra cứu trận đấu (dùng cho đánh cờ, chat, đồng hồ, giải đấu) ---
    def lay_tran_cua_nguoi(self, ma_nguoi_choi: str) -> Optional[TranDau]:
        with self._khoa:
            ma_tran = self._tran_cua_nguoi.get(ma_nguoi_choi)
            return self._tran.get(ma_tran) if ma_tran else None

    def lay_tran_theo_ma(self, ma_tran: str) -> Optional[TranDau]:
        with self._khoa:
            return self._tran.get(ma_tran)

    def lay_danh_sach_tran_dang_dau(self) -> List[TranDau]:
        """Trả về các trận đang diễn ra/tạm dừng để luồng đồng hồ duyệt mỗi giây."""
        with self._khoa:
            return [t for t in self._tran.values() if t.trang_thai in ("dang_choi", "tam_dung")]

    # --- Chơi với máy (MOD-03) ---
    def choi_voi_may(self, ma_nguoi_choi: str, cap_do: Any = "trung_binh") -> List[Tuple[str, str, Dict[str, Any]]]:
        """Tạo trận 1 người vs Bot. Người chơi luôn cầm quân X (đi trước)."""
        cap_do_chuan = self._chuan_hoa_cap_do_bot(cap_do)
        with self._khoa:
            self._kiem_tra_ranh(ma_nguoi_choi)
            tran = self._tao_tran_dau(
                che_do="may",
                nguoi_x=ma_nguoi_choi,
                nguoi_o=None,
                che_do_thoi_gian="tu_do",
                thoi_luong_giay=None,
                cap_do_bot=cap_do_chuan,
            )
            return self._tao_thong_diep_bat_dau_tran(tran)

    @staticmethod
    def _chuan_hoa_cap_do_bot(cap_do: Any) -> str:
        if isinstance(cap_do, int):
            return {1: "de", 2: "trung_binh", 3: "kho"}.get(cap_do, "trung_binh")
        if isinstance(cap_do, str):
            k = cap_do.strip().lower()
            if k in ("1", "de", "dễ", "easy"):
                return "de"
            if k in ("3", "kho", "khó", "hard"):
                return "kho"
        return "trung_binh"

    def la_thanh_vien_chat(self, ma_nguoi_choi: str, ma_tran: Optional[str] = None, ma_phong: Optional[str] = None) -> bool:
        """Kiểm tra người chơi có phải thành viên trận/phòng để được chat."""
        with self._khoa:
            tran = self._tran.get((ma_tran or "").strip()) if ma_tran else None
            if tran is None:
                mt = self._tran_cua_nguoi.get(ma_nguoi_choi)
                tran = self._tran.get(mt) if mt else None
            if tran and tran.trang_thai in ("dang_choi", "tam_dung"):
                return ma_nguoi_choi in (tran.nguoi_choi_x, tran.nguoi_choi_o)
            ma_phong_thuc = (ma_phong or self._phong_cua_nguoi.get(ma_nguoi_choi) or "").strip().upper()
            phong = self._phong.get(ma_phong_thuc)
            return bool(phong and ma_nguoi_choi in phong.thanh_vien)

    # --- Trò chuyện trong phòng/trận (MOD-03/N09.1) ---
    def gui_chat(
        self,
        ma_nguoi_choi: str,
        ma_tran: Optional[str],
        ma_phong: Optional[str],
        noi_dung: str,
    ) -> List[Tuple[str, str, Dict[str, Any]]]:
        noi_dung = (noi_dung or "").strip()
        if not noi_dung:
            raise LoiNghiepVu("INVALID_CHAT", "Nội dung chat không được để trống.")
        if len(noi_dung) > 300:
            raise LoiNghiepVu("MESSAGE_TOO_LONG", "Tin nhắn tối đa 300 ký tự.")

        hs = self.csdl.lay_nguoi_choi(ma_nguoi_choi) or {}
        ten_nguoi_gui = hs.get("ten_hien_thi", "?")

        with self._khoa:
            tran = self._tran.get((ma_tran or "").strip()) if ma_tran else None
            if tran is None:
                mt = self._tran_cua_nguoi.get(ma_nguoi_choi)
                tran = self._tran.get(mt) if mt else None

            if tran and tran.trang_thai in ("dang_choi", "tam_dung"):
                if ma_nguoi_choi not in (tran.nguoi_choi_x, tran.nguoi_choi_o):
                    raise LoiNghiepVu("NOT_IN_MATCH", "Chỉ người chơi trong trận mới được chat.")
                nguoi_nhan = [tran.nguoi_choi_x]
                if tran.nguoi_choi_o:
                    nguoi_nhan.append(tran.nguoi_choi_o)
                nguoi_nhan.extend(tran.khan_gia)
                goi = {
                    "ma_tran": tran.ma_tran,
                    "ma_phong": tran.ma_phong,
                    "ma_nguoi_gui": ma_nguoi_choi,
                    "ten_nguoi_gui": ten_nguoi_gui,
                    "noi_dung": noi_dung,
                }
                return [(ma, SV_TIN_NHAN_MOI, goi) for ma in nguoi_nhan]

            ma_phong_thuc = (ma_phong or self._phong_cua_nguoi.get(ma_nguoi_choi) or "").strip().upper()
            phong = self._phong.get(ma_phong_thuc)
            if phong and ma_nguoi_choi in phong.thanh_vien:
                goi = {
                    "ma_phong": phong.ma_phong,
                    "ma_tran": phong.ma_tran_hien_tai,
                    "ma_nguoi_gui": ma_nguoi_choi,
                    "ten_nguoi_gui": ten_nguoi_gui,
                    "noi_dung": noi_dung,
                }
                return [(ma, SV_TIN_NHAN_MOI, goi) for ma in list(phong.thanh_vien.keys())]

        raise LoiNghiepVu("NOT_IN_MATCH", "Bạn không ở trong phòng/trận nào để chat.")

    def _kiem_tra_ranh(self, ma_nguoi_choi: str) -> None:
        if ma_nguoi_choi in self._phong_cua_nguoi:
            raise LoiNghiepVu("ALREADY_IN_ROOM", "Bạn đang ở trong một phòng chơi.")
        if ma_nguoi_choi in self._tran_cua_nguoi:
            raise LoiNghiepVu("ALREADY_IN_MATCH", "Bạn đang ở trong một trận đấu.")
        if ma_nguoi_choi in self._xem_cua_nguoi:
            raise LoiNghiepVu("ALREADY_SPECTATING", "Vui lòng thoát chế độ xem đấu trước.")
        if self.dang_trong_hang_doi(ma_nguoi_choi):
            raise LoiNghiepVu("ALREADY_IN_QUEUE", "Bạn đang trong hàng đợi tìm trận.")

    # --- Quản lý Phòng chơi (MOD-02) ---
    def tao_phong(self, ma_nguoi_choi: str) -> List[Tuple[str, str, Dict[str, Any]]]:
        with self._khoa:
            self._kiem_tra_ranh(ma_nguoi_choi)
            ma_phong = self._sinh_ma_phong()
            phong = PhongChoi(
                ma_phong=ma_phong,
                ma_chu_phong=ma_nguoi_choi,
                thanh_vien={ma_nguoi_choi: ThanhVienPhong(ma_nguoi_choi=ma_nguoi_choi, phe_quan="X")},
            )
            self._phong[ma_phong] = phong
            self._phong_cua_nguoi[ma_nguoi_choi] = ma_phong
            return self._tao_thong_diep_phong(phong)

    def vao_phong(self, ma_nguoi_choi: str, ma_phong: str) -> List[Tuple[str, str, Dict[str, Any]]]:
        ma = (ma_phong or "").strip().upper()
        with self._khoa:
            self._kiem_tra_ranh(ma_nguoi_choi)
            phong = self._phong.get(ma)
            if not phong or phong.trang_thai == "dong":
                raise LoiNghiepVu("ROOM_NOT_FOUND", f"Không tìm thấy phòng '{ma}'.")
            if phong.trang_thai != "cho":
                raise LoiNghiepVu("ROOM_PLAYING", "Phòng đang thi đấu, không thể vào.")
            if len(phong.thanh_vien) >= 2:
                raise LoiNghiepVu("ROOM_FULL", "Phòng đã đủ 2 người chơi.")

            chu = phong.thanh_vien[phong.ma_chu_phong]
            phe_con_lai = "O" if chu.phe_quan == "X" else "X"
            phong.thanh_vien[ma_nguoi_choi] = ThanhVienPhong(
                ma_nguoi_choi=ma_nguoi_choi,
                phe_quan=phe_con_lai,
            )
            self._phong_cua_nguoi[ma_nguoi_choi] = ma
            return self._tao_thong_diep_phong(phong)

    def chon_quan(
        self, ma_nguoi_choi: str, ma_phong: str, phe_quan: str
    ) -> List[Tuple[str, str, Dict[str, Any]]]:
        if phe_quan not in ("X", "O"):
            raise LoiNghiepVu("INVALID_PIECE", "Phe quân phải là 'X' hoặc 'O'.")
        with self._khoa:
            phong = self._lay_phong_chu(ma_nguoi_choi, ma_phong)
            phe_khach = "O" if phe_quan == "X" else "X"
            for tv in phong.thanh_vien.values():
                tv.phe_quan = phe_quan if tv.ma_nguoi_choi == phong.ma_chu_phong else phe_khach
                tv.da_san_sang = False
            return self._tao_thong_diep_phong(phong)

    def chon_thoi_gian(
        self,
        ma_nguoi_choi: str,
        ma_phong: str,
        che_do_thoi_gian: str,
        thoi_luong_giay: Optional[int],
    ) -> List[Tuple[str, str, Dict[str, Any]]]:
        if che_do_thoi_gian not in ("tu_do", "tuy_chinh"):
            raise LoiNghiepVu("INVALID_TIME_MODE", "Chế độ thời gian phải là 'tu_do' hoặc 'tuy_chinh'.")
        if che_do_thoi_gian == "tuy_chinh" and (not thoi_luong_giay or int(thoi_luong_giay) <= 0):
            raise LoiNghiepVu("INVALID_DURATION", "Thời lượng tùy chỉnh phải lớn hơn 0 giây.")

        with self._khoa:
            phong = self._lay_phong_chu(ma_nguoi_choi, ma_phong)
            phong.che_do_thoi_gian = che_do_thoi_gian
            phong.thoi_luong_giay = int(thoi_luong_giay) if che_do_thoi_gian == "tuy_chinh" else None
            return self._tao_thong_diep_phong(phong)

    def san_sang(
        self, ma_nguoi_choi: str, ma_phong: str, da_san_sang: bool = True
    ) -> List[Tuple[str, str, Dict[str, Any]]]:
        with self._khoa:
            ma = (ma_phong or "").strip().upper()
            phong = self._phong.get(ma)
            if not phong or ma_nguoi_choi not in phong.thanh_vien:
                raise LoiNghiepVu("NOT_IN_ROOM", "Bạn không ở trong phòng này.")
            if phong.trang_thai != "cho":
                raise LoiNghiepVu("ROOM_PLAYING", "Phòng không ở trạng thái chờ.")

            phong.thanh_vien[ma_nguoi_choi].da_san_sang = bool(da_san_sang)

            if len(phong.thanh_vien) == 2 and all(tv.da_san_sang for tv in phong.thanh_vien.values()):
                tv_x = next(tv for tv in phong.thanh_vien.values() if tv.phe_quan == "X")
                tv_o = next(tv for tv in phong.thanh_vien.values() if tv.phe_quan == "O")
                tran = self._tao_tran_dau(
                    che_do="thuong",
                    nguoi_x=tv_x.ma_nguoi_choi,
                    nguoi_o=tv_o.ma_nguoi_choi,
                    ma_phong=phong.ma_phong,
                    che_do_thoi_gian=phong.che_do_thoi_gian,
                    thoi_luong_giay=phong.thoi_luong_giay,
                )
                phong.trang_thai = "dang_choi"
                phong.ma_tran_hien_tai = tran.ma_tran
                return self._tao_thong_diep_bat_dau_tran(tran)

            return self._tao_thong_diep_phong(phong)

    def roi_phong(
        self, ma_nguoi_choi: str, ma_phong: Optional[str] = None, ma_tran: Optional[str] = None
    ) -> List[Tuple[str, str, Dict[str, Any]]]:
        """Rời phòng chờ hoặc rời trận đấu đang diễn ra."""
        thong_diep: List[Tuple[str, str, Dict[str, Any]]] = []
        with self._khoa:
            ma_tran_thuc = ma_tran or self._tran_cua_nguoi.get(ma_nguoi_choi)
            if ma_tran_thuc and ma_tran_thuc in self._tran:
                tran = self._tran[ma_tran_thuc]
                if tran.trang_thai in ("dang_choi", "tam_dung"):
                    thong_diep.extend(self._ket_thuc_tran_do_roi(tran, ma_nguoi_choi, ly_do="roi_tran"))
                else:
                    self._tran_cua_nguoi.pop(ma_nguoi_choi, None)

            ma_phong_thuc = (ma_phong or self._phong_cua_nguoi.get(ma_nguoi_choi) or "").strip().upper()
            if ma_phong_thuc and ma_phong_thuc in self._phong:
                phong = self._phong[ma_phong_thuc]
                phong.thanh_vien.pop(ma_nguoi_choi, None)
                self._phong_cua_nguoi.pop(ma_nguoi_choi, None)
                if not phong.thanh_vien:
                    phong.trang_thai = "dong"
                    self._phong.pop(ma_phong_thuc, None)
                else:
                    if phong.ma_chu_phong == ma_nguoi_choi:
                        chu_moi = next(iter(phong.thanh_vien.keys()))
                        phong.ma_chu_phong = chu_moi
                    phong.trang_thai = "cho"
                    for tv in phong.thanh_vien.values():
                        tv.da_san_sang = False
                    thong_diep.extend(self._tao_thong_diep_phong(phong))
        return thong_diep

    # --- Ghép trận FIFO (MOD-02) ---
    def tim_tran(
        self, ma_nguoi_choi: str, loai_hang_doi: str
    ) -> Optional[List[Tuple[str, str, Dict[str, Any]]]]:
        if loai_hang_doi not in ("thuong", "xep_hang"):
            raise LoiNghiepVu("INVALID_QUEUE", "Loại hàng đợi phải là 'thuong' hoặc 'xep_hang'.")

        with self._khoa:
            self._kiem_tra_ranh(ma_nguoi_choi)
            ho_so = self.csdl.lay_nguoi_choi(ma_nguoi_choi)
            if not ho_so:
                raise LoiNghiepVu("PLAYER_NOT_FOUND", "Không tìm thấy người chơi.")

            if loai_hang_doi == "xep_hang":
                hinh_phat = ho_so.get("hinh_phat")
                if hinh_phat and (hinh_phat.get("con_lai_giay", 0) > 0 or hinh_phat.get("bat_buoc_dau_thuong")):
                    raise LoiNghiepVu(
                        "RANK_BANNED",
                        "Bạn đang bị tạm cấm Đấu xếp hạng. Vui lòng hoàn thành trận Đấu thường hoặc chờ hết phạt.",
                    )

                doi_thu = self._tim_doi_thu_xep_hang_fifo(ho_so["bac_xep_hang"])
                if doi_thu is None:
                    self._hang_doi_xep_hang.append(ma_nguoi_choi)
                    return None

                nguoi_x, nguoi_o = doi_thu, ma_nguoi_choi
                tran = self._tao_tran_dau(
                    che_do="xep_hang",
                    nguoi_x=nguoi_x,
                    nguoi_o=nguoi_o,
                    che_do_thoi_gian="nhanh_7_phut",
                    thoi_luong_giay=THOI_GIAN_NHANH_GIAY,
                )
                return self._tao_thong_diep_bat_dau_tran(tran)

            # Hàng đợi Đấu thường thuần FIFO
            if not self._hang_doi_thuong:
                self._hang_doi_thuong.append(ma_nguoi_choi)
                return None

            nguoi_x = self._hang_doi_thuong.popleft()
            tran = self._tao_tran_dau(
                che_do="thuong",
                nguoi_x=nguoi_x,
                nguoi_o=ma_nguoi_choi,
                che_do_thoi_gian="tu_do",
                thoi_luong_giay=None,
            )
            return self._tao_thong_diep_bat_dau_tran(tran)

    def huy_tim_tran(self, ma_nguoi_choi: str) -> None:
        with self._khoa:
            for hang_doi in (self._hang_doi_thuong, self._hang_doi_xep_hang):
                if ma_nguoi_choi in hang_doi:
                    hang_doi.remove(ma_nguoi_choi)

    def _tim_doi_thu_xep_hang_fifo(self, bac_nguoi_tim: str) -> Optional[str]:
        idx_tim = THU_TU_BAC_RANK.index(bac_nguoi_tim)
        for ung_vien in list(self._hang_doi_xep_hang):
            ho_so_uv = self.csdl.lay_nguoi_choi(ung_vien)
            if not ho_so_uv:
                self._hang_doi_xep_hang.remove(ung_vien)
                continue
            idx_uv = THU_TU_BAC_RANK.index(ho_so_uv["bac_xep_hang"])
            if abs(idx_tim - idx_uv) <= 1:
                self._hang_doi_xep_hang.remove(ung_vien)
                return ung_vien
        return None

    # --- Xem đấu khán giả (MOD-07) ---
    def lay_phong_dang_dau(self) -> List[Dict[str, Any]]:
        with self._khoa:
            ket_qua: List[Dict[str, Any]] = []
            for tran in self._tran.values():
                if tran.trang_thai not in ("dang_choi", "tam_dung"):
                    continue
                hs_x = self.csdl.lay_nguoi_choi(tran.nguoi_choi_x) or {}
                hs_o = self.csdl.lay_nguoi_choi(tran.nguoi_choi_o) if tran.nguoi_choi_o else {}
                ket_qua.append(
                    {
                        "ma_xem": tran.ma_xem,
                        "ma_tran": tran.ma_tran,
                        "che_do": tran.che_do,
                        "ten_x": hs_x.get("ten_hien_thi", "?"),
                        "bac_x": hs_x.get("bac_xep_hang", "-"),
                        "ten_o": (hs_o or {}).get("ten_hien_thi", "Máy" if tran.che_do == "may" else "?"),
                        "bac_o": (hs_o or {}).get("bac_xep_hang", "-"),
                        "so_khan_gia": len(tran.khan_gia),
                    }
                )
            return ket_qua

    def xem_dau(self, ma_nguoi_choi: str, ma_xem: str) -> List[Tuple[str, str, Dict[str, Any]]]:
        ma = (ma_xem or "").strip().upper()
        with self._khoa:
            self._kiem_tra_ranh(ma_nguoi_choi)
            ma_tran = self._ma_xem_toi_tran.get(ma)
            tran = self._tran.get(ma_tran) if ma_tran else None
            if not tran or tran.trang_thai not in ("dang_choi", "tam_dung"):
                raise LoiNghiepVu("MATCH_NOT_FOUND", f"Không tìm thấy trận đang đấu với mã '{ma}'.")

            if ma_nguoi_choi not in tran.khan_gia:
                tran.khan_gia.append(ma_nguoi_choi)
            self._xem_cua_nguoi[ma_nguoi_choi] = tran.ma_tran

            thong_diep: List[Tuple[str, str, Dict[str, Any]]] = [
                (
                    ma_nguoi_choi,
                    SV_TRANG_THAI_PHONG,
                    self._dong_goi_tran(tran, phe_quan="X", la_khan_gia=True),
                )
            ]
            thong_diep.extend(self._tao_thong_diep_khan_gia(tran))
            return thong_diep

    def thoat_xem(self, ma_nguoi_choi: str, ma_tran: Optional[str] = None) -> List[Tuple[str, str, Dict[str, Any]]]:
        with self._khoa:
            ma_tran_thuc = ma_tran or self._xem_cua_nguoi.pop(ma_nguoi_choi, None)
            self._xem_cua_nguoi.pop(ma_nguoi_choi, None)
            if not ma_tran_thuc or ma_tran_thuc not in self._tran:
                return []
            tran = self._tran[ma_tran_thuc]
            if ma_nguoi_choi in tran.khan_gia:
                tran.khan_gia.remove(ma_nguoi_choi)
            return self._tao_thong_diep_khan_gia(tran)

    # --- Tạo trận trực tiếp (Chơi lại / Giải đấu) ---
    def tao_tran_truc_tiep(
        self,
        nguoi_x: str,
        nguoi_o: str,
        che_do: str = "thuong",
        **kwargs: Any,
    ) -> Tuple[TranDau, List[Tuple[str, str, Dict[str, Any]]]]:
        """Tạo trận giữa hai người chơi đã xác định (dùng cho CHOI_LAI)."""
        with self._khoa:
            self._kiem_tra_ranh(nguoi_x)
            self._kiem_tra_ranh(nguoi_o)
            tran = self._tao_tran_dau(che_do=che_do, nguoi_x=nguoi_x, nguoi_o=nguoi_o, **kwargs)
            return tran, self._tao_thong_diep_bat_dau_tran(tran)

    def choi_lai_trong_phong(self, ma_phong: str) -> Tuple[TranDau, List[Tuple[str, str, Dict[str, Any]]]]:
        """Bắt đầu ván mới ngay trong phòng tự tạo khi cả 2 người chơi đồng ý chơi lại."""
        ma = (ma_phong or "").strip().upper()
        with self._khoa:
            phong = self._phong.get(ma)
            if not phong or phong.trang_thai == "dong":
                raise LoiNghiepVu("ROOM_NOT_FOUND", "Phòng chơi không còn tồn tại.")
            if phong.trang_thai != "cho":
                raise LoiNghiepVu("ROOM_PLAYING", "Phòng đang trong trận đấu khác.")
            if len(phong.thanh_vien) != 2:
                raise LoiNghiepVu("ROOM_NOT_READY", "Đối thủ đã rời phòng, không thể chơi lại.")

            for ma_tv in phong.thanh_vien:
                if ma_tv in self._tran_cua_nguoi:
                    raise LoiNghiepVu("ALREADY_IN_MATCH", "Một người chơi đang ở trong trận đấu khác.")

            tv_x = next(tv for tv in phong.thanh_vien.values() if tv.phe_quan == "X")
            tv_o = next(tv for tv in phong.thanh_vien.values() if tv.phe_quan == "O")
            tran = self._tao_tran_dau(
                che_do="thuong",
                nguoi_x=tv_x.ma_nguoi_choi,
                nguoi_o=tv_o.ma_nguoi_choi,
                ma_phong=phong.ma_phong,
                che_do_thoi_gian=phong.che_do_thoi_gian,
                thoi_luong_giay=phong.thoi_luong_giay,
            )
            phong.trang_thai = "dang_choi"
            phong.ma_tran_hien_tai = tran.ma_tran
            for tv in phong.thanh_vien.values():
                tv.da_san_sang = True
            return tran, self._tao_thong_diep_bat_dau_tran(tran)

    def dung_tran_giai(
        self, fixture: Dict[str, Any]
    ) -> Tuple[TranDau, List[Tuple[str, str, Dict[str, Any]]]]:
        """Dựng TranDau thật từ fixture giai_dau_tran (che_do='giai', 7 phút)."""
        with self._khoa:
            self._kiem_tra_ranh(fixture["ma_nguoi_choi_1"])
            self._kiem_tra_ranh(fixture["ma_nguoi_choi_2"])
            tran = self._tao_tran_dau(
                che_do="giai",
                nguoi_x=fixture["ma_nguoi_choi_1"],
                nguoi_o=fixture["ma_nguoi_choi_2"],
                che_do_thoi_gian="nhanh_7_phut",
                thoi_luong_giay=THOI_GIAN_NHANH_GIAY,
                ma_giai_dau=fixture.get("ma_giai_dau"),
                ma_tran_giai=fixture.get("ma_tran_giai"),
            )
            return tran, self._tao_thong_diep_bat_dau_tran(tran)

    # --- Mất kết nối & Khôi phục phiên 60s (MOD-04) ---
    def xu_ly_mat_ket_noi(self, ma_nguoi_choi: str) -> Tuple[Optional[str], List[Tuple[str, str, Dict[str, Any]]]]:
        """Dọn hàng đợi/khán giả; nếu đang đấu thì tạm dừng trận và trả về mã đối thủ."""
        with self._khoa:
            self.huy_tim_tran(ma_nguoi_choi)
            if ma_nguoi_choi in self._xem_cua_nguoi:
                return None, self.thoat_xem(ma_nguoi_choi)

            ma_tran = self._tran_cua_nguoi.get(ma_nguoi_choi)
            if ma_tran and ma_tran in self._tran:
                tran = self._tran[ma_tran]
                if tran.trang_thai == "dang_choi":
                    tran.trang_thai = "tam_dung"
                    doi_thu = tran.nguoi_choi_o if tran.nguoi_choi_x == ma_nguoi_choi else tran.nguoi_choi_x
                    return doi_thu, []

            if ma_nguoi_choi in self._phong_cua_nguoi:
                return None, self.roi_phong(ma_nguoi_choi)
            return None, []

    def xu_ly_het_han_khoi_phuc(self, ma_nguoi_choi: str) -> List[Tuple[str, str, Dict[str, Any]]]:
        """Hết 60 giây chờ khôi phục -> xử thua người mất kết nối."""
        with self._khoa:
            ma_tran = self._tran_cua_nguoi.get(ma_nguoi_choi)
            if not ma_tran or ma_tran not in self._tran:
                return []
            tran = self._tran[ma_tran]
            if tran.trang_thai != "tam_dung":
                return []
            return self._ket_thuc_tran_do_roi(tran, ma_nguoi_choi, ly_do="mat_ket_noi")

    def lay_trang_thai_khi_khoi_phuc(
        self, ma_nguoi_choi: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Trả về (phong_hoac_tran, ma_doi_thu_can_bao_ket_noi_lai)."""
        with self._khoa:
            ma_tran = self._tran_cua_nguoi.get(ma_nguoi_choi)
            if ma_tran and ma_tran in self._tran:
                tran = self._tran[ma_tran]
                if tran.trang_thai in ("dang_choi", "tam_dung"):
                    tran.trang_thai = "dang_choi"
                    phe = "X" if tran.nguoi_choi_x == ma_nguoi_choi else "O"
                    doi_thu = tran.nguoi_choi_o if phe == "X" else tran.nguoi_choi_x
                    return self._dong_goi_tran(tran, phe_quan=phe, la_khan_gia=False), doi_thu

            ma_phong = self._phong_cua_nguoi.get(ma_nguoi_choi)
            if ma_phong and ma_phong in self._phong:
                phong = self._phong[ma_phong]
                return self._dong_goi_phong(phong, ma_nguoi_choi), None

            return None, None

    # --- Nội bộ ---
    def _lay_phong_chu(self, ma_nguoi_choi: str, ma_phong: Optional[str]) -> PhongChoi:
        ma = (ma_phong or self._phong_cua_nguoi.get(ma_nguoi_choi) or "").strip().upper()
        phong = self._phong.get(ma)
        if not phong or ma_nguoi_choi not in phong.thanh_vien:
            raise LoiNghiepVu("NOT_IN_ROOM", "Bạn không ở trong phòng này.")
        if phong.ma_chu_phong != ma_nguoi_choi:
            raise LoiNghiepVu("NOT_HOST", "Chỉ chủ phòng mới được phép thay đổi cài đặt.")
        if phong.trang_thai != "cho":
            raise LoiNghiepVu("ROOM_PLAYING", "Không thể thay đổi khi trận đấu đã bắt đầu.")
        return phong

    def _tao_tran_dau(
        self,
        che_do: str,
        nguoi_x: str,
        nguoi_o: Optional[str],
        ma_phong: Optional[str] = None,
        che_do_thoi_gian: str = "tu_do",
        thoi_luong_giay: Optional[int] = None,
        cap_do_bot: str = "trung_binh",
        ma_giai_dau: Optional[str] = None,
        ma_tran_giai: Optional[str] = None,
    ) -> TranDau:
        ma_tran = str(uuid.uuid4())
        ma_xem = self._sinh_ma_xem()
        tran = TranDau(
            ma_tran=ma_tran,
            ma_xem=ma_xem,
            che_do=che_do,
            nguoi_choi_x=nguoi_x,
            nguoi_choi_o=nguoi_o,
            ma_phong=ma_phong,
            che_do_thoi_gian=che_do_thoi_gian,
            thoi_luong_giay=thoi_luong_giay,
            thoi_gian_x_con_lai=thoi_luong_giay,
            thoi_gian_o_con_lai=thoi_luong_giay,
            cap_do_bot=cap_do_bot,
            ma_giai_dau=ma_giai_dau,
            ma_tran_giai=ma_tran_giai,
        )
        self._tran[ma_tran] = tran
        self._ma_xem_toi_tran[ma_xem] = ma_tran
        self._tran_cua_nguoi[nguoi_x] = ma_tran
        if nguoi_o:
            self._tran_cua_nguoi[nguoi_o] = ma_tran
        return tran

    def _ket_thuc_tran_do_roi(
        self, tran: TranDau, nguoi_thua: str, ly_do: str
    ) -> List[Tuple[str, str, Dict[str, Any]]]:
        tran.trang_thai = "ket_thuc"
        phe_thang = "O" if tran.nguoi_choi_x == nguoi_thua else "X"
        ket_qua = "O_THANG" if phe_thang == "O" else "X_THANG"
        nguoi_thang = tran.nguoi_choi_o if phe_thang == "O" else tran.nguoi_choi_x

        self._tran_cua_nguoi.pop(tran.nguoi_choi_x, None)
        if tran.nguoi_choi_o:
            self._tran_cua_nguoi.pop(tran.nguoi_choi_o, None)

        if tran.che_do != "may":
            self.csdl.ap_dung_hinh_phat_roi_tran(nguoi_thua, tran.ma_tran, giay_cam=30)

        goi_ket_thuc = {
            "ma_tran": tran.ma_tran,
            "ket_qua": ket_qua,
            "ly_do_ket_thuc": ly_do,
            "ma_nguoi_thang": nguoi_thang,
            "thong_bao": f"Người chơi {phe_thang} thắng do đối thủ {'mất kết nối quá 60s' if ly_do == 'mat_ket_noi' else 'rời trận'}!",
        }
        nguoi_nhan = [nguoi_thang] if nguoi_thang else []
        nguoi_nhan.extend(tran.khan_gia)
        for kg in tran.khan_gia:
            self._xem_cua_nguoi.pop(kg, None)
        tran.khan_gia.clear()
        self._ma_xem_toi_tran.pop(tran.ma_xem, None)
        return [(ma, SV_KET_THUC_TRAN, goi_ket_thuc) for ma in nguoi_nhan]

    def don_dep_sau_ket_thuc(self, ma_tran: str) -> None:
        """Giải phóng chỉ mục người chơi/khán giả/mã xem và đưa phòng về trạng thái chờ sau khi trận kết thúc."""
        with self._khoa:
            tran = self._tran.get(ma_tran)
            if not tran:
                return
            for ma in (tran.nguoi_choi_x, tran.nguoi_choi_o):
                if ma and self._tran_cua_nguoi.get(ma) == ma_tran:
                    self._tran_cua_nguoi.pop(ma, None)
            for kg in tran.khan_gia:
                if self._xem_cua_nguoi.get(kg) == ma_tran:
                    self._xem_cua_nguoi.pop(kg, None)
            tran.khan_gia.clear()
            self._ma_xem_toi_tran.pop(tran.ma_xem, None)
            if tran.ma_phong and tran.ma_phong in self._phong:
                phong = self._phong[tran.ma_phong]
                if phong.ma_tran_hien_tai == ma_tran:
                    phong.trang_thai = "cho"
                    phong.ma_tran_hien_tai = None
                    for tv in phong.thanh_vien.values():
                        tv.da_san_sang = False

    def _dong_goi_phong(self, phong: PhongChoi, ma_nguoi_nhan: str) -> Dict[str, Any]:
        tv_toi = phong.thanh_vien[ma_nguoi_nhan]
        tv_x = next((tv for tv in phong.thanh_vien.values() if tv.phe_quan == "X"), None)
        tv_o = next((tv for tv in phong.thanh_vien.values() if tv.phe_quan == "O"), None)
        hs_x = self.csdl.lay_nguoi_choi(tv_x.ma_nguoi_choi) if tv_x else None
        hs_o = self.csdl.lay_nguoi_choi(tv_o.ma_nguoi_choi) if tv_o else None

        return {
            "ma_phong": phong.ma_phong,
            "ma_tran": phong.ma_tran_hien_tai,
            "che_do": "thuong",
            "la_chu_phong": phong.ma_chu_phong == ma_nguoi_nhan,
            "la_khan_gia": False,
            "phe_quan": tv_toi.phe_quan,
            "da_san_sang": tv_toi.da_san_sang,
            "luot_hien_tai": "X",
            "phien_ban": 0,
            "trang_thai": phong.trang_thai,
            "che_do_thoi_gian": phong.che_do_thoi_gian,
            "thoi_luong_giay": phong.thoi_luong_giay,
            "ten_x": hs_x["ten_hien_thi"] if hs_x else "Chờ người chơi...",
            "ten_o": hs_o["ten_hien_thi"] if hs_o else "Chờ người chơi...",
            "thoi_gian_tran_con_lai": phong.thoi_luong_giay,
            "thoi_gian_x_con_lai": phong.thoi_luong_giay,
            "thoi_gian_o_con_lai": phong.thoi_luong_giay,
        }

    def _dong_goi_tran(self, tran: TranDau, phe_quan: str, la_khan_gia: bool) -> Dict[str, Any]:
        hs_x = self.csdl.lay_nguoi_choi(tran.nguoi_choi_x) or {}
        hs_o = self.csdl.lay_nguoi_choi(tran.nguoi_choi_o) if tran.nguoi_choi_o else {}
        return {
            "ma_phong": tran.ma_phong,
            "ma_tran": tran.ma_tran,
            "ma_xem": tran.ma_xem,
            "che_do": tran.che_do,
            "la_chu_phong": False,
            "la_khan_gia": la_khan_gia,
            "phe_quan": phe_quan,
            "luot_hien_tai": tran.luot_hien_tai,
            "phien_ban": tran.phien_ban,
            "trang_thai": tran.trang_thai,
            "ten_x": hs_x.get("ten_hien_thi", "?"),
            "ten_o": (hs_o or {}).get("ten_hien_thi", "Máy" if tran.che_do == "may" else "?"),
            "ban_co": [hang[:] for hang in tran.ban_co],
            "nuoc_vua_di": list(tran.nuoc_vua_di) if tran.nuoc_vua_di else None,
            "thoi_gian_tran_con_lai": tran.thoi_luong_giay,
            "thoi_gian_x_con_lai": tran.thoi_gian_x_con_lai,
            "thoi_gian_o_con_lai": tran.thoi_gian_o_con_lai,
        }

    def _tao_thong_diep_phong(self, phong: PhongChoi) -> List[Tuple[str, str, Dict[str, Any]]]:
        return [
            (ma, SV_TRANG_THAI_PHONG, self._dong_goi_phong(phong, ma))
            for ma in list(phong.thanh_vien.keys())
        ]

    def _tao_thong_diep_bat_dau_tran(self, tran: TranDau) -> List[Tuple[str, str, Dict[str, Any]]]:
        ket_qua = [(tran.nguoi_choi_x, SV_BAT_DAU_TRAN, self._dong_goi_tran(tran, "X", False))]
        if tran.nguoi_choi_o:
            ket_qua.append((tran.nguoi_choi_o, SV_BAT_DAU_TRAN, self._dong_goi_tran(tran, "O", False)))
        return ket_qua

    def _tao_thong_diep_khan_gia(self, tran: TranDau) -> List[Tuple[str, str, Dict[str, Any]]]:
        ds_ten = [
            (self.csdl.lay_nguoi_choi(kg) or {}).get("ten_hien_thi", "Khán giả")
            for kg in tran.khan_gia
        ]
        du_lieu = {"ma_tran": tran.ma_tran, "danh_sach_khan_gia": ds_ten}
        nguoi_nhan = [tran.nguoi_choi_x]
        if tran.nguoi_choi_o:
            nguoi_nhan.append(tran.nguoi_choi_o)
        nguoi_nhan.extend(tran.khan_gia)
        return [(ma, SV_DS_KHAN_GIA, du_lieu) for ma in nguoi_nhan]

    def _sinh_ma_phong(self) -> str:
        while True:
            ma = f"P-{random.randint(1000, 9999)}"
            if ma not in self._phong:
                return ma

    def _sinh_ma_xem(self) -> str:
        while True:
            ma = f"XEM-{random.randint(1000, 9999)}"
            if ma not in self._ma_xem_toi_tran:
                return ma
