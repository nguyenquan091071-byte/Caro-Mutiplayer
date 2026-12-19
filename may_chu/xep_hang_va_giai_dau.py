"""MOD-05 & MOD-06: Điều phối Bảng xếp hạng, Rank/XP, Giải đấu 8 người và Chơi lại.

GiaiDoan4 là tầng nghiệp vụ Giai đoạn 4, được khoi_chay_may_chu.py gọi khi nhận
các sự kiện LOAI_LAY_BXH, LOAI_LAY_GIAI_DAU, LOAI_DANG_KY_GIAI, LOAI_HUY_DANG_KY_GIAI,
LOAI_VAO_TRAN_GIAI, LOAI_CHOI_LAI và khi phát SV_KET_THUC_TRAN.
"""

import threading
from typing import Any, Dict, List, Optional, Tuple

from dung_chung.hang_so import SV_DE_NGHI_CHOI_LAI, SV_THONG_BAO
from may_chu.ket_noi_csdl import KhoDuLieu
from may_chu.quan_ly_phien import LoiNghiepVu
from may_chu.sanh_va_ghep_tran import QuanLySanhVaGhepTran, TranDau

ThongDiepGui = Tuple[str, str, Dict[str, Any]]

# Thứ tự ưu tiên vòng đấu khi chọn trận giải tiếp theo cho người chơi
_THU_TU_VONG = {"vong_bang": 0, "ban_ket": 1, "chung_ket": 2}


class GiaiDoan4:
    """Điều phối BXH, Rank/XP, giải đấu và chơi lại."""

    def __init__(self, csdl: KhoDuLieu, sanh: QuanLySanhVaGhepTran, phien: Any = None) -> None:
        self.csdl = csdl
        self.sanh = sanh
        self.phien = phien
        self._khoa = threading.Lock()
        # ma_nguoi_choi -> ma_tran vừa kết thúc (phục vụ CHOI_LAI)
        self._tran_gan_nhat: Dict[str, str] = {}
        # ma_tran_cu -> (nguoi_gui, nguoi_nhan, ma_phong)
        self._yeu_cau_choi_lai: Dict[str, Tuple[str, str, Optional[str]]] = {}

    # --- Bảng xếp hạng (N04.3) ---
    def lay_bang_xep_hang(self, ma_nguoi_choi: str) -> Dict[str, Any]:
        ds = self.csdl.lay_bang_xep_hang(50)
        ban_than: Dict[str, Any] = {}
        hs = self.csdl.lay_nguoi_choi(ma_nguoi_choi)
        if hs:
            ban_than = {
                "thu_hang": self.csdl.lay_hang_xep_hang(ma_nguoi_choi),
                "bac_xep_hang": hs.get("bac_xep_hang", "E"),
                "diem_xep_hang": hs.get("diem_xep_hang", 0),
            }
        return {"danh_sach": ds, "ban_than": ban_than}

    # --- Giải đấu (N06) ---
    def lay_giai_dau(self, ma_nguoi_choi: str) -> Dict[str, Any]:
        hs = self.csdl.lay_nguoi_choi(ma_nguoi_choi)
        bac = hs.get("bac_xep_hang", "E") if hs else "E"
        giai = self.csdl.lay_giai_dau_hien_tai(bac)
        if not giai:
            return {
                "ma_giai_dau": None,
                "ten_giai": f"Giải Caro Hạng {bac}",
                "bac_xep_hang": bac,
                "trang_thai": "chua_mo_giai",
                "so_nguoi_dang_ky": 0,
                "bang_a": [],
                "bang_b": [],
                "nhanh_loai_truc_tiep": "",
                "ma_tran_giai_cho": None,
                "da_dang_ky": False,
            }
        return self._dong_goi_giai_dau(giai["ma_giai_dau"], ma_nguoi_choi)

    def _dong_goi_giai_dau(self, ma_giai_dau: str, ma_nguoi_choi: str) -> Dict[str, Any]:
        giai = self.csdl.lay_giai_dau(ma_giai_dau) or {}
        ds_nguoi = self.csdl.lay_danh_sach_nguoi_giai(ma_giai_dau)
        fixtures = self.csdl.lay_danh_sach_fixture(ma_giai_dau)

        def ten_cua(ma: str) -> str:
            hs = self.csdl.lay_nguoi_choi(ma)
            return hs.get("ten_hien_thi", "?") if hs else "?"

        # Phân bảng A/B theo ma_bang
        bang_a: List[Dict[str, Any]] = []
        bang_b: List[Dict[str, Any]] = []
        da_dang_ky = False
        for p in ds_nguoi:
            if p["ma_nguoi_choi"] == ma_nguoi_choi:
                da_dang_ky = True
            muc = {
                "ma_nguoi_choi": p["ma_nguoi_choi"],
                "ten_hien_thi": ten_cua(p["ma_nguoi_choi"]),
                "hang_trong_bang": p.get("hang_trong_bang"),
                "diem_bang": p.get("diem_bang", 0),
                "so_tran_thang": p.get("so_tran_thang", 0),
                "so_tran_thua": p.get("so_tran_thua", 0),
                "thoi_gian_da_dung_ms": p.get("thoi_gian_da_dung_ms", 0),
                "thu_hang_cuoi": p.get("thu_hang_cuoi"),
            }
            ten_bang = self.csdl._ten_bang(p["ma_bang"]) if p.get("ma_bang") else ""
            if ten_bang == "A":
                bang_a.append(muc)
            elif ten_bang == "B":
                bang_b.append(muc)
            elif not ten_bang:
                # Chưa phân bảng (đang đăng ký): xếp theo thứ tự đăng ký
                if len(bang_a) + len(bang_b) < 8:
                    (bang_a if len(bang_a) <= len(bang_b) else bang_b).append(muc)

        def khoa_sap(p: Dict[str, Any]):
            return (p.get("hang_trong_bang") or 99, -p.get("diem_bang", 0))

        bang_a.sort(key=khoa_sap)
        bang_b.sort(key=khoa_sap)

        # Nhánh loại trực tiếp: mô tả các trận ban_ket/chung_ket
        nhanh = self._mo_ta_nhanh_loai_truc_tiep(fixtures, ten_cua, giai.get("ma_nguoi_vo_dich"))

        # Trận giải người chơi có thể vào ngay
        ma_tran_giai_cho = self._lay_tran_giai_cho(ma_giai_dau, ma_nguoi_choi)
        ten_vo_dich = ten_cua(giai["ma_nguoi_vo_dich"]) if giai.get("ma_nguoi_vo_dich") else None

        return {
            "ma_giai_dau": ma_giai_dau,
            "ten_giai": giai.get("ten_giai", ""),
            "bac_xep_hang": giai.get("bac_xep_hang", "E"),
            "trang_thai": giai.get("trang_thai", "dang_ky"),
            "so_nguoi_dang_ky": len(ds_nguoi),
            "bang_a": bang_a,
            "bang_b": bang_b,
            "nhanh_loai_truc_tiep": nhanh,
            "ma_tran_giai_cho": ma_tran_giai_cho,
            "da_dang_ky": da_dang_ky,
            "ten_vo_dich": ten_vo_dich,
        }

    def _mo_ta_nhanh_loai_truc_tiep(
        self, fixtures: List[Dict[str, Any]], ten_cua, ma_vo_dich: Optional[str] = None
    ) -> str:
        dong: List[str] = []
        bk = [f for f in fixtures if f.get("vong") == "ban_ket"]
        ck = [f for f in fixtures if f.get("vong") == "chung_ket"]
        for i, f in enumerate(bk, start=1):
            thang = f" -> Thắng: {ten_cua(f['ma_nguoi_thang'])} ✅" if f.get("ma_nguoi_thang") else ""
            dong.append(
                f"Bán kết {i}: {ten_cua(f['ma_nguoi_choi_1'])} vs {ten_cua(f['ma_nguoi_choi_2'])}{thang}"
            )
        for f in ck:
            thang = f" -> Thắng: {ten_cua(f['ma_nguoi_thang'])} ✅" if f.get("ma_nguoi_thang") else ""
            dong.append(
                f"Chung kết: {ten_cua(f['ma_nguoi_choi_1'])} vs {ten_cua(f['ma_nguoi_choi_2'])}{thang}"
            )
        if ma_vo_dich:
            dong.append(f"\n🏆 NHÀ VÔ ĐỊCH: {ten_cua(ma_vo_dich)}")
        return "\n".join(dong)

    def _lay_tran_giai_cho(self, ma_giai_dau: str, ma_nguoi_choi: str) -> Optional[str]:
        """Fixture 'cho' sớm nhất mà người chơi là một trong hai bên."""
        fixtures = self.csdl.lay_danh_sach_fixture(ma_giai_dau)
        ung_vien = [
            f
            for f in fixtures
            if f.get("trang_thai") == "cho"
            and ma_nguoi_choi in (f.get("ma_nguoi_choi_1"), f.get("ma_nguoi_choi_2"))
        ]
        if not ung_vien:
            return None
        ung_vien.sort(key=lambda f: (_THU_TU_VONG.get(f.get("vong"), 9), f.get("so_luot", 1)))
        return ung_vien[0]["ma_tran_giai"]

    def dang_ky_giai(self, ma_nguoi_choi: str, bac_xep_hang: Optional[str] = None) -> Dict[str, Any]:
        hs = self.csdl.lay_nguoi_choi(ma_nguoi_choi)
        if not hs:
            raise LoiNghiepVu("PLAYER_NOT_FOUND", "Không tìm thấy người chơi.")
        if hs.get("cap_do", 1) < 5:
            raise LoiNghiepVu("LEVEL_TOO_LOW", "Bạn cần đạt Cấp độ 5 trở lên mới được đăng ký giải (N06.1).")
        bac = bac_xep_hang or hs.get("bac_xep_hang", "E")
        if bac != hs.get("bac_xep_hang", "E"):
            raise LoiNghiepVu("RANK_MISMATCH", "Bạn chỉ được đăng ký giải cùng hạng với mình.")

        giai = self.csdl.lay_giai_dau_hien_tai(bac)
        if not giai:
            giai = self.csdl.tao_giai_dau(f"Giải Caro Hạng {bac}", bac)
        try:
            kq = self.csdl.dang_ky_giai(giai["ma_giai_dau"], ma_nguoi_choi)
        except ValueError as loi:
            raise LoiNghiepVu("REGISTER_FAILED", str(loi)) from loi
        return {
            "ma_giai_dau": kq["ma_giai_dau"],
            "so_nguoi_dang_ky": kq["so_nguoi_dang_ky"],
            "noi_dung": f"Đăng ký giải thành công! ({kq['so_nguoi_dang_ky']}/8)",
        }

    def huy_dang_ky_giai(self, ma_nguoi_choi: str, ma_giai_dau: Optional[str]) -> Dict[str, Any]:
        if not ma_giai_dau:
            giai = self.csdl.lay_giai_dau_hien_tai(
                (self.csdl.lay_nguoi_choi(ma_nguoi_choi) or {}).get("bac_xep_hang", "E")
            )
            ma_giai_dau = giai["ma_giai_dau"] if giai else None
        if not ma_giai_dau or not self.csdl.huy_dang_ky_giai(ma_giai_dau, ma_nguoi_choi):
            raise LoiNghiepVu("NOT_REGISTERED", "Bạn không có đăng ký nào để hủy.")
        return {"noi_dung": "Đã hủy đăng ký giải đấu."}

    def vao_tran_giai(self, ma_nguoi_choi: str, ma_tran_giai: str) -> List[ThongDiepGui]:
        fixture = self.csdl.lay_fixture_giai(ma_tran_giai)
        if not fixture:
            raise LoiNghiepVu("FIXTURE_NOT_FOUND", "Không tìm thấy trận giải này.")
        if fixture.get("trang_thai") != "cho":
            raise LoiNghiepVu("FIXTURE_UNAVAILABLE", "Trận giải này không còn ở trạng thái chờ.")
        if ma_nguoi_choi not in (fixture.get("ma_nguoi_choi_1"), fixture.get("ma_nguoi_choi_2")):
            raise LoiNghiepVu("NOT_IN_MATCH", "Bạn không thuộc trận giải này.")

        doi_thu = (
            fixture["ma_nguoi_choi_2"]
            if fixture["ma_nguoi_choi_1"] == ma_nguoi_choi
            else fixture["ma_nguoi_choi_1"]
        )
        # Đối thủ phải đang online và rảnh
        if self.phien is not None and self.phien.lay_ket_noi(doi_thu) is None:
            raise LoiNghiepVu("OPPONENT_OFFLINE", "Đối thủ chưa online, chưa thể vào trận.")
        if self.sanh.lay_tran_cua_nguoi(doi_thu) is not None:
            raise LoiNghiepVu("OPPONENT_BUSY", "Đối thủ đang ở trong một trận khác.")

        tran, thong_diep = self.sanh.dung_tran_giai(fixture)
        # Đánh dấu fixture đã vào trận (best-effort, không chặn luồng chính)
        self._danh_dau_fixture_dang_choi(ma_tran_giai, tran.ma_tran)
        return thong_diep

    def _danh_dau_fixture_dang_choi(self, ma_tran_giai: str, ma_tran: str) -> None:
        if self.csdl.dung_mysql:
            with self.csdl.ket_noi() as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE giai_dau_tran SET trang_thai='dang_choi', ma_tran=%s WHERE ma_tran_giai=%s",
                    (ma_tran, ma_tran_giai),
                )
                cur.close()
        else:
            with self.csdl.khoa:
                f = self.csdl._giai_dau_tran.get(ma_tran_giai)
                if f:
                    f["trang_thai"] = "dang_choi"
                    f["ma_tran"] = ma_tran

    # --- Chơi lại (N09.3) ---
    def choi_lai(
        self, ma_nguoi_choi: str, ma_phong: Optional[str] = None, ma_tran: Optional[str] = None
    ) -> List[ThongDiepGui]:
        """Gửi lời mời chơi lại tới đối thủ (hỏi ý kiến trước khi bắt đầu ván mới)."""
        with self._khoa:
            ma_tran_cu = ma_tran or self._tran_gan_nhat.get(ma_nguoi_choi)
            tran_cu = self.sanh.lay_tran_theo_ma(ma_tran_cu) if ma_tran_cu else None
            if not tran_cu or tran_cu.che_do != "thuong" or not tran_cu.nguoi_choi_o:
                raise LoiNghiepVu("REMATCH_UNAVAILABLE", "Chế độ này không hỗ trợ chơi lại.")

            doi_thu = (
                tran_cu.nguoi_choi_o
                if tran_cu.nguoi_choi_x == ma_nguoi_choi
                else tran_cu.nguoi_choi_x
            )
            if not doi_thu or doi_thu == ma_nguoi_choi:
                raise LoiNghiepVu("REMATCH_UNAVAILABLE", "Không tìm thấy đối thủ để chơi lại.")

            if self.phien is not None and self.phien.lay_ket_noi(doi_thu) is None:
                return [
                    (ma_nguoi_choi, SV_THONG_BAO, {"noi_dung": "Đối thủ đã thoát hoặc mất kết nối."})
                ]

            ma_phong_thuc = tran_cu.ma_phong or (ma_phong.strip().upper() if ma_phong else None)
            if ma_phong_thuc:
                phong = self.sanh._phong.get(ma_phong_thuc)
                if not phong or doi_thu not in phong.thanh_vien or ma_nguoi_choi not in phong.thanh_vien:
                    return [
                        (ma_nguoi_choi, SV_THONG_BAO, {"noi_dung": "Đối thủ đã rời phòng chơi."})
                    ]

            # Nếu đối thủ cũng đã bấm Chơi lại trước đó -> đồng ý luôn
            yc_cu = self._yeu_cau_choi_lai.get(tran_cu.ma_tran)
            if yc_cu and yc_cu[0] == doi_thu and yc_cu[1] == ma_nguoi_choi:
                self._yeu_cau_choi_lai.pop(tran_cu.ma_tran, None)
                return self._bat_dau_choi_lai(tran_cu, ma_phong_thuc, doi_thu, ma_nguoi_choi)

            self._yeu_cau_choi_lai[tran_cu.ma_tran] = (ma_nguoi_choi, doi_thu, ma_phong_thuc)
            hs_gui = self.csdl.lay_nguoi_choi(ma_nguoi_choi) or {}
            ten_gui = hs_gui.get("ten_hien_thi", "Đối thủ")
            return [
                (
                    doi_thu,
                    SV_DE_NGHI_CHOI_LAI,
                    {
                        "ma_tran": tran_cu.ma_tran,
                        "ma_phong": ma_phong_thuc,
                        "ten_nguoi_gui": ten_gui,
                    },
                ),
                (
                    ma_nguoi_choi,
                    SV_THONG_BAO,
                    {"noi_dung": "Đã gửi lời mời chơi lại. Đang chờ đối thủ đồng ý..."},
                ),
            ]

    def phan_hoi_choi_lai(
        self,
        ma_nguoi_choi: str,
        ma_tran: Optional[str],
        ma_phong: Optional[str],
        dong_y: bool,
    ) -> List[ThongDiepGui]:
        """Xử lý đồng ý / từ chối lời mời chơi lại từ đối thủ."""
        with self._khoa:
            key = ma_tran
            if not key or key not in self._yeu_cau_choi_lai:
                key = next(
                    (k for k, v in self._yeu_cau_choi_lai.items() if v[1] == ma_nguoi_choi),
                    None,
                )
            if not key or key not in self._yeu_cau_choi_lai:
                return [
                    (ma_nguoi_choi, SV_THONG_BAO, {"noi_dung": "Lời mời chơi lại không còn hiệu lực."})
                ]

            nguoi_gui, nguoi_nhan, ma_phong_yc = self._yeu_cau_choi_lai.pop(key)
            if nguoi_nhan != ma_nguoi_choi:
                raise LoiNghiepVu("NOT_ALLOWED", "Bạn không phải người nhận lời mời này.")

            if not dong_y:
                hs_nhan = self.csdl.lay_nguoi_choi(ma_nguoi_choi) or {}
                ten_nhan = hs_nhan.get("ten_hien_thi", "Đối thủ")
                return [
                    (
                        nguoi_gui,
                        SV_THONG_BAO,
                        {"noi_dung": f"{ten_nhan} đã từ chối lời mời chơi lại."},
                    )
                ]

            tran_cu = self.sanh.lay_tran_theo_ma(key)
            ma_phong_thuc = ma_phong_yc or (ma_phong.strip().upper() if ma_phong else None)
            return self._bat_dau_choi_lai(tran_cu, ma_phong_thuc, nguoi_gui, nguoi_nhan)

    def _bat_dau_choi_lai(
        self,
        tran_cu: Optional[TranDau],
        ma_phong: Optional[str],
        nguoi_1: str,
        nguoi_2: str,
    ) -> List[ThongDiepGui]:
        if self.phien is not None and (
            self.phien.lay_ket_noi(nguoi_1) is None or self.phien.lay_ket_noi(nguoi_2) is None
        ):
            raise LoiNghiepVu("OPPONENT_OFFLINE", "Một trong hai người chơi đã mất kết nối.")

        if ma_phong:
            _tran_moi, thong_diep = self.sanh.choi_lai_trong_phong(ma_phong)
            return thong_diep

        nguoi_x = tran_cu.nguoi_choi_x if tran_cu else nguoi_1
        nguoi_o = tran_cu.nguoi_choi_o if tran_cu and tran_cu.nguoi_choi_o else nguoi_2
        _tran_moi, thong_diep = self.sanh.tao_tran_truc_tiep(nguoi_x, nguoi_o, che_do="thuong")
        return thong_diep

    # --- Rank/XP khi kết thúc trận ---
    def xu_ly_ket_thuc_tran(self, goi_ket_thuc: Dict[str, Any]) -> None:
        """Gọi khi phát SV_KET_THUC_TRAN: cộng/trừ Rank/XP + tiến triển giải đấu."""
        ma_tran = goi_ket_thuc.get("ma_tran")
        tran = self.sanh.lay_tran_theo_ma(ma_tran) if ma_tran else None
        if not tran:
            return

        with self._khoa:
            for ma in (tran.nguoi_choi_x, tran.nguoi_choi_o):
                if ma:
                    self._tran_gan_nhat[ma] = tran.ma_tran

        ket_qua = goi_ket_thuc.get("ket_qua")
        ly_do = goi_ket_thuc.get("ly_do_ket_thuc")
        if ket_qua == "X_THANG":
            thang_phe, hoa = "X", False
        elif ket_qua == "O_THANG":
            thang_phe, hoa = "O", False
        else:
            thang_phe, hoa = None, True

        if tran.che_do != "may":
            for ma, phe, doi_thu in (
                (tran.nguoi_choi_x, "X", tran.nguoi_choi_o),
                (tran.nguoi_choi_o, "O", tran.nguoi_choi_x),
            ):
                if not ma:
                    continue
                if hoa:
                    kq_rieng = "hoa"
                else:
                    kq_rieng = "thang" if phe == thang_phe else "thua"
                try:
                    self.csdl.cap_nhat_diem_sau_tran(
                        ma,
                        tran.che_do,
                        kq_rieng,
                        tran.ma_tran,
                        ly_do_ket_thuc=ly_do,
                        doi_thu=doi_thu,
                    )
                except Exception:
                    pass

        if tran.che_do == "thuong" and ly_do not in ("roi_tran", "mat_ket_noi"):
            for ma in (tran.nguoi_choi_x, tran.nguoi_choi_o):
                if ma:
                    try:
                        self.csdl.go_hinh_phat_dau_thuong(ma)
                    except Exception:
                        pass

        if tran.ma_tran_giai:
            try:
                self.csdl.cap_nhat_ket_qua_giai_dau(tran.ma_tran_giai, tran, ket_qua or "HOA")
            except Exception:
                pass
