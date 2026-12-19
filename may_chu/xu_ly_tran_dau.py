"""MOD-03: Lõi đánh cờ 19x19 trên RAM, quản lý 3 đồng hồ và cổng kết nối Bot 3 cấp độ."""

import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from dung_chung.hang_so import (
    KICH_THUOC_BAN_CO,
    SO_QUAN_THANG,
    SV_CAP_NHAT_BAN_CO,
    SV_CAP_NHAT_DONG_HO,
    SV_KET_THUC_TRAN,
    THOI_GIAN_KHOI_PHUC_S,
    THOI_GIAN_NHANH_GIAY,
)
from may_chu.quan_ly_phien import LoiNghiepVu
from may_chu.sanh_va_ghep_tran import TranDau

ThongDiepGui = Tuple[str, str, Dict[str, Any]]


class BoQuanLyDongHo:
    """Quản lý 3 đồng hồ của một trận đấu:
    1. Đồng hồ tổng thời gian trận đấu (`thoi_gian_tran_con_lai`)
    2. Đồng hồ quỹ thời gian phe X (`thoi_gian_x_con_lai`)
    3. Đồng hồ quỹ thời gian phe O (`thoi_gian_o_con_lai`)
    (Kèm theo dõi mốc chờ khôi phục kết nối 60s cho Giai đoạn 4)
    """

    def __init__(self, thoi_luong_giay: Optional[int] = THOI_GIAN_NHANH_GIAY) -> None:
        self.co_gioi_han: bool = thoi_luong_giay is not None and thoi_luong_giay > 0
        gia_tri = int(thoi_luong_giay) if self.co_gioi_han else None

        self.thoi_gian_tran_con_lai: Optional[int] = gia_tri
        self.thoi_gian_x_con_lai: Optional[int] = gia_tri
        self.thoi_gian_o_con_lai: Optional[int] = gia_tri

        self.moc_bat_dau_luot: float = time.monotonic()
        self.gioi_han_khoi_phuc_s: int = THOI_GIAN_KHOI_PHUC_S
        self.moc_rot_mang: Dict[str, Optional[float]] = {"X": None, "O": None}

    def bat_dau_luot(self) -> None:
        self.moc_bat_dau_luot = time.monotonic()

    def danh_dau_rot_mang(self, phe: str) -> None:
        if phe in self.moc_rot_mang and self.moc_rot_mang[phe] is None:
            self.moc_rot_mang[phe] = time.monotonic()

    def xoa_dau_rot_mang(self, phe: str) -> None:
        if phe in self.moc_rot_mang:
            self.moc_rot_mang[phe] = None
            self.moc_bat_dau_luot = time.monotonic()

    def chot_thoi_gian_sau_nuoc_di(self, phe_vua_danh: str) -> None:
        """Trừ thời gian suy nghĩ thực tế vào đồng hồ tổng trận và đồng hồ phe vừa đánh."""
        if not self.co_gioi_han:
            return
        bay_gio = time.monotonic()
        da_troi_qua = int(bay_gio - self.moc_bat_dau_luot)
        if da_troi_qua > 0:
            if self.thoi_gian_tran_con_lai is not None:
                self.thoi_gian_tran_con_lai = max(0, self.thoi_gian_tran_con_lai - da_troi_qua)
            if phe_vua_danh == "X" and self.thoi_gian_x_con_lai is not None:
                self.thoi_gian_x_con_lai = max(0, self.thoi_gian_x_con_lai - da_troi_qua)
            elif phe_vua_danh == "O" and self.thoi_gian_o_con_lai is not None:
                self.thoi_gian_o_con_lai = max(0, self.thoi_gian_o_con_lai - da_troi_qua)
        self.moc_bat_dau_luot = bay_gio

    def tru_mot_giay(self, luot_hien_tai: str) -> Optional[Tuple[str, str, str]]:
        """Giảm 1 giây cho đồng hồ tổng trận và đồng hồ người đang giữ lượt.
        Trả về (ket_qua, ly_do, thong_bao) nếu hết giờ, ngược lại trả về None.
        """
        if not self.co_gioi_han:
            return None

        if self.thoi_gian_tran_con_lai is not None:
            self.thoi_gian_tran_con_lai = max(0, self.thoi_gian_tran_con_lai - 1)

        if luot_hien_tai == "X" and self.thoi_gian_x_con_lai is not None:
            self.thoi_gian_x_con_lai = max(0, self.thoi_gian_x_con_lai - 1)
        elif luot_hien_tai == "O" and self.thoi_gian_o_con_lai is not None:
            self.thoi_gian_o_con_lai = max(0, self.thoi_gian_o_con_lai - 1)

        if self.thoi_gian_x_con_lai == 0:
            return ("O_THANG", "het_gio", "Người chơi X đã hết thời gian!")
        if self.thoi_gian_o_con_lai == 0:
            return ("X_THANG", "het_gio", "Người chơi O đã hết thời gian!")
        if self.thoi_gian_tran_con_lai == 0:
            tg_x = self.thoi_gian_x_con_lai or 0
            tg_o = self.thoi_gian_o_con_lai or 0
            if tg_x > tg_o:
                return ("X_THANG", "het_tong_thoi_gian", "Hết thời gian trận đấu! X thắng do còn nhiều giờ hơn.")
            if tg_o > tg_x:
                return ("O_THANG", "het_tong_thoi_gian", "Hết thời gian trận đấu! O thắng do còn nhiều giờ hơn.")
            return ("HOA", "het_tong_thoi_gian", "Hết thời gian trận đấu! Hai bên hòa nhau.")

        return None

    def xuat_du_lieu(self, ma_tran: str) -> Dict[str, Any]:
        return {
            "ma_tran": ma_tran,
            "thoi_gian_tran_con_lai": self.thoi_gian_tran_con_lai,
            "thoi_gian_x_con_lai": self.thoi_gian_x_con_lai,
            "thoi_gian_o_con_lai": self.thoi_gian_o_con_lai,
        }


class XuLyTranDau:
    """Lõi xử lý bàn cờ 19x19 trên RAM, 3 đồng hồ và điều phối lượt đánh Bot."""

    def __init__(self, bot_engine: Any = None) -> None:
        self.bot_engine = bot_engine
        self._khoa_theo_tran: Dict[str, threading.RLock] = {}
        self._dong_ho_theo_tran: Dict[str, BoQuanLyDongHo] = {}
        self._khoa_quan_ly = threading.Lock()

    def _lay_khoa_tran(self, ma_tran: str) -> threading.RLock:
        with self._khoa_quan_ly:
            if ma_tran not in self._khoa_theo_tran:
                self._khoa_theo_tran[ma_tran] = threading.RLock()
            return self._khoa_theo_tran[ma_tran]

    def lay_hoac_tao_dong_ho(self, tran: TranDau) -> BoQuanLyDongHo:
        with self._khoa_quan_ly:
            if tran.ma_tran not in self._dong_ho_theo_tran:
                dh = BoQuanLyDongHo(tran.thoi_luong_giay)
                if tran.thoi_gian_x_con_lai is not None:
                    dh.thoi_gian_x_con_lai = tran.thoi_gian_x_con_lai
                if tran.thoi_gian_o_con_lai is not None:
                    dh.thoi_gian_o_con_lai = tran.thoi_gian_o_con_lai
                self._dong_ho_theo_tran[tran.ma_tran] = dh
            return self._dong_ho_theo_tran[tran.ma_tran]

    def don_dep_tran(self, ma_tran: str) -> None:
        with self._khoa_quan_ly:
            self._khoa_theo_tran.pop(ma_tran, None)
            self._dong_ho_theo_tran.pop(ma_tran, None)

    def tiep_tuc_sau_khoi_phuc(self, tran: TranDau) -> None:
        """Đặt lại mốc tính lượt khi người chơi khôi phục kết nối để không bị trừ giờ lúc tạm dừng."""
        khoa = self._lay_khoa_tran(tran.ma_tran)
        with khoa:
            dong_ho = self._dong_ho_theo_tran.get(tran.ma_tran)
            if dong_ho is not None:
                dong_ho.bat_dau_luot()

    def danh_co(
        self,
        tran: TranDau,
        ma_nguoi_choi: str,
        hang: Any,
        cot: Any,
        cap_do_bot: str = "trung_binh",
    ) -> List[ThongDiepGui]:
        """Xử lý một nước đi trên đối tượng `TranDau` và trả về danh sách thông điệp cần phát."""
        if type(hang) is not int or type(cot) is not int:
            raise LoiNghiepVu("INVALID_MOVE", "Tọa độ hàng và cột phải là số nguyên.")
        if not (0 <= hang < KICH_THUOC_BAN_CO and 0 <= cot < KICH_THUOC_BAN_CO):
            raise LoiNghiepVu("OUT_OF_BOUNDS", "Nước đi nằm ngoài bàn cờ 19×19.")

        khoa = self._lay_khoa_tran(tran.ma_tran)
        with khoa:
            if tran.trang_thai == "tam_dung":
                raise LoiNghiepVu("MATCH_PAUSED", "Trận đấu đang tạm dừng chờ đối thủ kết nối lại.")
            if tran.trang_thai != "dang_choi":
                raise LoiNghiepVu("MATCH_ENDED", "Trận đấu đã kết thúc.")

            if tran.nguoi_choi_x == ma_nguoi_choi:
                phe = "X"
            elif tran.nguoi_choi_o == ma_nguoi_choi:
                phe = "O"
            else:
                raise LoiNghiepVu("NOT_A_PLAYER", "Bạn không thuộc trận đấu này.")

            if tran.luot_hien_tai != phe:
                raise LoiNghiepVu("NOT_YOUR_TURN", "Chưa tới lượt đánh của bạn.")
            if tran.ban_co[hang][cot] != "":
                raise LoiNghiepVu("CELL_OCCUPIED", "Ô này đã có quân cờ.")

            dong_ho = self.lay_hoac_tao_dong_ho(tran)
            thong_diep = self._thuc_thi_nuoc_di(tran, dong_ho, hang, cot, phe)

            # Nếu đang chơi với máy và ván chưa kết thúc -> gọi Bot phản hồi ngay
            if tran.che_do == "may" and tran.trang_thai == "dang_choi":
                phe_bot = tran.luot_hien_tai
                nuoc_bot = self._lay_nuoc_di_bot(tran.ban_co, phe_bot, cap_do_bot)
                if nuoc_bot is not None:
                    thong_diep.extend(
                        self._thuc_thi_nuoc_di(tran, dong_ho, nuoc_bot[0], nuoc_bot[1], phe_bot)
                    )

            return thong_diep

    def cap_nhat_dong_ho_1_giay(self, tran: TranDau) -> List[ThongDiepGui]:
        """Gọi mỗi 1 giây cho từng trận đang diễn ra để đồng bộ 3 đồng hồ & xét hết giờ."""
        khoa = self._lay_khoa_tran(tran.ma_tran)
        with khoa:
            if tran.trang_thai != "dang_choi" or tran.thoi_luong_giay is None:
                return []

            dong_ho = self.lay_hoac_tao_dong_ho(tran)
            ket_qua_het_gio = dong_ho.tru_mot_giay(tran.luot_hien_tai)

            # Đồng bộ ngược lại về thuộc tính trên TranDau
            tran.thoi_gian_x_con_lai = dong_ho.thoi_gian_x_con_lai
            tran.thoi_gian_o_con_lai = dong_ho.thoi_gian_o_con_lai

            goi_dh = dong_ho.xuat_du_lieu(tran.ma_tran)
            thong_diep: List[ThongDiepGui] = [
                (ma, SV_CAP_NHAT_DONG_HO, goi_dh) for ma in self._danh_sach_nguoi_nhan(tran)
            ]

            if ket_qua_het_gio is not None:
                ket_qua, ly_do, thong_bao = ket_qua_het_gio
                thong_diep.extend(self._ket_thuc_tran(tran, ket_qua, ly_do, thong_bao))

            return thong_diep

    def kiem_tra_thang_5_quan(self, ban_co: List[List[str]], hang: int, cot: int, phe: str) -> bool:
        """Quét 4 trục quanh ô (hang, cot) vừa đánh. Độ phức tạp O(1)."""
        cac_huong = ((0, 1), (1, 0), (1, 1), (1, -1))
        for dh, dc in cac_huong:
            dem = 1
            h, c = hang + dh, cot + dc
            while 0 <= h < KICH_THUOC_BAN_CO and 0 <= c < KICH_THUOC_BAN_CO and ban_co[h][c] == phe:
                dem += 1
                h += dh
                c += dc

            h, c = hang - dh, cot - dc
            while 0 <= h < KICH_THUOC_BAN_CO and 0 <= c < KICH_THUOC_BAN_CO and ban_co[h][c] == phe:
                dem += 1
                h -= dh
                c -= dc

            if dem >= SO_QUAN_THANG:
                return True
        return False

    # --- Nội bộ ---
    def _thuc_thi_nuoc_di(
        self,
        tran: TranDau,
        dong_ho: BoQuanLyDongHo,
        hang: int,
        cot: int,
        phe: str,
    ) -> List[ThongDiepGui]:
        tran.ban_co[hang][cot] = phe
        tran.phien_ban += 1
        tran.nuoc_vua_di = (hang, cot)
        dong_ho.chot_thoi_gian_sau_nuoc_di(phe)
        tran.thoi_gian_x_con_lai = dong_ho.thoi_gian_x_con_lai
        tran.thoi_gian_o_con_lai = dong_ho.thoi_gian_o_con_lai

        da_thang = self.kiem_tra_thang_5_quan(tran.ban_co, hang, cot, phe)
        da_day_ban = all(o != "" for r in tran.ban_co for o in r)

        if not da_thang and not da_day_ban:
            tran.luot_hien_tai = "O" if phe == "X" else "X"

        du_lieu_ban_co = {
            "ma_tran": tran.ma_tran,
            "dong": hang,
            "cot": cot,
            "phe_quan": phe,
            "nuoc_vua_di": [hang, cot],
            "luot_hien_tai": tran.luot_hien_tai,
            "phien_ban": tran.phien_ban,
            "ban_co": [r[:] for r in tran.ban_co],
            "thoi_gian_tran_con_lai": dong_ho.thoi_gian_tran_con_lai,
            "thoi_gian_x_con_lai": dong_ho.thoi_gian_x_con_lai,
            "thoi_gian_o_con_lai": dong_ho.thoi_gian_o_con_lai,
        }

        nguoi_nhan = self._danh_sach_nguoi_nhan(tran)
        thong_diep: List[ThongDiepGui] = [
            (ma, SV_CAP_NHAT_BAN_CO, du_lieu_ban_co) for ma in nguoi_nhan
        ]

        if da_thang:
            ket_qua = "X_THANG" if phe == "X" else "O_THANG"
            thong_diep.extend(
                self._ket_thuc_tran(tran, ket_qua, "du_5_quan", f"Người chơi {phe} giành chiến thắng!")
            )
        elif da_day_ban:
            if tran.che_do in ("xep_hang", "giai"):
                tg_x = dong_ho.thoi_gian_x_con_lai or 0
                tg_o = dong_ho.thoi_gian_o_con_lai or 0
                if tg_x >= tg_o:
                    thong_diep.extend(
                        self._ket_thuc_tran(tran, "X_THANG", "day_ban_co", "Bàn cờ đã đầy! X thắng do dùng ít thời gian hơn.")
                    )
                else:
                    thong_diep.extend(
                        self._ket_thuc_tran(tran, "O_THANG", "day_ban_co", "Bàn cờ đã đầy! O thắng do dùng ít thời gian hơn.")
                    )
            else:
                thong_diep.extend(
                    self._ket_thuc_tran(tran, "HOA", "day_ban_co", "Bàn cờ đã đầy, trận đấu hòa!")
                )

        return thong_diep

    def _ket_thuc_tran(
        self, tran: TranDau, ket_qua: str, ly_do: str, thong_bao: str
    ) -> List[ThongDiepGui]:
        tran.trang_thai = "ket_thuc"
        nguoi_thang = None
        if ket_qua == "X_THANG":
            nguoi_thang = tran.nguoi_choi_x
        elif ket_qua == "O_THANG":
            nguoi_thang = tran.nguoi_choi_o

        goi_ket_thuc = {
            "ma_tran": tran.ma_tran,
            "ket_qua": ket_qua,
            "ly_do_ket_thuc": ly_do,
            "ma_nguoi_thang": nguoi_thang,
            "thong_bao": thong_bao,
        }
        ds = [(ma, SV_KET_THUC_TRAN, goi_ket_thuc) for ma in self._danh_sach_nguoi_nhan(tran)]
        self.don_dep_tran(tran.ma_tran)
        return ds

    def _lay_nuoc_di_bot(
        self, ban_co: List[List[str]], phe_bot: str, cap_do: str
    ) -> Optional[Tuple[int, int]]:
        """Gọi `bot_engine.chon_nuoc_di(...)` trên bản sao bàn cờ, có ô trống dự phòng."""
        ban_co_sao = [r[:] for r in ban_co]
        if self.bot_engine is not None:
            try:
                h, c = self.bot_engine.chon_nuoc_di(ban_co_sao, phe_bot, cap_do)
                if (
                    type(h) is int
                    and type(c) is int
                    and 0 <= h < KICH_THUOC_BAN_CO
                    and 0 <= c < KICH_THUOC_BAN_CO
                    and ban_co[h][c] == ""
                ):
                    return (h, c)
            except Exception:
                pass

        # Dự phòng: chọn ô trống gần tâm bàn cờ nhất
        tam = KICH_THUOC_BAN_CO // 2
        if ban_co[tam][tam] == "":
            return (tam, tam)
        for h in range(KICH_THUOC_BAN_CO):
            for c in range(KICH_THUOC_BAN_CO):
                if ban_co[h][c] == "":
                    return (h, c)
        return None

    def _danh_sach_nguoi_nhan(self, tran: TranDau) -> List[str]:
        ds = [tran.nguoi_choi_x]
        if tran.nguoi_choi_o:
            ds.append(tran.nguoi_choi_o)
        ds.extend(tran.khan_gia)
        return ds