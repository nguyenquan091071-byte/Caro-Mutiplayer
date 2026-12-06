# may_khach/giao_dien/bang_ban_co_19x19.py
# Phòng chờ & Bàn cờ 19x19 Canvas: Chuẩn bị trận (N07), Đánh cờ (N08.1-N08.2),
# 3 Đồng hồ (N08.3), Trò chuyện 5s/tin (N09.1), Khán giả (N09.2), Chơi lại (N09.3), Rời phòng (N09.4).

import time
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, List, Optional, Tuple

from may_khach.ket_noi_mang import (
    DO_DAI_TIN_NHAN_TOI_DA,
    KICH_THUOC_BAN_CO,
    LOAI_CHON_QUAN,
    LOAI_CHON_THOI_GIAN,
    LOAI_CHOI_LAI,
    LOAI_DANH_CO,
    LOAI_GUI_CHAT,
    LOAI_ROI_PHONG,
    LOAI_SAN_SANG,
    LOAI_THOAT_XEM,
    THOI_GIAN_CHO_CHAT_S,
    THOI_GIAN_CHO_NUOC_DI_S,
)

KICH_THUOC_O = 28
LE_CANVAS = 24


def dinh_dang_giay(giay: Optional[int]) -> str:
    if giay is None:
        return "Tự do"
    giay = max(0, int(giay))
    return f"{giay // 60:02d}:{giay % 60:02d}"


class BangBanCo19x19(tk.Frame):
    def __init__(self, cha, ung_dung):
        super().__init__(cha, bg="#f1f5f9")
        self.app = ung_dung

        self.ma_phong: Optional[str] = None
        self.ma_tran: Optional[str] = None
        self.che_do: str = "thuong"  # thuong | xep_hang | may | giai
        self.la_chu_phong: bool = False
        self.la_khan_gia: bool = False
        self.phe_quan_toi: str = "X"
        self.luot_hien_tai: str = "X"
        self.phien_ban: int = 0
        self.trang_thai: str = "cho"  # cho | dang_choi | tam_dung | ket_thuc
        self.ban_co: List[List[str]] = [["" for _ in range(KICH_THUOC_BAN_CO)] for _ in range(KICH_THUOC_BAN_CO)]
        self.nuoc_vua_di: Optional[Tuple[int, int]] = None

        self._lan_danh_cuoi: float = 0.0
        self._lan_chat_cuoi: float = 0.0
        self._tao_giao_dien()

    def _tao_giao_dien(self) -> None:
        thanh_tren = tk.Frame(self, bg="#1b4965", padx=14, pady=8)
        thanh_tren.pack(fill="x")

        self.nhan_thong_tin_phong = tk.Label(
            thanh_tren, text="Phòng: --- | Chế độ: Đấu thường",
            fg="white", bg="#1b4965", font=("Segoe UI", 11, "bold"),
        )
        self.nhan_thong_tin_phong.pack(side="left")

        self.nhan_luot = tk.Label(
            thanh_tren, text="Lượt: X", fg="#fde047", bg="#1b4965", font=("Segoe UI", 11, "bold")
        )
        self.nhan_luot.pack(side="right", padx=12)

        thanh_dong_ho = tk.Frame(self, bg="#e2e8f0", padx=14, pady=6)
        thanh_dong_ho.pack(fill="x")

        self.nhan_dh_x = tk.Label(
            thanh_dong_ho, text="Quân X: 07:00", bg="#fee2e2", fg="#991b1b", font=("Consolas", 11, "bold"), padx=10, pady=3
        )
        self.nhan_dh_x.pack(side="left", padx=(0, 8))

        self.nhan_dh_tong = tk.Label(
            thanh_dong_ho, text="Tổng trận: 07:00", bg="#fef3c7", fg="#92400e", font=("Consolas", 11, "bold"), padx=10, pady=3
        )
        self.nhan_dh_tong.pack(side="left", padx=8)

        self.nhan_dh_o = tk.Label(
            thanh_dong_ho, text="Quân O: 07:00", bg="#dbeafe", fg="#1e40af", font=("Consolas", 11, "bold"), padx=10, pady=3
        )
        self.nhan_dh_o.pack(side="left", padx=8)

        self.nhan_canh_bao_mang = tk.Label(
            thanh_dong_ho, text="", bg="#e2e8f0", fg="#dc2626", font=("Segoe UI", 9, "bold")
        )
        self.nhan_canh_bao_mang.pack(side="right")

        than = tk.Frame(self, bg="#f1f5f9", padx=12, pady=10)
        than.pack(fill="both", expand=True)

        chieu_rong_cv = LE_CANVAS * 2 + KICH_THUOC_O * (KICH_THUOC_BAN_CO - 1)
        khung_co = tk.Frame(than, bg="#f1f5f9")
        khung_co.pack(side="left", anchor="n")

        self.canvas = tk.Canvas(
            khung_co, width=chieu_rong_cv, height=chieu_rong_cv, bg="#f7e3b5",
            highlightthickness=1, highlightbackground="#92400e",
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._xu_ly_click_ban_co)

        khung_nut = tk.Frame(khung_co, bg="#f1f5f9", pady=8)
        khung_nut.pack(fill="x")

        self.nut_san_sang = ttk.Button(khung_nut, text="✔ Sẵn sàng", command=self._bam_san_sang)
        self.nut_san_sang.pack(side="left", padx=(0, 6))

        self.nut_choi_lai = ttk.Button(khung_nut, text="🔁 Chơi lại", command=self._bam_choi_lai, state="disabled")
        self.nut_choi_lai.pack(side="left", padx=6)

        self.nut_roi_phong = ttk.Button(khung_nut, text="🚪 Rời phòng", command=self._bam_roi_phong)
        self.nut_roi_phong.pack(side="right")

        cot_phai = tk.Frame(than, bg="#f1f5f9", width=310)
        cot_phai.pack(side="right", fill="both", expand=True, padx=(12, 0))

        self.hop_cai_dat = tk.LabelFrame(cot_phai, text="Cài đặt phòng (Chủ phòng - N07)", bg="white", padx=8, pady=6)
        self.hop_cai_dat.pack(fill="x", pady=(0, 8))

        hang1 = tk.Frame(self.hop_cai_dat, bg="white")
        hang1.pack(fill="x", pady=2)
        tk.Label(hang1, text="Quân chủ phòng:", bg="white").pack(side="left")
        self.bien_quan = tk.StringVar(value="X")
        ttk.Radiobutton(hang1, text="X (đi trước)", variable=self.bien_quan, value="X", command=self._doi_quan).pack(side="left", padx=4)
        ttk.Radiobutton(hang1, text="O", variable=self.bien_quan, value="O", command=self._doi_quan).pack(side="left")

        hang2 = tk.Frame(self.hop_cai_dat, bg="white")
        hang2.pack(fill="x", pady=2)
        tk.Label(hang2, text="Thời gian:", bg="white").pack(side="left")
        self.bien_gio = tk.StringVar(value="Tự do")
        ttk.Combobox(hang2, textvariable=self.bien_gio, values=["Tự do", "5 phút", "10 phút", "15 phút"], state="readonly", width=9).pack(side="left", padx=4)
        ttk.Button(hang2, text="Áp dụng", command=self._doi_thoi_gian).pack(side="right")

        self.hop_chat = tk.LabelFrame(cot_phai, text="Trò chuyện trong phòng (1 tin / 5s)", bg="white", padx=8, pady=6)
        self.hop_chat.pack(fill="both", expand=True, pady=(0, 8))

        self.khung_tin_nhan = tk.Text(self.hop_chat, height=11, state="disabled", wrap="word", font=("Segoe UI", 9), bg="#f8fafc")
        self.khung_tin_nhan.pack(fill="both", expand=True, pady=(0, 6))

        hang_nhap_chat = tk.Frame(self.hop_chat, bg="white")
        hang_nhap_chat.pack(fill="x")
        self.o_chat = ttk.Entry(hang_nhap_chat)
        self.o_chat.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.o_chat.bind("<Return>", lambda _e: self._bam_gui_chat())
        ttk.Button(hang_nhap_chat, text="Gửi", width=6, command=self._bam_gui_chat).pack(side="right")

        hop_kg = tk.LabelFrame(cot_phai, text="Khán giả đang xem (N09.2)", bg="white", padx=8, pady=6)
        hop_kg.pack(fill="x")
        self.ds_khan_gia = tk.Listbox(hop_kg, height=4, font=("Segoe UI", 9))
        self.ds_khan_gia.pack(fill="x")

        self.ve_lai_ban_co()

    def nap_trang_thai_phong(self, data: Dict) -> None:
        self.ma_phong = data.get("ma_phong")
        self.ma_tran = data.get("ma_tran")
        self.che_do = data.get("che_do", "thuong")
        self.la_chu_phong = bool(data.get("la_chu_phong", False))
        self.la_khan_gia = bool(data.get("la_khan_gia", False))
        self.phe_quan_toi = data.get("phe_quan", "X")
        self.luot_hien_tai = data.get("luot_hien_tai", "X")
        self.phien_ban = data.get("phien_ban", 0)
        self.trang_thai = data.get("trang_thai", "cho")

        ten_x = data.get("ten_x", "Chờ người chơi...")
        ten_o = data.get("ten_o", "Chờ người chơi...")
        ma_hien = self.ma_phong or self.ma_tran or "---"
        vai_tro = "KHÁN GIẢ (Chỉ đọc)" if self.la_khan_gia else f"Bạn cầm quân {self.phe_quan_toi}"
        self.nhan_thong_tin_phong.configure(
            text=f"Mã: {ma_hien} | Chế độ: {self.che_do.upper()} | X: {ten_x} vs O: {ten_o} | {vai_tro}"
        )
        self.nhan_luot.configure(text=f"Lượt hiện tại: {self.luot_hien_tai}")

        if data.get("ban_co"):
            self.ban_co = data["ban_co"]
        else:
            self.ban_co = [["" for _ in range(KICH_THUOC_BAN_CO)] for _ in range(KICH_THUOC_BAN_CO)]
        self.nuoc_vua_di = tuple(data["nuoc_vua_di"]) if data.get("nuoc_vua_di") else None
        self.ve_lai_ban_co()

        self.cap_nhat_dong_ho(
            data.get("thoi_gian_tran_con_lai"), data.get("thoi_gian_x_con_lai"), data.get("thoi_gian_o_con_lai")
        )

        if self.la_khan_gia:
            self.hop_cai_dat.pack_forget()
            self.hop_chat.pack_forget()
            self.nut_san_sang.configure(state="disabled")
            self.nut_choi_lai.configure(state="disabled")
            self.nut_roi_phong.configure(text="🚪 Thoát xem")
        else:
            self.nut_roi_phong.configure(text="🚪 Rời trận" if self.che_do in ("xep_hang", "giai") else "🚪 Rời phòng")
            if not self.hop_chat.winfo_ismapped():
                self.hop_chat.pack(fill="both", expand=True, pady=(0, 8))
            if self.che_do == "thuong" and self.trang_thai == "cho" and self.la_chu_phong:
                self.hop_cai_dat.pack(fill="x", pady=(0, 8), before=self.hop_chat)
            else:
                self.hop_cai_dat.pack_forget()
            self.nut_san_sang.configure(state="normal" if (self.che_do == "thuong" and self.trang_thai == "cho") else "disabled")
            self.nut_choi_lai.configure(state="normal" if (self.che_do == "thuong" and self.trang_thai == "ket_thuc") else "disabled")

    def cap_nhat_nuoc_di(self, data: Dict) -> None:
        r, c = data["dong"], data["cot"]
        quan = data["phe_quan"]
        self.ban_co[r][c] = quan
        self.nuoc_vua_di = (r, c)
        self.phien_ban = data.get("phien_ban", self.phien_ban + 1)
        self.luot_hien_tai = data.get("luot_hien_tai", "O" if quan == "X" else "X")
        self.nhan_luot.configure(text=f"Lượt hiện tại: {self.luot_hien_tai}")
        self.ve_lai_ban_co()

    def cap_nhat_dong_ho(self, tong, x_giay, o_giay) -> None:
        self.nhan_dh_tong.configure(text=f"Tổng trận: {dinh_dang_giay(tong)}")
        self.nhan_dh_x.configure(text=f"Quân X: {dinh_dang_giay(x_giay)}")
        self.nhan_dh_o.configure(text=f"Quân O: {dinh_dang_giay(o_giay)}")

    def cap_nhat_khan_gia(self, ds_ten: List[str]) -> None:
        self.ds_khan_gia.delete(0, "end")
        for ten in ds_ten:
            self.ds_khan_gia.insert("end", f"👁 {ten}")

    def them_tin_nhan(self, nguoi_gui: str, noi_dung: str) -> None:
        self.khung_tin_nhan.configure(state="normal")
        self.khung_tin_nhan.insert("end", f"[{nguoi_gui}]: {noi_dung}\n")
        self.khung_tin_nhan.see("end")
        self.khung_tin_nhan.configure(state="disabled")

    def hien_canh_bao_rot_mang(self, noi_dung: str) -> None:
        self.nhan_canh_bao_mang.configure(text=noi_dung)

    def ve_lai_ban_co(self) -> None:
        self.canvas.delete("all")
        cuoi = LE_CANVAS + KICH_THUOC_O * (KICH_THUOC_BAN_CO - 1)

        for i in range(KICH_THUOC_BAN_CO):
            pos = LE_CANVAS + i * KICH_THUOC_O
            self.canvas.create_line(LE_CANVAS, pos, cuoi, pos, fill="#854d0e")
            self.canvas.create_line(pos, LE_CANVAS, pos, cuoi, fill="#854d0e")
            self.canvas.create_text(10, pos, text=str(i), font=("Consolas", 7), fill="#78350f")
            self.canvas.create_text(pos, 10, text=str(i), font=("Consolas", 7), fill="#78350f")

        for r in (3, 9, 15):
            for c in (3, 9, 15):
                x = LE_CANVAS + c * KICH_THUOC_O
                y = LE_CANVAS + r * KICH_THUOC_O
                self.canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#78350f")

        ban_kinh = KICH_THUOC_O * 0.36
        for r in range(KICH_THUOC_BAN_CO):
            for c in range(KICH_THUOC_BAN_CO):
                quan = self.ban_co[r][c]
                if not quan:
                    continue
                x = LE_CANVAS + c * KICH_THUOC_O
                y = LE_CANVAS + r * KICH_THUOC_O
                if self.nuoc_vua_di == (r, c):
                    self.canvas.create_rectangle(
                        x - ban_kinh - 3, y - ban_kinh - 3, x + ban_kinh + 3, y + ban_kinh + 3,
                        outline="#eab308", width=2,
                    )
                if quan == "X":
                    self.canvas.create_line(x - ban_kinh, y - ban_kinh, x + ban_kinh, y + ban_kinh, fill="#dc2626", width=2.5)
                    self.canvas.create_line(x + ban_kinh, y - ban_kinh, x - ban_kinh, y + ban_kinh, fill="#dc2626", width=2.5)
                elif quan == "O":
                    self.canvas.create_oval(x - ban_kinh, y - ban_kinh, x + ban_kinh, y + ban_kinh, outline="#2563eb", width=2.5)

    def _xu_ly_click_ban_co(self, event) -> None:
        if self.la_khan_gia or self.trang_thai != "dang_choi":
            return
        if self.luot_hien_tai != self.phe_quan_toi:
            return

        c = round((event.x - LE_CANVAS) / KICH_THUOC_O)
        r = round((event.y - LE_CANVAS) / KICH_THUOC_O)
        if not (0 <= r < KICH_THUOC_BAN_CO and 0 <= c < KICH_THUOC_BAN_CO):
            return
        if self.ban_co[r][c] != "":
            return

        bay_gio = time.time()
        if bay_gio - self._lan_danh_cuoi < THOI_GIAN_CHO_NUOC_DI_S:
            con_lai = round(THOI_GIAN_CHO_NUOC_DI_S - (bay_gio - self._lan_danh_cuoi), 1)
            self.hien_canh_bao_rot_mang(f"Đánh quá nhanh! Chờ {con_lai}s.")
            return
        self._lan_danh_cuoi = bay_gio
        self.hien_canh_bao_rot_mang("")

        if self.app.che_do_demo:
            quan_vua_danh = self.phe_quan_toi
            quan_tiep = "O" if quan_vua_danh == "X" else "X"
            self.phe_quan_toi = quan_tiep
            self.cap_nhat_nuoc_di({"dong": r, "cot": c, "phe_quan": quan_vua_danh, "luot_hien_tai": quan_tiep})
            return

        self.app.mang.gui_goi_tin(
            LOAI_DANH_CO,
            {"ma_tran": self.ma_tran, "dong": r, "cot": c, "phien_ban_ky_vong": self.phien_ban},
        )

    def _bam_san_sang(self) -> None:
        if self.app.che_do_demo:
            self.trang_thai = "dang_choi"
            self.nut_san_sang.configure(state="disabled")
            self.hop_cai_dat.pack_forget()
            messagebox.showinfo("Demo", "Đã sẵn sàng! Bạn có thể bấm lên bàn cờ 19×19 để đánh thử X/O.")
            return
        self.app.mang.gui_goi_tin(LOAI_SAN_SANG, {"ma_phong": self.ma_phong, "da_san_sang": True})

    def _doi_quan(self) -> None:
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_CHON_QUAN, {"ma_phong": self.ma_phong, "phe_quan": self.bien_quan.get()})

    def _doi_thoi_gian(self) -> None:
        chon = self.bien_gio.get()
        du_lieu = {"ma_phong": self.ma_phong, "che_do_thoi_gian": "tu_do", "thoi_luong_giay": None}
        if chon != "Tự do":
            phut = int(chon.split()[0])
            du_lieu = {"ma_phong": self.ma_phong, "che_do_thoi_gian": "tuy_chinh", "thoi_luong_giay": phut * 60}
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_CHON_THOI_GIAN, du_lieu)

    def _bam_gui_chat(self) -> None:
        noi_dung = self.o_chat.get().strip()
        if not noi_dung:
            return
        if len(noi_dung) > DO_DAI_TIN_NHAN_TOI_DA:
            messagebox.showwarning("Quá dài", f"Tin nhắn tối đa {DO_DAI_TIN_NHAN_TOI_DA} ký tự.")
            return
        bay_gio = time.time()
        if bay_gio - self._lan_chat_cuoi < THOI_GIAN_CHO_CHAT_S:
            messagebox.showwarning("Chống spam", "Bạn chỉ có thể gửi 1 tin nhắn mỗi 5 giây.")
            return
        self._lan_chat_cuoi = bay_gio
        self.o_chat.delete(0, "end")

        if self.app.che_do_demo:
            self.them_tin_nhan(self.app.ho_so.get("ten_hien_thi", "Bạn"), noi_dung)
            return
        self.app.mang.gui_goi_tin(
            LOAI_GUI_CHAT, {"ma_phong": self.ma_phong, "ma_tran": self.ma_tran, "noi_dung": noi_dung}
        )

    def _bam_choi_lai(self) -> None:
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_CHOI_LAI, {"ma_phong": self.ma_phong})

    def _bam_roi_phong(self) -> None:
        if self.la_khan_gia:
            if not self.app.che_do_demo:
                self.app.mang.gui_goi_tin(LOAI_THOAT_XEM, {"ma_tran": self.ma_tran})
            self.app.hien_man_hinh("sanh")
            return

        if self.trang_thai == "dang_choi" and self.che_do != "may":
            xac_nhan = messagebox.askyesno(
                "Cảnh báo hình phạt (N09.4)",
                "Rời phòng giữa trận với người sẽ bị XỬ THUA NGAY, cấm xếp hạng 30 giây và phải chơi 1 trận Đấu thường.\nBạn vẫn muốn rời?",
            )
            if not xac_nhan:
                return

        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_ROI_PHONG, {"ma_phong": self.ma_phong, "ma_tran": self.ma_tran})
        self.app.hien_man_hinh("sanh")