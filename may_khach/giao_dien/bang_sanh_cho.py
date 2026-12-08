# may_khach/giao_dien/bang_sanh_cho.py
# Sảnh chính: Quản lý phòng (N02), Đấu thường (N03), Đấu xếp hạng (N04.1),
# Chơi với máy 3 cấp (N01.4), Xem đấu khán giả (N05.1), Đổi tên (N02.3), BXH & Giải đấu.

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Dict, List

from may_khach.giao_dien.bang_luat_choi import mo_bang_luat_choi
from may_khach.ket_noi_mang import (
    LOAI_CHOI_VOI_MAY,
    LOAI_DOI_TEN,
    LOAI_HUY_TIM_TRAN,
    LOAI_LAY_BXH,
    LOAI_LAY_GIAI_DAU,
    LOAI_LAY_PHONG_DANG_DAU,
    LOAI_TAO_PHONG,
    LOAI_TIM_TRAN,
    LOAI_VAO_PHONG,
    LOAI_XEM_DAU,
)

DS_DO_KHO_BOT = {"1 - Dễ": 1, "2 - Trung bình": 2, "3 - Khó": 3}


class BangSanhCho(tk.Frame):
    def __init__(self, cha, ung_dung):
        super().__init__(cha, bg="#f1f5f9")
        self.app = ung_dung
        self.dang_tim_tran = False
        self._tao_giao_dien()

    def _tao_giao_dien(self) -> None:
        thanh_tren = tk.Frame(self, bg="#1b4965", padx=16, pady=10)
        thanh_tren.pack(fill="x")

        self.nhan_ho_so = tk.Label(
            thanh_tren,
            text="Người chơi: --- | Cấp 1 (0 KN) | Hạng E (0 điểm)",
            fg="white", bg="#1b4965", font=("Segoe UI", 11, "bold"),
        )
        self.nhan_ho_so.pack(side="left")

        self.nhan_mang = tk.Label(
            thanh_tren, text="● Đã kết nối", fg="#86efac", bg="#1b4965", font=("Segoe UI", 9, "bold")
        )
        self.nhan_mang.pack(side="right")

        ttk.Button(thanh_tren, text="Đổi tên", command=self._bam_doi_ten).pack(side="right", padx=10)

        than = tk.Frame(self, bg="#f1f5f9", padx=16, pady=14)
        than.pack(fill="both", expand=True)

        cot_trai = tk.Frame(than, bg="#f1f5f9")
        cot_trai.pack(side="left", fill="both", expand=True, padx=(0, 10))

        # 1. Chế độ thi đấu
        hop_che_do = tk.LabelFrame(cot_trai, text="Chế độ thi đấu", bg="white", padx=12, pady=10)
        hop_che_do.pack(fill="x", pady=(0, 10))

        self.nut_dau_rank = ttk.Button(hop_che_do, text="🏆 Chơi ngay (Đấu xếp hạng - 7 phút)", command=self._bam_dau_rank)
        self.nut_dau_rank.pack(fill="x", ipady=5, pady=3)

        self.nut_dau_thuong = ttk.Button(hop_che_do, text="⚡ Đấu thường (Ghép nhanh FIFO)", command=self._bam_dau_thuong)
        self.nut_dau_thuong.pack(fill="x", ipady=5, pady=3)

        khung_bot = tk.Frame(hop_che_do, bg="white")
        khung_bot.pack(fill="x", pady=(6, 2))
        tk.Label(khung_bot, text="🤖 Chơi với máy:", bg="white", font=("Segoe UI", 9, "bold")).pack(side="left")
        self.bien_do_kho = tk.StringVar(value="2 - Trung bình")
        ttk.Combobox(
            khung_bot, textvariable=self.bien_do_kho, values=list(DS_DO_KHO_BOT.keys()), state="readonly", width=15
        ).pack(side="left", padx=6)
        self.nut_bot = ttk.Button(khung_bot, text="Bắt đầu", command=self._bam_choi_may)
        self.nut_bot.pack(side="left", fill="x", expand=True)

        self.khung_tim = tk.Frame(hop_che_do, bg="#fef3c7", bd=1, relief="solid", padx=8, pady=6)
        self.nhan_tim = tk.Label(
            self.khung_tim, text="⏳ Đang tìm đối thủ...", bg="#fef3c7", fg="#92400e", font=("Segoe UI", 9, "bold")
        )
        self.nhan_tim.pack(side="left")
        ttk.Button(self.khung_tim, text="Hủy tìm", command=self._bam_huy_tim).pack(side="right")

        self.nhan_phat = tk.Label(hop_che_do, text="", bg="white", fg="#dc2626", font=("Segoe UI", 9))
        self.nhan_phat.pack(anchor="w", pady=(4, 0))

        # 2. Phòng chơi tự tạo
        hop_phong = tk.LabelFrame(cot_trai, text="Phòng chơi tự tạo (Ván thường - N02)", bg="white", padx=12, pady=10)
        hop_phong.pack(fill="x", pady=(0, 10))

        self.nut_tao_phong = ttk.Button(hop_phong, text="➕ Tạo phòng mới", command=self._bam_tao_phong)
        self.nut_tao_phong.pack(fill="x", ipady=4, pady=(0, 8))

        hang_vao = tk.Frame(hop_phong, bg="white")
        hang_vao.pack(fill="x")
        tk.Label(hang_vao, text="Mã phòng:", bg="white").pack(side="left")
        self.o_ma_phong = ttk.Entry(hang_vao, width=16)
        self.o_ma_phong.pack(side="left", padx=6, fill="x", expand=True)
        self.nut_vao_phong = ttk.Button(hang_vao, text="Vào phòng", command=self._bam_vao_phong)
        self.nut_vao_phong.pack(side="right")

        # 3. Xếp hạng & Giải đấu
        hop_tien_ich = tk.LabelFrame(cot_trai, text="Xếp hạng & Giải đấu", bg="white", padx=12, pady=10)
        hop_tien_ich.pack(fill="x")

        ttk.Button(hop_tien_ich, text="📊 Bảng Xếp Hạng (N04.3)", command=self._mo_bxh).pack(fill="x", ipady=3, pady=2)
        ttk.Button(hop_tien_ich, text="🏅 Đấu Giải 8 Người (N06 - Yêu cầu Cấp ≥ 5)", command=self._mo_giai_dau).pack(
            fill="x", ipady=3, pady=2
        )
        ttk.Button(hop_tien_ich, text="📖 Luật chơi & Hướng dẫn", command=lambda: mo_bang_luat_choi(self)).pack(
            fill="x", ipady=3, pady=2
        )

        # Cột phải: Xem đấu (v_phong_dang_dau - N05.1)
        cot_phai = tk.LabelFrame(than, text="Danh sách trận đang đấu (Khán giả - N05.1)", bg="white", padx=10, pady=10)
        cot_phai.pack(side="right", fill="both", expand=True)

        cot = ("ma_xem", "che_do", "nguoi_choi", "so_khan_gia")
        self.bang_xem = ttk.Treeview(cot_phai, columns=cot, show="headings", height=16)
        self.bang_xem.heading("ma_xem", text="Mã xem")
        self.bang_xem.heading("che_do", text="Chế độ")
        self.bang_xem.heading("nguoi_choi", text="Hai người chơi")
        self.bang_xem.heading("so_khan_gia", text="Khán giả")
        self.bang_xem.column("ma_xem", width=85, anchor="center")
        self.bang_xem.column("che_do", width=80, anchor="center")
        self.bang_xem.column("nguoi_choi", width=210)
        self.bang_xem.column("so_khan_gia", width=65, anchor="center")
        self.bang_xem.pack(fill="both", expand=True)

        hang_nut_xem = tk.Frame(cot_phai, bg="white", pady=8)
        hang_nut_xem.pack(fill="x")
        ttk.Button(hang_nut_xem, text="🔄 Làm mới danh sách", command=self._lam_moi_xem_dau).pack(side="left")
        ttk.Button(hang_nut_xem, text="👁️ Vào xem đấu", command=self._bam_xem_dau).pack(side="right")

    def cap_nhat_ho_so(self, ho_so: Dict) -> None:
        ten = ho_so.get("ten_hien_thi", "---")
        cap = ho_so.get("cap_do", 1)
        kn = ho_so.get("diem_kinh_nghiem", 0)
        bac = ho_so.get("bac_xep_hang", "E")
        diem = ho_so.get("diem_xep_hang", 0)
        self.nhan_ho_so.configure(
            text=f"Người chơi: {ten}  |  Cấp {cap} ({kn} KN)  |  Hạng {bac} ({diem} điểm)"
        )
        con_cam = ho_so.get("giay_cam_con_lai", 0)
        bat_buoc_thuong = ho_so.get("bat_buoc_dau_thuong", False)
        if con_cam > 0 or bat_buoc_thuong:
            ly_do = []
            if con_cam > 0:
                ly_do.append(f"cấm xếp hạng còn {con_cam}s")
            if bat_buoc_thuong:
                ly_do.append("cần hoàn thành 1 trận Đấu thường")
            self.nhan_phat.configure(text="⚠ Hình phạt rời phòng: " + ", ".join(ly_do))
            self.nut_dau_rank.configure(state="disabled")
        else:
            self.nhan_phat.configure(text="")
            if not self.dang_tim_tran:
                self.nut_dau_rank.configure(state="normal")

    def cap_nhat_ket_noi(self, da_ket_noi: bool, rtt_ms=None) -> None:
        if self.app.che_do_demo:
            self.nhan_mang.configure(text="● Chế độ Demo Offline", fg="#fde047")
        elif da_ket_noi:
            rtt = f" | RTT: {rtt_ms} ms" if rtt_ms is not None else ""
            self.nhan_mang.configure(text=f"● Đã kết nối{rtt}", fg="#86efac")
        else:
            self.nhan_mang.configure(text="● Mất kết nối", fg="#fca5a5")

    def dat_trang_thai_tim_tran(self, dang_tim: bool, nhan: str = "Đang tìm đối thủ...") -> None:
        self.dang_tim_tran = dang_tim
        trang_thai_nut = "disabled" if dang_tim else "normal"
        for nut in (self.nut_dau_rank, self.nut_dau_thuong, self.nut_bot, self.nut_tao_phong, self.nut_vao_phong):
            nut.configure(state=trang_thai_nut)
        if dang_tim:
            self.nhan_tim.configure(text=f"⏳ {nhan}")
            self.khung_tim.pack(fill="x", pady=(8, 0))
        else:
            self.khung_tim.pack_forget()

    def cap_nhat_danh_sach_xem_dau(self, danh_sach: List[Dict]) -> None:
        for muc in self.bang_xem.get_children():
            self.bang_xem.delete(muc)
        for tran in danh_sach:
            self.bang_xem.insert(
                "", "end",
                values=(
                    tran.get("ma_xem", ""),
                    tran.get("che_do", ""),
                    f"{tran.get('ten_x', '?')} ({tran.get('bac_x', '-')}) vs {tran.get('ten_o', '?')} ({tran.get('bac_o', '-')})",
                    tran.get("so_khan_gia", 0),
                ),
            )

    def _bam_doi_ten(self) -> None:
        if self.dang_tim_tran:
            messagebox.showwarning("Không thể đổi tên", "Không được đổi tên khi đang tìm trận.")
            return
        ten_moi = simpledialog.askstring("Đổi tên hiển thị", "Nhập tên mới (1 – 20 ký tự):", parent=self)
        if ten_moi is None:
            return
        ten_moi = ten_moi.strip()
        if not (1 <= len(ten_moi) <= 20):
            messagebox.showwarning("Tên không hợp lệ", "Tên mới phải dài từ 1 đến 20 ký tự.")
            return
        if self.app.che_do_demo:
            self.app.ho_so["ten_hien_thi"] = ten_moi
            self.cap_nhat_ho_so(self.app.ho_so)
        else:
            self.app.mang.gui_goi_tin(LOAI_DOI_TEN, {"ten_hien_thi_moi": ten_moi})

    def _bam_dau_rank(self) -> None:
        if self.app.che_do_demo:
            self.app.mo_ban_co_demo(che_do="xep_hang")
            return
        self.dat_trang_thai_tim_tran(True, "Đang tìm đối thủ Đấu xếp hạng (cùng bậc hoặc ±1 bậc)...")
        self.app.mang.gui_goi_tin(LOAI_TIM_TRAN, {"loai_hang_doi": "xep_hang"})

    def _bam_dau_thuong(self) -> None:
        if self.app.che_do_demo:
            self.app.mo_ban_co_demo(che_do="thuong")
            return
        self.dat_trang_thai_tim_tran(True, "Đang tìm đối thủ Đấu thường (FIFO)...")
        self.app.mang.gui_goi_tin(LOAI_TIM_TRAN, {"loai_hang_doi": "thuong"})

    def _bam_huy_tim(self) -> None:
        self.dat_trang_thai_tim_tran(False)
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_HUY_TIM_TRAN)

    def _bam_choi_may(self) -> None:
        nhan = self.bien_do_kho.get()
        ma_bot = DS_DO_KHO_BOT.get(nhan, 2)
        if self.app.che_do_demo:
            self.app.mo_ban_co_demo(che_do="may", ten_bot=nhan)
            return
        self.app.mang.gui_goi_tin(LOAI_CHOI_VOI_MAY, {"ma_bot": ma_bot})

    def _bam_tao_phong(self) -> None:
        if self.app.che_do_demo:
            self.app.mo_ban_co_demo(che_do="thuong", la_chu_phong=True)
            return
        self.app.mang.gui_goi_tin(LOAI_TAO_PHONG)

    def _bam_vao_phong(self) -> None:
        ma = self.o_ma_phong.get().strip()
        if not ma:
            messagebox.showwarning("Thiếu mã phòng", "Vui lòng nhập mã phòng cần vào.")
            return
        if self.app.che_do_demo:
            self.app.mo_ban_co_demo(che_do="thuong", ma_phong=ma)
            return
        self.app.mang.gui_goi_tin(LOAI_VAO_PHONG, {"ma_phong": ma})

    def _lam_moi_xem_dau(self) -> None:
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_LAY_PHONG_DANG_DAU)

    def _bam_xem_dau(self) -> None:
        chon = self.bang_xem.selection()
        if not chon:
            messagebox.showinfo("Xem đấu", "Hãy chọn một trận trong danh sách để xem.")
            return
        ma_xem = self.bang_xem.item(chon[0], "values")[0]
        if self.app.che_do_demo:
            self.app.mo_ban_co_demo(che_do="xep_hang", la_khan_gia=True)
            return
        self.app.mang.gui_goi_tin(LOAI_XEM_DAU, {"ma_xem": ma_xem})

    def _mo_bxh(self) -> None:
        self.app.mo_bang_xep_hang()
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_LAY_BXH)

    def _mo_giai_dau(self) -> None:
        self.app.mo_bang_giai_dau()
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_LAY_GIAI_DAU)