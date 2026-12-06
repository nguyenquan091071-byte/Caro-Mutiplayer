# may_khach/giao_dien/bang_dang_nhap.py
# Chức năng N01.1 (Nhập tên), N01.2 (Trạng thái kết nối), N01.3 (Luật chơi), N01.5 (Khôi phục phiên)
# + Nút Test ECHO kiểm thử thông mạng trực tiếp với kiem_thu/server_echo.py.

import tkinter as tk
from tkinter import messagebox, ttk

from may_khach.giao_dien.bang_luat_choi import mo_bang_luat_choi
from may_khach.ket_noi_mang import HOST_MAC_DINH, LOAI_ECHO, PORT_MAC_DINH


class BangDangNhap(tk.Frame):
    def __init__(self, cha, ung_dung):
        super().__init__(cha, bg="#eef2f7")
        self.app = ung_dung
        self._tao_giao_dien()

    def _tao_giao_dien(self) -> None:
        the = tk.Frame(self, bg="white", bd=1, relief="solid", padx=28, pady=22)
        the.place(relx=0.5, rely=0.5, anchor="center", width=460)

        tk.Label(
            the, text="CARO MULTIPLAYER 19×19", font=("Segoe UI", 17, "bold"), bg="white", fg="#1b4965"
        ).pack(pady=(0, 4))
        tk.Label(
            the, text="TCP Socket Client – Server • Nhóm Tứ Quý", font=("Segoe UI", 9), bg="white", fg="#64748b"
        ).pack(pady=(0, 12))

        khung_sv = tk.LabelFrame(the, text="Kết nối Máy chủ TCP (4-byte Framing)", bg="white", padx=10, pady=8)
        khung_sv.pack(fill="x", pady=(0, 12))

        tk.Label(khung_sv, text="IP Server:", bg="white").grid(row=0, column=0, sticky="w")
        self.o_host = ttk.Entry(khung_sv, width=18)
        self.o_host.insert(0, HOST_MAC_DINH)
        self.o_host.grid(row=0, column=1, padx=6)

        tk.Label(khung_sv, text="Port:", bg="white").grid(row=0, column=2, sticky="w")
        self.o_port = ttk.Entry(khung_sv, width=7)
        self.o_port.insert(0, str(PORT_MAC_DINH))
        self.o_port.grid(row=0, column=3, padx=(4, 0))

        self.nhan_trang_thai = tk.Label(
            khung_sv, text="● Chưa kết nối", fg="#dc2626", bg="white", font=("Segoe UI", 9, "bold")
        )
        self.nhan_trang_thai.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(khung_sv, text="Test ECHO", command=self._bam_test_echo).grid(
            row=1, column=2, columnspan=2, sticky="e", pady=(6, 0)
        )

        tk.Label(the, text="Tên hiển thị (1 – 20 ký tự):", bg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.o_ten = ttk.Entry(the, font=("Segoe UI", 11))
        self.o_ten.pack(fill="x", pady=(4, 12))
        self.o_ten.bind("<Return>", lambda _e: self._bam_vao_sanh())

        ttk.Button(the, text="Vào Sảnh (Tạo phiên mới)", command=self._bam_vao_sanh).pack(fill="x", ipady=4, pady=3)
        self.nut_khoi_phuc = ttk.Button(
            the, text="Khôi phục phiên trước (khoa_phien)", command=self._bam_khoi_phuc
        )
        self.nut_khoi_phuc.pack(fill="x", ipady=3, pady=3)

        khung_phu = tk.Frame(the, bg="white")
        khung_phu.pack(fill="x", pady=(10, 0))
        ttk.Button(khung_phu, text="Xem Luật chơi", command=lambda: mo_bang_luat_choi(self)).pack(
            side="left", expand=True, fill="x", padx=(0, 4)
        )
        ttk.Button(khung_phu, text="Xem trước UI (Offline)", command=self._bam_demo_offline).pack(
            side="right", expand=True, fill="x", padx=(4, 0)
        )

        self.cap_nhat_nut_khoi_phuc()

    def cap_nhat_nut_khoi_phuc(self) -> None:
        self.nut_khoi_phuc.configure(state="normal" if self.app.mang.session_token else "disabled")

    def cap_nhat_trang_thai_ket_noi(self, da_ket_noi: bool, rtt_ms=None) -> None:
        if da_ket_noi:
            chuoi_rtt = f" (RTT: {rtt_ms} ms)" if rtt_ms is not None else ""
            self.nhan_trang_thai.configure(text=f"● Đã kết nối{chuoi_rtt}", fg="#16a34a")
        else:
            self.nhan_trang_thai.configure(text="● Mất kết nối", fg="#dc2626")

    def _lay_host_port(self):
        host = self.o_host.get().strip()
        try:
            port = int(self.o_port.get().strip())
            return host, port
        except ValueError:
            messagebox.showerror("Lỗi cổng", "Port phải là số nguyên (ví dụ 5000).")
            return None, None

    def _ket_noi_neu_can(self, bat_heartbeat: bool = True) -> bool:
        if self.app.mang.dang_ket_noi:
            return True
        host, port = self._lay_host_port()
        if not host:
            return False
        return self.app.mang.ket_noi(host, port, bat_heartbeat=bat_heartbeat)

    def _bam_test_echo(self) -> None:
        host, port = self._lay_host_port()
        if not host:
            return
        if self.app.mang.ket_noi(host, port, bat_heartbeat=False):
            self.app.mang.gui_goi_tin(LOAI_ECHO, {"message": "xin chao tu may_khach"})

    def _bam_vao_sanh(self) -> None:
        ten = self.o_ten.get().strip()
        if not (1 <= len(ten) <= 20):
            messagebox.showwarning("Tên không hợp lệ", "Tên hiển thị phải từ 1 đến 20 ký tự.")
            return
        if self._ket_noi_neu_can():
            self.app.gui_dang_nhap(ten)

    def _bam_khoi_phuc(self) -> None:
        if self._ket_noi_neu_can():
            self.app.gui_khoi_phuc_phien()

    def _bam_demo_offline(self) -> None:
        ten = self.o_ten.get().strip() or "Trần Hồng Công"
        self.app.bat_che_do_demo(ten)