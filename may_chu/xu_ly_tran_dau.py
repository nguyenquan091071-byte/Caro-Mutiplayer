import time
import threading
from typing import Dict, List, Optional, Tuple

KICH_THUOC_BAN_CO = 19
TRONG = 0
QUAN_X = 1
QUAN_O = 2


class DongHoTranDau:
    """Quản lý 3 đồng hồ: Tổng thời gian ván, Thời gian mỗi lượt, và Chờ kết nối lại."""

    def __init__(
        self,
        tong_thoi_gian: float = 600.0,
        thoi_gian_luot: float = 30.0,
        thoi_gian_cho_ket_noi: float = 60.0,
    ):
        # 1. Đồng hồ tổng quỹ thời gian của từng người chơi (giây)
        self.tong_con_lai: Dict[int, float] = {
            QUAN_X: tong_thoi_gian,
            QUAN_O: tong_thoi_gian,
        }
        # 2. Đồng hồ đếm ngược từng lượt đi (giây)
        self.gioi_han_luot: float = thoi_gian_luot
        self.moc_bat_dau_luot: float = time.time()

        # 3. Đồng hồ chờ kết nối lại khi rớt mạng (giây)
        self.gioi_han_rot_mang: float = thoi_gian_cho_ket_noi
        self.moc_rot_mang: Dict[int, Optional[float]] = {
            QUAN_X: None,
            QUAN_O: None,
        }

    def bat_dau_luot_moi(self) -> None:
        self.moc_bat_dau_luot = time.time()

    def danh_dau_rot_mang(self, quan: int) -> None:
        if self.moc_rot_mang.get(quan) is None:
            self.moc_rot_mang[quan] = time.time()

    def xoa_dau_rot_mang(self, quan: int) -> None:
        self.moc_rot_mang[quan] = None

    def kiem_tra_het_gio(self, quan_hien_tai: int) -> Tuple[bool, Optional[int], str]:
        """
        Kiểm tra toàn bộ 3 đồng hồ.
        Trả về: (da_het_gio, quan_bi_xet_thua, ly_do)
        """
        bay_gio = time.time()

        # Kiểm tra đồng hồ rớt mạng (ưu tiên kiểm tra cả 2 người chơi)
        for quan, moc in self.moc_rot_mang.items():
            if moc is not None and (bay_gio - moc) > self.gioi_han_rot_mang:
                return True, quan, "HET_GIO_KET_NOI_LAI"

        # Kiểm tra đồng hồ lượt đi hiện tại
        da_troi_qua = bay_gio - self.moc_bat_dau_luot
        if da_troi_qua > self.gioi_han_luot:
            return True, quan_hien_tai, "HET_GIO_LUOT"

        # Kiểm tra đồng hồ tổng ván đấu của người đang giữ lượt
        if self.tong_con_lai[quan_hien_tai] - da_troi_qua <= 0:
            self.tong_con_lai[quan_hien_tai] = 0.0
            return True, quan_hien_tai, "HET_TONG_THOI_GIAN"

        return False, None, ""

    def chot_thoi_gian_sau_nuoc_di(self, quan_vua_danh: int) -> None:
        """Trừ thời gian suy nghĩ vào tổng quỹ giờ và đặt lại mốc lượt mới."""
        bay_gio = time.time()
        da_troi_qua = bay_gio - self.moc_bat_dau_luot
        self.tong_con_lai[quan_vua_danh] = max(0.0, self.tong_con_lai[quan_vua_danh] - da_troi_qua)
        self.moc_bat_dau_luot = bay_gio

    def lay_trang_thai_dong_ho(self, quan_hien_tai: int, da_ket_thuc: bool = False) -> dict:
        """Xuất số giây còn lại của cả 3 đồng hồ để đồng bộ xuống Client."""
        bay_gio = time.time()
        da_troi_qua = 0.0 if da_ket_thuc else (bay_gio - self.moc_bat_dau_luot)

        luot_con_lai = max(0.0, self.gioi_han_luot - da_troi_qua)
        tong_x = self.tong_con_lai[QUAN_X] - (da_troi_qua if quan_hien_tai == QUAN_X else 0.0)
        tong_o = self.tong_con_lai[QUAN_O] - (da_troi_qua if quan_hien_tai == QUAN_O else 0.0)

        rot_mang_x = (
            max(0.0, round(self.gioi_han_rot_mang - (bay_gio - self.moc_rot_mang[QUAN_X]), 1))
            if self.moc_rot_mang[QUAN_X] is not None
            else None
        )
        rot_mang_o = (
            max(0.0, round(self.gioi_han_rot_mang - (bay_gio - self.moc_rot_mang[QUAN_O]), 1))
            if self.moc_rot_mang[QUAN_O] is not None
            else None
        )

        return {
            "luot_con_lai": round(luot_con_lai, 1),
            "tong_x": round(max(0.0, tong_x), 1),
            "tong_o": round(max(0.0, tong_o), 1),
            "rot_mang_con_lai_x": rot_mang_x,
            "rot_mang_con_lai_o": rot_mang_o,
        }


class TranDauRAM:
    """Lưu trữ và xử lý trạng thái một ván cờ 19x19 trên RAM (Thread-safe)."""

    def __init__(
        self,
        ma_phong: str,
        nguoi_choi_x: str,
        nguoi_choi_o: str,
        la_dau_voi_bot: bool = False,
        cap_do_bot: int = 1,
    ):
        self.ma_phong = ma_phong
        self.nguoi_choi: Dict[int, str] = {
            QUAN_X: nguoi_choi_x,
            QUAN_O: nguoi_choi_o,
        }
        self.la_dau_voi_bot = la_dau_voi_bot
        self.cap_do_bot = cap_do_bot

        self.ban_co: List[List[int]] = [
            [TRONG for _ in range(KICH_THUOC_BAN_CO)] for _ in range(KICH_THUOC_BAN_CO)
        ]
        self.lich_su_nuoc_di: List[Tuple[int, int, int]] = []
        self.luot_hien_tai: int = QUAN_X
        self.da_ket_thuc: bool = False
        self.nguoi_thang: Optional[int] = None
        self.ly_do_ket_thuc: str = ""

        self.dong_ho = DongHoTranDau()
        self.khoa = threading.Lock()

    def lay_quan_cua_user(self, user_id: str) -> Optional[int]:
        for quan, uid in self.nguoi_choi.items():
            if uid == user_id:
                return quan
        return None

    def sao_chep_ban_co(self) -> List[List[int]]:
        """Tạo bản sao độc lập của ma trận 19x19 để truyền cho Bot tính toán."""
        with self.khoa:
            return [hang[:] for hang in self.ban_co]

    def tim_o_trong_du_phong(self) -> Optional[Tuple[int, int]]:
        """Tìm ô trống gần tâm bàn cờ nhất trong trường hợp Bot trả về tọa độ lỗi."""
        with self.khoa:
            tam = KICH_THUOC_BAN_CO // 2
            if self.ban_co[tam][tam] == TRONG:
                return tam, tam
            for h in range(KICH_THUOC_BAN_CO):
                for c in range(KICH_THUOC_BAN_CO):
                    if self.ban_co[h][c] == TRONG:
                        return h, c
            return None

    def kiem_tra_timeout_chu_dong(self) -> Optional[dict]:
        """Được luồng nền gọi mỗi giây để tự động kết thúc ván nếu hết giờ."""
        with self.khoa:
            if self.da_ket_thuc:
                return None

            het_gio, quan_thua, ly_do = self.dong_ho.kiem_tra_het_gio(self.luot_hien_tai)
            if not het_gio or quan_thua is None:
                return None

            self.da_ket_thuc = True
            self.nguoi_thang = QUAN_O if quan_thua == QUAN_X else QUAN_X
            self.ly_do_ket_thuc = ly_do
            return self._tao_goi_ket_qua(hop_le=True, nuoc_vua_danh=None)

    def danh_nuoc_co(self, user_id: str, hang: int, cot: int) -> dict:
        """Xử lý nước đi từ người chơi hoặc Bot."""
        with self.khoa:
            if self.da_ket_thuc:
                return {"hop_le": False, "loi": "TRAN_DAU_DA_KET_THUC"}

            quan = self.lay_quan_cua_user(user_id)
            if quan is None:
                return {"hop_le": False, "loi": "KHONG_THUOC_PHONG_NAY"}

            if quan != self.luot_hien_tai:
                return {"hop_le": False, "loi": "CHUA_TOI_LUOT"}

            # Kiểm tra đồng hồ trước khi chấp nhận nước đi
            het_gio, quan_thua, ly_do = self.dong_ho.kiem_tra_het_gio(quan)
            if het_gio and quan_thua is not None:
                self.da_ket_thuc = True
                self.nguoi_thang = QUAN_O if quan_thua == QUAN_X else QUAN_X
                self.ly_do_ket_thuc = ly_do
                # Không trả về quân cờ mới vì nước đi bị từ chối do đã hết giờ
                return self._tao_goi_ket_qua(hop_le=True, nuoc_vua_danh=None)

            # Kiểm tra chặt kiểu dữ liệu (tránh bool là lớp con của int trong Python)
            if type(hang) is not int or type(cot) is not int:
                return {"hop_le": False, "loi": "KIEU_TOA_DO_KHONG_HOP_LE"}

            if not (0 <= hang < KICH_THUOC_BAN_CO and 0 <= cot < KICH_THUOC_BAN_CO):
                return {"hop_le": False, "loi": "TOA_DO_NGOAI_BAN_CO"}

            if self.ban_co[hang][cot] != TRONG:
                return {"hop_le": False, "loi": "O_DA_CO_QUAN"}

            # Ghi nhận nước đi hợp lệ lên RAM
            self.ban_co[hang][cot] = quan
            self.lich_su_nuoc_di.append((hang, cot, quan))
            self.dong_ho.chot_thoi_gian_sau_nuoc_di(quan)

            if self._kiem_tra_thang(hang, cot, quan):
                self.da_ket_thuc = True
                self.nguoi_thang = quan
                self.ly_do_ket_thuc = "DU_5_QUAN"
            elif len(self.lich_su_nuoc_di) == KICH_THUOC_BAN_CO * KICH_THUOC_BAN_CO:
                self.da_ket_thuc = True
                self.nguoi_thang = None
                self.ly_do_ket_thuc = "HOA_CO"
            else:
                self.luot_hien_tai = QUAN_O if quan == QUAN_X else QUAN_X

            return self._tao_goi_ket_qua(
                hop_le=True,
                nuoc_vua_danh={"hang": hang, "cot": cot, "quan": quan},
            )

    def _kiem_tra_thang(self, hang: int, cot: int, quan: int) -> bool:
        """Quét 4 trục quanh ô vừa đánh. Độ phức tạp O(1)."""
        cac_huong = [(0, 1), (1, 0), (1, 1), (1, -1)]
        for dh, dc in cac_huong:
            dem = 1
            h, c = hang + dh, cot + dc
            while 0 <= h < KICH_THUOC_BAN_CO and 0 <= c < KICH_THUOC_BAN_CO and self.ban_co[h][c] == quan:
                dem += 1
                h += dh
                c += dc

            h, c = hang - dh, cot - dc
            while 0 <= h < KICH_THUOC_BAN_CO and 0 <= c < KICH_THUOC_BAN_CO and self.ban_co[h][c] == quan:
                dem += 1
                h -= dh
                c -= dc

            if dem >= 5:
                return True
        return False

    def _tao_goi_ket_qua(self, hop_le: bool, nuoc_vua_danh: Optional[dict]) -> dict:
        return {
            "hop_le": hop_le,
            "ma_phong": self.ma_phong,
            "nuoc_vua_danh": nuoc_vua_danh,
            "luot_tiep_theo": None if self.da_ket_thuc else self.luot_hien_tai,
            "da_ket_thuc": self.da_ket_thuc,
            "nguoi_thang": self.nguoi_thang,
            "ly_do_ket_thuc": self.ly_do_ket_thuc,
            "dong_ho": self.dong_ho.lay_trang_thai_dong_ho(self.luot_hien_tai, self.da_ket_thuc),
        }


class QuanLyTranDau:
    """Bộ điều phối tất cả các trận đấu đang diễn ra trên Server."""

    def __init__(self):
        self.danh_sach_tran: Dict[str, TranDauRAM] = {}
        self.khoa_he_thong = threading.Lock()

    def tao_tran_moi(
        self,
        ma_phong: str,
        nguoi_choi_x: str,
        nguoi_choi_o: str,
        la_dau_voi_bot: bool = False,
        cap_do_bot: int = 1,
    ) -> TranDauRAM:
        with self.khoa_he_thong:
            tran = TranDauRAM(ma_phong, nguoi_choi_x, nguoi_choi_o, la_dau_voi_bot, cap_do_bot)
            self.danh_sach_tran[ma_phong] = tran
            return tran

    def lay_tran(self, ma_phong: str) -> Optional[TranDauRAM]:
        with self.khoa_he_thong:
            return self.danh_sach_tran.get(ma_phong)

    def xoa_tran(self, ma_phong: str) -> None:
        with self.khoa_he_thong:
            self.danh_sach_tran.pop(ma_phong, None)

    def quet_het_gio_tat_ca_tran(self) -> List[dict]:
        """Gọi định kỳ mỗi 1 giây từ luồng nền để xử thua các phòng treo máy."""
        with self.khoa_he_thong:
            cac_tran = list(self.danh_sach_tran.values())

        ket_qua_het_gio = []
        for tran in cac_tran:
            kq = tran.kiem_tra_timeout_chu_dong()
            if kq is not None:
                ket_qua_het_gio.append(kq)
        return ket_qua_het_gio

    def xu_ly_nuoc_di(self, ma_phong: str, user_id: str, hang: int, cot: int, bot_engine=None) -> List[dict]:
        """Xử lý nước đi người chơi và kích hoạt Bot phản hồi nếu là chế độ PvE."""
        tran = self.lay_tran(ma_phong)
        if not tran:
            return [{"hop_le": False, "loi": "KHONG_TIM_THAY_TRAN_DAU"}]

        ket_qua_nguoi = tran.danh_nuoc_co(user_id, hang, cot)
        danh_sach_phan_hoi = [ket_qua_nguoi]

        if (
            ket_qua_nguoi.get("hop_le")
            and not ket_qua_nguoi.get("da_ket_thuc")
            and tran.la_dau_voi_bot
            and bot_engine is not None
        ):
            bot_id = tran.nguoi_choi[QUAN_O]
            ban_co_ban_sao = tran.sao_chep_ban_co()

            try:
                hang_bot, cot_bot = bot_engine.chon_nuoc_di(ban_co_ban_sao, QUAN_O, tran.cap_do_bot)
            except Exception:
                o_du_phong = tran.tim_o_trong_du_phong()
                if o_du_phong is None:
                    return danh_sach_phan_hoi
                hang_bot, cot_bot = o_du_phong

            ket_qua_bot = tran.danh_nuoc_co(bot_id, hang_bot, cot_bot)

            # Dự phòng nếu Bot chọn nhầm ô đã có quân hoặc ngoài biên
            if not ket_qua_bot.get("hop_le"):
                o_du_phong = tran.tim_o_trong_du_phong()
                if o_du_phong is not None:
                    ket_qua_bot = tran.danh_nuoc_co(bot_id, o_du_phong[0], o_du_phong[1])

            if ket_qua_bot.get("hop_le"):
                danh_sach_phan_hoi.append(ket_qua_bot)

        return danh_sach_phan_hoi
