# may_khach/giao_dien/bang_giai_dau.py
# Chức năng N06.1–N06.4: Đăng ký/Hủy giải 8 người (cấp >= 5), Bảng A/B, Nhánh loại trực tiếp, nút Vào trận 60s.

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict

from may_khach.giao_dien.giao_dien_chung import MAU, tao_the
from may_khach.ket_noi_mang import LOAI_DANG_KY_GIAI, LOAI_HUY_DK_GIAI, LOAI_LAY_GIAI_DAU, LOAI_VAO_TRAN_GIAI


class BangGiaiDau(tk.Toplevel):
    def __init__(self, cha, ung_dung):
        super().__init__(cha)
        self.app = ung_dung
        self.title("Giải đấu 8 người theo bậc xếp hạng (N06)")
        self.geometry("820x560")
        self.configure(bg=MAU["nen"])
        self.ma_giai_dau = None
        self.ma_tran_giai_cho = None
        self._tao_giao_dien()

    def _tao_giao_dien(self) -> None:
        thanh_tren = tk.Frame(self, bg=MAU["nen_toi"], padx=16, pady=12)
        thanh_tren.pack(fill="x")

        tk.Label(
            thanh_tren,
            text="🏅 GIẢI ĐẤU CARO 8 NGƯỜI (Yêu cầu từ Cấp độ 5 trở lên)",
            fg="#f8fafc",
            bg=MAU["nen_toi"],
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left")

        thanh_nut = tk.Frame(self, bg=MAU["nen"], padx=16, pady=10)
        thanh_nut.pack(fill="x")
        ttk.Button(
            thanh_nut, text="✅ Đăng ký giải hạng của tôi", style="Success.TButton", command=self._bam_dang_ky
        ).pack(side="left", padx=(0, 8))
        ttk.Button(thanh_nut, text="❌ Hủy đăng ký", style="Danger.TButton", command=self._bam_huy_dk).pack(
            side="left", padx=4
        )
        ttk.Button(thanh_nut, text="🔄 Làm mới", command=self._bam_lam_moi).pack(side="left", padx=4)
        self.nut_vao_tran = ttk.Button(
            thanh_nut,
            text="⚔ Vào trận giải (Hạn 60s)",
            style="Primary.TButton",
            command=self._bam_vao_tran,
            state="disabled",
        )
        self.nut_vao_tran.pack(side="right")

        self.nhan_trang_thai = tk.Label(
            self,
            text="Trạng thái giải: Đang chờ đủ 8/8 người đăng ký...",
            fg=MAU["chinh"],
            bg=MAU["nen"],
            font=("Segoe UI", 10, "bold"),
        )
        self.nhan_trang_thai.pack(anchor="w", padx=16, pady=(0, 6))

        so_tab = ttk.Notebook(self)
        so_tab.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        tab_bang = tk.Frame(so_tab, bg=MAU["nen"], padx=8, pady=8)
        so_tab.add(tab_bang, text="  Vòng bảng (Bảng A & Bảng B)  ")

        self.bang_a = self._tao_bang_diem(tab_bang, "BẢNG A (4 người)")
        self.bang_b = self._tao_bang_diem(tab_bang, "BẢNG B (4 người)")

        tab_loai = tk.Frame(so_tab, bg=MAU["the"], padx=20, pady=18)
        so_tab.add(tab_loai, text="  Nhánh Bán kết – Chung kết  ")
        self.nhan_nhanh = tk.Label(
            tab_loai,
            text="Bán kết 1: Nhất A vs Nhì B\nBán kết 2: Nhất B vs Nhì A\n\nChung kết: Thắng BK1 vs Thắng BK2",
            justify="left",
            font=("Consolas", 11),
            bg=MAU["the"],
            fg=MAU["chu_chinh"],
        )
        self.nhan_nhanh.pack(anchor="nw")

    def _tao_bang_diem(self, cha, tieu_de: str) -> ttk.Treeview:
        the, nd = tao_the(cha, tieu_de, padx=8, pady=6)
        the.pack(fill="both", expand=True, pady=6)
        tv = ttk.Treeview(nd, columns=("hang", "ten", "diem", "tt", "gio"), show="headings", height=4)
        for ma, ten, rong in [
            ("hang", "Hạng", 60),
            ("ten", "Người chơi", 260),
            ("diem", "Điểm bảng", 90),
            ("tt", "T/B", 80),
            ("gio", "Thời gian dùng", 130),
        ]:
            tv.heading(ma, text=ten)
            tv.column(ma, width=rong, anchor="center" if ma != "ten" else "w")
        tv.tag_configure("chan", background="#ffffff")
        tv.tag_configure("le", background="#f8fafc")
        tv.pack(fill="both", expand=True)
        return tv

    def nap_du_lieu(self, data: Dict) -> None:
        self.ma_giai_dau = data.get("ma_giai_dau")
        self.ma_tran_giai_cho = data.get("ma_tran_giai_cho")
        so_nguoi = data.get("so_nguoi_dang_ky", 0)
        trang_thai = data.get("trang_thai", "dang_ky")
        ten_giai = data.get("ten_giai", f"Giải hạng {data.get('bac_xep_hang', self.app.ho_so.get('bac_xep_hang', 'E'))}")

        ten_vo_dich = data.get("ten_vo_dich")
        vd_txt = f"  |  🏆 Vô địch: {ten_vo_dich}" if ten_vo_dich else ""
        self.nhan_trang_thai.configure(
            text=f"{ten_giai}  |  Trạng thái: {trang_thai}  |  Đã đăng ký: {so_nguoi}/8{vd_txt}"
        )
        self.nut_vao_tran.configure(state="normal" if self.ma_tran_giai_cho else "disabled")

        for tv, khoa in ((self.bang_a, "bang_a"), (self.bang_b, "bang_b")):
            for muc in tv.get_children():
                tv.delete(muc)
            for idx, p in enumerate(data.get(khoa, []), start=1):
                tag = "chan" if idx % 2 == 1 else "le"
                tv.insert(
                    "",
                    "end",
                    values=(
                        p.get("hang_trong_bang", idx),
                        p.get("ten_hien_thi", ""),
                        p.get("diem_bang", 0),
                        f"{p.get('so_tran_thang', 0)}/{p.get('so_tran_thua', 0)}",
                        f"{p.get('thoi_gian_da_dung_ms', 0) // 1000}s",
                    ),
                    tags=(tag,),
                )

        if data.get("nhanh_loai_truc_tiep"):
            self.nhan_nhanh.configure(text=data["nhanh_loai_truc_tiep"])

    def _bam_dang_ky(self) -> None:
        if self.app.ho_so.get("cap_do", 1) < 5:
            messagebox.showwarning("Chưa đủ cấp độ", "Bạn cần đạt từ Cấp độ 5 (400 KN) trở lên mới được đăng ký giải (N06.1).")
            return
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_DANG_KY_GIAI, {"bac_xep_hang": self.app.ho_so.get("bac_xep_hang", "E")})
        else:
            messagebox.showinfo("Demo", "Đã gửi yêu cầu đăng ký giải đấu!")

    def _bam_huy_dk(self) -> None:
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_HUY_DK_GIAI, {"ma_giai_dau": self.ma_giai_dau})

    def _bam_lam_moi(self) -> None:
        if not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_LAY_GIAI_DAU)

    def _bam_vao_tran(self) -> None:
        if self.ma_tran_giai_cho and not self.app.che_do_demo:
            self.app.mang.gui_goi_tin(LOAI_VAO_TRAN_GIAI, {"ma_tran_giai": self.ma_tran_giai_cho})
