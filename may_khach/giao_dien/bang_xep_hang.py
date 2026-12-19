# may_khach/giao_dien/bang_xep_hang.py
# Chức năng N04.3: Hiển thị Bảng xếp hạng từ view v_bang_xep_hang (chỉ đọc).

import tkinter as tk
from tkinter import ttk
from typing import Dict, List


class BangXepHang(tk.Toplevel):
    def __init__(self, cha):
        super().__init__(cha)
        self.title("Bảng Xếp Hạng - Caro Multiplayer (N04.3)")
        self.geometry("680x440")

        tk.Label(self, text="BẢNG XẾP HẠNG NGƯỜI CHƠI ĐỨNG ĐẦU", font=("Segoe UI", 13, "bold"), fg="#1b4965").pack(pady=(10, 4))
        self.nhan_hang_toi = tk.Label(self, text="Hạng hiện tại của bạn: ---", font=("Segoe UI", 10, "bold"), fg="#0f766e")
        self.nhan_hang_toi.pack(pady=(0, 8))

        cot = ("thu_hang", "ten_hien_thi", "cap_do", "bac_xep_hang", "diem_xep_hang", "thang_thua")
        self.bang = ttk.Treeview(self, columns=cot, show="headings", height=14)
        for ma, tieu_de, rong in [
            ("thu_hang", "Hạng", 60),
            ("ten_hien_thi", "Tên hiển thị", 190),
            ("cap_do", "Cấp độ", 80),
            ("bac_xep_hang", "Hạng", 80),
            ("diem_xep_hang", "Điểm XH", 95),
            ("thang_thua", "Thắng / Thua", 110),
        ]:
            self.bang.heading(ma, text=tieu_de)
            self.bang.column(ma, width=rong, anchor="center" if ma != "ten_hien_thi" else "w")
        self.bang.pack(fill="both", expand=True, padx=14, pady=4)

        ttk.Button(self, text="Đóng", command=self.destroy).pack(pady=8)

    def nap_du_lieu(self, ds_top: List[Dict], hang_toi: Dict) -> None:
        for muc in self.bang.get_children():
            self.bang.delete(muc)
        for p in ds_top:
            self.bang.insert(
                "", "end",
                values=(
                    p.get("thu_hang", p.get("hang", "-")),
                    p.get("ten_hien_thi", ""),
                    f"Cấp {p.get('cap_do', 1)}",
                    p.get("bac_xep_hang", "E"),
                    p.get("diem_xep_hang", 0),
                    f"{p.get('so_tran_thang', 0)} / {p.get('so_tran_thua', 0)}",
                ),
            )
        if hang_toi:
            self.nhan_hang_toi.configure(
                text=f"Hạng của bạn: #{hang_toi.get('thu_hang', '-')} | Hạng {hang_toi.get('bac_xep_hang', 'E')} ({hang_toi.get('diem_xep_hang', 0)} điểm)"
            )