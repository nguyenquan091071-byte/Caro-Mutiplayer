# may_khach/giao_dien/bang_xep_hang.py
# Chức năng N04.3: Hiển thị Bảng xếp hạng từ view v_bang_xep_hang (chỉ đọc).

import tkinter as tk
from tkinter import ttk
from typing import Dict, List

from may_khach.giao_dien.giao_dien_chung import MAU


class BangXepHang(tk.Toplevel):
    def __init__(self, cha):
        super().__init__(cha)
        self.title("Bảng Xếp Hạng - Caro Multiplayer (N04.3)")
        self.geometry("720x470")
        self.configure(bg=MAU["nen"])

        thanh_tren = tk.Frame(self, bg=MAU["nen_toi"], padx=16, pady=12)
        thanh_tren.pack(fill="x")
        tk.Label(
            thanh_tren, text="🏆 BẢNG XẾP HẠNG NGƯỜI CHƠI ĐỨNG ĐẦU", font=("Segoe UI", 12, "bold"), fg="#f8fafc", bg=MAU["nen_toi"]
        ).pack(side="left")

        self.nhan_hang_toi = tk.Label(
            self, text="Hạng hiện tại của bạn: ---", font=("Segoe UI", 10, "bold"), fg=MAU["chinh"], bg=MAU["nen"], pady=8
        )
        self.nhan_hang_toi.pack(fill="x")

        khung_bang = tk.Frame(self, bg=MAU["the"], highlightbackground=MAU["vien"], highlightthickness=1)
        khung_bang.pack(fill="both", expand=True, padx=16, pady=(0, 8))

        cot = ("thu_hang", "ten_hien_thi", "cap_do", "bac_xep_hang", "diem_xep_hang", "thang_thua")
        self.bang = ttk.Treeview(khung_bang, columns=cot, show="headings", height=13)
        for ma, tieu_de, rong in [
            ("thu_hang", "Hạng", 65),
            ("ten_hien_thi", "Tên hiển thị", 210),
            ("cap_do", "Cấp độ", 85),
            ("bac_xep_hang", "Bậc", 75),
            ("diem_xep_hang", "Điểm XH", 95),
            ("thang_thua", "Thắng / Thua", 115),
        ]:
            self.bang.heading(ma, text=tieu_de)
            self.bang.column(ma, width=rong, anchor="center" if ma != "ten_hien_thi" else "w")
        self.bang.tag_configure("chan", background="#ffffff")
        self.bang.tag_configure("le", background="#f8fafc")
        self.bang.pack(fill="both", expand=True)

        ttk.Button(self, text="Đóng", command=self.destroy).pack(pady=(2, 12))

    def nap_du_lieu(self, ds_top: List[Dict], hang_toi: Dict) -> None:
        for muc in self.bang.get_children():
            self.bang.delete(muc)
        for i, p in enumerate(ds_top):
            tag = "chan" if i % 2 == 0 else "le"
            self.bang.insert(
                "",
                "end",
                values=(
                    p.get("thu_hang", p.get("hang", "-")),
                    p.get("ten_hien_thi", ""),
                    f"Cấp {p.get('cap_do', 1)}",
                    p.get("bac_xep_hang", "E"),
                    p.get("diem_xep_hang", 0),
                    f"{p.get('so_tran_thang', 0)} / {p.get('so_tran_thua', 0)}",
                ),
                tags=(tag,),
            )
        if hang_toi:
            self.nhan_hang_toi.configure(
                text=f"Hạng của bạn: #{hang_toi.get('thu_hang', '-')}  |  Bậc {hang_toi.get('bac_xep_hang', 'E')} ({hang_toi.get('diem_xep_hang', 0)} điểm)"
            )
