# may_khach/khoi_chay_may_khach.py
# Điểm khởi chạy ứng dụng Desktop Tkinter, vòng lặp đọc Queue an toàn luồng
# và xử lý chuẩn Response {request_id, type, status, data, error} từ dung_chung/dinh_dang_goi_tin.md.

import queue
import tkinter as tk
from tkinter import messagebox
from typing import Dict, Optional

from may_khach.giao_dien.bang_ban_co_19x19 import BangBanCo19x19
from may_khach.giao_dien.bang_dang_nhap import BangDangNhap
from may_khach.giao_dien.bang_giai_dau import BangGiaiDau
from may_khach.giao_dien.bang_sanh_cho import BangSanhCho
from may_khach.giao_dien.bang_xep_hang import BangXepHang
from may_khach.giao_dien.giao_dien_chung import cau_hinh_theme
from may_khach.ket_noi_mang import (
    KetNoiMangClient,
    LOAI_DANG_KY,
    LOAI_DANG_NHAP,
    LOAI_KHOI_PHUC_PHIEN,
    LOAI_LAY_PHONG_DANG_DAU,
    LOAI_PHAN_HOI_CHOI_LAI,
    SV_BAT_DAU_TRAN,
    SV_CAP_NHAT_BAN_CO,
    SV_CAP_NHAT_DONG_HO,
    SV_CAP_NHAT_HO_SO,
    SV_DANG_KY_OK,
    SV_DANG_NHAP_OK,
    SV_DE_NGHI_CHOI_LAI,
    SV_DOI_TEN_OK,
    SV_DOI_THU_KET_NOI_LAI,
    SV_DOI_THU_ROT_MANG,
    SV_DS_KHAN_GIA,
    SV_DS_PHONG_DANG_DAU,
    SV_DU_LIEU_BXH,
    SV_DU_LIEU_GIAI,
    SV_ECHO_RESULT,
    SV_KET_THUC_TRAN,
    SV_KHOI_PHUC_OK,
    SV_LOI,
    SV_THONG_BAO,
    SV_TIN_NHAN_MOI,
    SV_TRANG_THAI_PHONG,
)


class UngDungCaroClient:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Caro Multiplayer 19×19 - Nhóm Tứ Quý")
        self.root.geometry("1020x720")
        self.root.minsize(960, 680)
        cau_hinh_theme(self.root)

        self.hang_doi: queue.Queue = queue.Queue()
        self.mang = KetNoiMangClient(self.hang_doi)
        self.che_do_demo: bool = False
        self.ho_so: Dict = {
            "ten_hien_thi": "",
            "cap_do": 1,
            "diem_kinh_nghiem": 0,
            "bac_xep_hang": "E",
            "diem_xep_hang": 0,
        }

        self.cua_so_bxh: Optional[BangXepHang] = None
        self.cua_so_giai: Optional[BangGiaiDau] = None

        self.man_hinh = {
            "dang_nhap": BangDangNhap(self.root, self),
            "sanh": BangSanhCho(self.root, self),
            "ban_co": BangBanCo19x19(self.root, self),
        }
        self.hien_man_hinh("dang_nhap")

        self.root.protocol("WM_DELETE_WINDOW", self._khi_dong_ung_dung)
        self.root.after(50, self._xu_ly_hang_doi_mang)

    def hien_man_hinh(self, ten: str) -> None:
        for mh in self.man_hinh.values():
            mh.pack_forget()
        self.man_hinh[ten].pack(fill="both", expand=True)
        if ten == "sanh" and not self.che_do_demo and self.mang.dang_ket_noi:
            self.mang.gui_goi_tin(LOAI_LAY_PHONG_DANG_DAU)

    def gui_dang_nhap(self, ten: str) -> None:
        self.mang.gui_goi_tin(LOAI_DANG_NHAP, {"ten_hien_thi": ten})

    def gui_dang_nhap_tai_khoan(self, ten_dang_nhap: str, mat_khau: str) -> None:
        self.mang.gui_goi_tin(LOAI_DANG_NHAP, {"ten_dang_nhap": ten_dang_nhap, "mat_khau": mat_khau})

    def gui_dang_ky(self, ten_dang_nhap: str, mat_khau: str, ten_hien_thi: str) -> None:
        self.mang.gui_goi_tin(
            LOAI_DANG_KY,
            {"ten_dang_nhap": ten_dang_nhap, "mat_khau": mat_khau, "ten_hien_thi": ten_hien_thi},
        )

    def gui_khoi_phuc_phien(self) -> None:
        self.mang.gui_goi_tin(LOAI_KHOI_PHUC_PHIEN, {"khoa_phien": self.mang.session_token})

    def mo_bang_xep_hang(self) -> None:
        if self.cua_so_bxh and self.cua_so_bxh.winfo_exists():
            self.cua_so_bxh.lift()
            return
        self.cua_so_bxh = BangXepHang(self.root)
        if self.che_do_demo:
            self.cua_so_bxh.nap_du_lieu(
                [
                    {"thu_hang": 1, "ten_hien_thi": "Nam Anh", "cap_do": 8, "bac_xep_hang": "A", "diem_xep_hang": 1120, "so_tran_thang": 45, "so_tran_thua": 10},
                    {"thu_hang": 2, "ten_hien_thi": self.ho_so["ten_hien_thi"], "cap_do": 5, "bac_xep_hang": "C", "diem_xep_hang": 540, "so_tran_thang": 22, "so_tran_thua": 11},
                ],
                {"thu_hang": 2, "bac_xep_hang": "C", "diem_xep_hang": 540},
            )

    def mo_bang_giai_dau(self) -> None:
        if self.cua_so_giai and self.cua_so_giai.winfo_exists():
            self.cua_so_giai.lift()
            return
        self.cua_so_giai = BangGiaiDau(self.root, self)
        if self.che_do_demo:
            self.cua_so_giai.nap_du_lieu({
                "ma_giai_dau": "GIAI-DEMO-01",
                "ten_giai": "Giải Caro Hạng C",
                "bac_xep_hang": "C",
                "trang_thai": "vong_bang",
                "so_nguoi_dang_ky": 8,
                "bang_a": [
                    {"hang_trong_bang": 1, "ten_hien_thi": self.ho_so["ten_hien_thi"], "diem_bang": 6, "so_tran_thang": 2, "so_tran_thua": 0, "thoi_gian_da_dung_ms": 95000},
                    {"hang_trong_bang": 2, "ten_hien_thi": "Nhật Tân", "diem_bang": 3, "so_tran_thang": 1, "so_tran_thua": 1, "thoi_gian_da_dung_ms": 120000},
                ],
                "bang_b": [
                    {"hang_trong_bang": 1, "ten_hien_thi": "Đức Anh", "diem_bang": 6, "so_tran_thang": 2, "so_tran_thua": 0, "thoi_gian_da_dung_ms": 88000},
                    {"hang_trong_bang": 2, "ten_hien_thi": "Văn Sang", "diem_bang": 3, "so_tran_thang": 1, "so_tran_thua": 1, "thoi_gian_da_dung_ms": 130000},
                ],
            })

    def bat_che_do_demo(self, ten: str) -> None:
        self.che_do_demo = True
        self.ho_so = {"ten_hien_thi": ten, "cap_do": 5, "diem_kinh_nghiem": 420, "bac_xep_hang": "C", "diem_xep_hang": 540}
        self.man_hinh["sanh"].cap_nhat_ho_so(self.ho_so)
        self.man_hinh["sanh"].cap_nhat_ket_noi(False)
        self.man_hinh["sanh"].cap_nhat_danh_sach_xem_dau([
            {"ma_xem": "XEM-1024", "che_do": "xep_hang", "ten_x": "Nam Anh", "bac_x": "A", "ten_o": "Đức Anh", "bac_o": "A", "so_khan_gia": 3},
            {"ma_xem": "XEM-2048", "che_do": "giai", "ten_x": "Nhật Tân", "bac_x": "C", "ten_o": "Văn Sang", "bac_o": "C", "so_khan_gia": 5},
        ])
        self.hien_man_hinh("sanh")

    def mo_ban_co_demo(
        self, che_do: str = "thuong", la_chu_phong: bool = False, la_khan_gia: bool = False,
        ma_phong: str = "PHONG-88", ten_bot: str = "",
    ) -> None:
        self.man_hinh["ban_co"].nap_trang_thai_phong({
            "ma_phong": ma_phong if che_do == "thuong" else None,
            "ma_tran": "TRAN-DEMO-01",
            "che_do": che_do,
            "la_chu_phong": la_chu_phong,
            "la_khan_gia": la_khan_gia,
            "phe_quan": "X",
            "luot_hien_tai": "X",
            "trang_thai": "cho" if (che_do == "thuong" and not la_khan_gia) else "dang_choi",
            "ten_x": self.ho_so["ten_hien_thi"],
            "ten_o": f"Máy ({ten_bot})" if che_do == "may" else "Đối thủ Demo",
            "thoi_gian_tran_con_lai": 420 if che_do in ("xep_hang", "giai") else None,
            "thoi_gian_x_con_lai": 420 if che_do in ("xep_hang", "giai") else None,
            "thoi_gian_o_con_lai": 420 if che_do in ("xep_hang", "giai") else None,
        })
        self.man_hinh["ban_co"].cap_nhat_khan_gia(["Nam Em", "Nhật Tân"])
        self.hien_man_hinh("ban_co")

    def _xu_ly_hang_doi_mang(self) -> None:
        try:
            while True:
                goi = self.hang_doi.get_nowait()
                self._dieu_phoi_su_kien(goi)
        except queue.Empty:
            pass
        self.root.after(50, self._xu_ly_hang_doi_mang)

    def _dieu_phoi_su_kien(self, goi: Dict) -> None:
        loai = goi.get("type")
        trang_thai = goi.get("status")
        d = goi.get("data") or {}
        loi = goi.get("error") or {}

        if loai == "_TRANG_THAI_KET_NOI":
            ok = d.get("connected", False)
            self.man_hinh["dang_nhap"].cap_nhat_trang_thai_ket_noi(ok, self.mang.rtt_ms)
            self.man_hinh["sanh"].cap_nhat_ket_noi(ok, self.mang.rtt_ms)
            if not ok and loi.get("message"):
                messagebox.showerror("Lỗi kết nối", loi["message"])
            return

        if loai == "_CAP_NHAT_RTT":
            rtt = d.get("rtt_ms")
            self.man_hinh["dang_nhap"].cap_nhat_trang_thai_ket_noi(True, rtt)
            self.man_hinh["sanh"].cap_nhat_ket_noi(True, rtt)
            return

        # Xử lý gói tin lỗi chuẩn {status: "ERROR", error: {code, message}}
        if trang_thai == "ERROR" or loai == SV_LOI:
            ma_loi = loi.get("code", "ERROR")
            thong_diep = loi.get("message", "Yêu cầu không hợp lệ.")
            messagebox.showerror(f"Lỗi từ Máy chủ ({ma_loi})", thong_diep)
            return

        # Phản hồi kiểm thử Echo từ kiem_thu/server_echo.py
        if loai == SV_ECHO_RESULT:
            rtt_txt = f"{self.mang.rtt_ms} ms" if self.mang.rtt_ms is not None else "N/A"
            messagebox.showinfo(
                "Test ECHO thành công",
                f"Đã giao tiếp TCP 4-byte framing khớp với Server!\nRTT: {rtt_txt}\nPhản hồi: {d}",
            )
            return

        if loai in (SV_DANG_NHAP_OK, SV_DANG_KY_OK, SV_KHOI_PHUC_OK):
            self.che_do_demo = False
            self.ho_so = d.get("nguoi_choi", d)
            token = d.get("session_token") or d.get("khoa_phien")
            if token:
                self.mang.luu_token_cuc_bo(token, self.ho_so.get("ten_hien_thi", ""))
                self.man_hinh["dang_nhap"].cap_nhat_nut_khoi_phuc()
            self.man_hinh["sanh"].cap_nhat_ho_so(self.ho_so)
            self.man_hinh["sanh"].cap_nhat_ket_noi(True, self.mang.rtt_ms)
            if d.get("phong_hoac_tran"):
                self.man_hinh["ban_co"].nap_trang_thai_phong(d["phong_hoac_tran"])
                self.hien_man_hinh("ban_co")
            else:
                self.hien_man_hinh("sanh")

        elif loai == SV_DOI_TEN_OK:
            self.ho_so["ten_hien_thi"] = d.get("ten_hien_thi", self.ho_so.get("ten_hien_thi"))
            self.man_hinh["sanh"].cap_nhat_ho_so(self.ho_so)

        elif loai == SV_CAP_NHAT_HO_SO:
            if isinstance(d, dict) and d:
                self.ho_so = d
                self.man_hinh["sanh"].cap_nhat_ho_so(self.ho_so)

        elif loai in (SV_TRANG_THAI_PHONG, SV_BAT_DAU_TRAN):
            if loai == SV_BAT_DAU_TRAN and self.cua_so_giai and self.cua_so_giai.winfo_exists():
                self.cua_so_giai.destroy()
            self.man_hinh["sanh"].dat_trang_thai_tim_tran(False)
            self.man_hinh["ban_co"].nap_trang_thai_phong(d)
            self.hien_man_hinh("ban_co")

        elif loai == SV_CAP_NHAT_BAN_CO:
            self.man_hinh["ban_co"].cap_nhat_nuoc_di(d)

        elif loai == SV_CAP_NHAT_DONG_HO:
            self.man_hinh["ban_co"].cap_nhat_dong_ho(
                d.get("thoi_gian_tran_con_lai"), d.get("thoi_gian_x_con_lai"), d.get("thoi_gian_o_con_lai")
            )

        elif loai == SV_KET_THUC_TRAN:
            self.man_hinh["ban_co"].trang_thai = "ket_thuc"
            self.man_hinh["ban_co"].nut_san_sang.configure(state="disabled")
            if self.man_hinh["ban_co"].che_do == "thuong" and not self.man_hinh["ban_co"].la_khan_gia:
                self.man_hinh["ban_co"].nut_choi_lai.configure(state="normal")
            messagebox.showinfo("Kết thúc trận đấu", d.get("thong_bao", f"Kết quả: {d.get('ket_qua')}"))

        elif loai == SV_TIN_NHAN_MOI:
            self.man_hinh["ban_co"].them_tin_nhan(d.get("ten_nguoi_gui", "?"), d.get("noi_dung", ""))

        elif loai == SV_DS_KHAN_GIA:
            self.man_hinh["ban_co"].cap_nhat_khan_gia(d.get("danh_sach_khan_gia", []))

        elif loai == SV_DS_PHONG_DANG_DAU:
            self.man_hinh["sanh"].cap_nhat_danh_sach_xem_dau(d.get("danh_sach", []))

        elif loai == SV_DU_LIEU_BXH and self.cua_so_bxh and self.cua_so_bxh.winfo_exists():
            self.cua_so_bxh.nap_du_lieu(d.get("danh_sach", []), d.get("ban_than", {}))

        elif loai == SV_DU_LIEU_GIAI and self.cua_so_giai and self.cua_so_giai.winfo_exists():
            self.cua_so_giai.nap_du_lieu(d)

        elif loai == SV_DOI_THU_ROT_MANG:
            self.man_hinh["ban_co"].hien_canh_bao_rot_mang(
                f"⚠ Đối thủ mất kết nối! Tạm dừng chờ {d.get('thoi_gian_cho_giay', 60)}s..."
            )

        elif loai == SV_DOI_THU_KET_NOI_LAI:
            self.man_hinh["ban_co"].hien_canh_bao_rot_mang("")

        elif loai == SV_THONG_BAO:
            messagebox.showinfo("Thông báo", d.get("noi_dung", ""))

        elif loai == SV_DE_NGHI_CHOI_LAI:
            ten_gui = d.get("ten_nguoi_gui", "Đối thủ")
            dong_y = messagebox.askyesno(
                "Lời mời chơi lại",
                f"{ten_gui} muốn chơi lại ván mới. Bạn có đồng ý không?",
            )
            self.mang.gui_goi_tin(
                LOAI_PHAN_HOI_CHOI_LAI,
                {
                    "ma_tran": d.get("ma_tran"),
                    "ma_phong": d.get("ma_phong"),
                    "dong_y": dong_y,
                },
            )

    def _khi_dong_ung_dung(self) -> None:
        self.mang.ngat_ket_noi(thong_bao_ui=False)
        self.root.destroy()

    def chay(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    UngDungCaroClient().chay()