# may_khach/giao_dien/bang_dang_nhap.py
# Đăng nhập tài khoản, Đăng ký tài khoản mới, Chơi nhanh (N01.1),
# Trạng thái kết nối (N01.2), Luật chơi (N01.3), Khôi phục phiên (N01.5) + Test ECHO.

import re
import tkinter as tk
from tkinter import messagebox, ttk

from may_khach.giao_dien.bang_luat_choi import mo_bang_luat_choi
from may_khach.giao_dien.giao_dien_chung import MAU
from may_khach.ket_noi_mang import HOST_MAC_DINH, LOAI_ECHO, PORT_MAC_DINH


class BangDangNhap(tk.Frame):
    def __init__(self, cha, ung_dung):
        super().__init__(cha, bg=MAU["nen_toi"])
        self.app = ung_dung
        self._tao_giao_dien()

    def _tao_giao_dien(self) -> None:
        the = tk.Frame(self, bg=MAU["the"], highlightbackground="#334155", highlightthickness=1)
        the.place(relx=0.5, rely=0.5, anchor="center", width=500)

        # Dải nhấn phía trên thẻ
        tk.Frame(the, bg=MAU["chinh"], height=5).pack(fill="x")

        noi_dung = tk.Frame(the, bg=MAU["the"], padx=28, pady=22)
        noi_dung.pack(fill="both", expand=True)

        tk.Label(
            noi_dung,
            text="♟ CARO MULTIPLAYER 19×19",
            font=("Segoe UI", 18, "bold"),
            bg=MAU["the"],
            fg=MAU["nen_toi"],
        ).pack(pady=(0, 2))
        tk.Label(
            noi_dung,
            text="TCP Socket Client – Server • Nhóm Tứ Quý",
            font=("Segoe UI", 9),
            bg=MAU["the"],
            fg=MAU["chu_mo"],
        ).pack(pady=(0, 14))

        # Khung kết nối Server gọn đẹp
        khung_sv = tk.Frame(noi_dung, bg="#f8fafc", highlightbackground="#e2e8f0", highlightthickness=1, padx=12, pady=10)
        khung_sv.pack(fill="x", pady=(0, 14))

        hang_ip = tk.Frame(khung_sv, bg="#f8fafc")
        hang_ip.pack(fill="x")
        tk.Label(hang_ip, text="IP Server:", bg="#f8fafc", fg=MAU["chu_phu"], font=("Segoe UI", 9, "bold")).pack(side="left")
        self.o_host = ttk.Entry(hang_ip, width=18)
        self.o_host.insert(0, HOST_MAC_DINH)
        self.o_host.pack(side="left", padx=(6, 12))

        tk.Label(hang_ip, text="Port:", bg="#f8fafc", fg=MAU["chu_phu"], font=("Segoe UI", 9, "bold")).pack(side="left")
        self.o_port = ttk.Entry(hang_ip, width=7)
        self.o_port.insert(0, str(PORT_MAC_DINH))
        self.o_port.pack(side="left", padx=(6, 0))

        hang_tt = tk.Frame(khung_sv, bg="#f8fafc")
        hang_tt.pack(fill="x", pady=(8, 0))
        self.nhan_trang_thai = tk.Label(
            hang_tt, text="● Chưa kết nối", fg=MAU["do"], bg="#f8fafc", font=("Segoe UI", 9, "bold")
        )
        self.nhan_trang_thai.pack(side="left")
        ttk.Button(hang_tt, text="Test ECHO", command=self._bam_test_echo).pack(side="right")

        # Tabs: Đăng nhập | Đăng ký | Chơi nhanh
        so_tab = ttk.Notebook(noi_dung)
        so_tab.pack(fill="x", pady=(0, 10))

        # --- Tab 1: Đăng nhập ---
        tab_dn = tk.Frame(so_tab, bg=MAU["the"], padx=14, pady=12)
        so_tab.add(tab_dn, text="  Đăng nhập  ")

        tk.Label(tab_dn, text="Tên đăng nhập", bg=MAU["the"], fg=MAU["chu_phu"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.o_dn_user = ttk.Entry(tab_dn, font=("Segoe UI", 10))
        self.o_dn_user.pack(fill="x", pady=(3, 10))

        tk.Label(tab_dn, text="Mật khẩu", bg=MAU["the"], fg=MAU["chu_phu"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.o_dn_pass = ttk.Entry(tab_dn, font=("Segoe UI", 10), show="*")
        self.o_dn_pass.pack(fill="x", pady=(3, 12))
        self.o_dn_pass.bind("<Return>", lambda _e: self._bam_dang_nhap_tk())

        ttk.Button(tab_dn, text="Đăng nhập & Vào Sảnh", style="Primary.TButton", command=self._bam_dang_nhap_tk).pack(fill="x")

        # --- Tab 2: Đăng ký ---
        tab_dk = tk.Frame(so_tab, bg=MAU["the"], padx=14, pady=10)
        so_tab.add(tab_dk, text="  Đăng ký  ")

        tk.Label(tab_dk, text="Tên đăng nhập (3–30 ký tự, không dấu/khoảng trắng)", bg=MAU["the"], fg=MAU["chu_phu"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.o_dk_user = ttk.Entry(tab_dk, font=("Segoe UI", 10))
        self.o_dk_user.pack(fill="x", pady=(2, 7))

        tk.Label(tab_dk, text="Tên hiển thị trong game (1–20 ký tự)", bg=MAU["the"], fg=MAU["chu_phu"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.o_dk_ten = ttk.Entry(tab_dk, font=("Segoe UI", 10))
        self.o_dk_ten.pack(fill="x", pady=(2, 7))

        tk.Label(tab_dk, text="Mật khẩu (tối thiểu 6 ký tự)", bg=MAU["the"], fg=MAU["chu_phu"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.o_dk_pass = ttk.Entry(tab_dk, font=("Segoe UI", 10), show="*")
        self.o_dk_pass.pack(fill="x", pady=(2, 7))

        tk.Label(tab_dk, text="Nhập lại mật khẩu", bg=MAU["the"], fg=MAU["chu_phu"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.o_dk_repass = ttk.Entry(tab_dk, font=("Segoe UI", 10), show="*")
        self.o_dk_repass.pack(fill="x", pady=(2, 10))
        self.o_dk_repass.bind("<Return>", lambda _e: self._bam_dang_ky())

        ttk.Button(tab_dk, text="Tạo tài khoản & Vào Sảnh", style="Success.TButton", command=self._bam_dang_ky).pack(fill="x")

        # --- Tab 3: Chơi nhanh (không cần mật khẩu) ---
        tab_nhanh = tk.Frame(so_tab, bg=MAU["the"], padx=14, pady=12)
        so_tab.add(tab_nhanh, text="  Chơi nhanh  ")

        tk.Label(tab_nhanh, text="Tên hiển thị (1–20 ký tự)", bg=MAU["the"], fg=MAU["chu_phu"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.o_ten = ttk.Entry(tab_nhanh, font=("Segoe UI", 10))
        self.o_ten.pack(fill="x", pady=(4, 12))
        self.o_ten.bind("<Return>", lambda _e: self._bam_vao_sanh())

        ttk.Button(tab_nhanh, text="Vào Sảnh (Tạo phiên nhanh)", style="Primary.TButton", command=self._bam_vao_sanh).pack(fill="x")

        self.nut_khoi_phuc = ttk.Button(
            noi_dung, text="↺ Khôi phục phiên trước (khoa_phien)", command=self._bam_khoi_phuc
        )
        self.nut_khoi_phuc.pack(fill="x", pady=(2, 8))

        khung_phu = tk.Frame(noi_dung, bg=MAU["the"])
        khung_phu.pack(fill="x")
        ttk.Button(khung_phu, text="📖 Xem Luật chơi", command=lambda: mo_bang_luat_choi(self)).pack(
            side="left", expand=True, fill="x", padx=(0, 4)
        )
        ttk.Button(khung_phu, text="👁 Xem trước UI (Offline)", command=self._bam_demo_offline).pack(
            side="right", expand=True, fill="x", padx=(4, 0)
        )

        self.cap_nhat_nut_khoi_phuc()

    def cap_nhat_nut_khoi_phuc(self) -> None:
        self.nut_khoi_phuc.configure(state="normal" if self.app.mang.session_token else "disabled")

    def cap_nhat_trang_thai_ket_noi(self, da_ket_noi: bool, rtt_ms=None) -> None:
        if da_ket_noi:
            chuoi_rtt = f" (RTT: {rtt_ms} ms)" if rtt_ms is not None else ""
            self.nhan_trang_thai.configure(text=f"● Đã kết nối{chuoi_rtt}", fg=MAU["xanh_la"])
        else:
            self.nhan_trang_thai.configure(text="● Mất kết nối", fg=MAU["do"])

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

    def _bam_dang_nhap_tk(self) -> None:
        user = self.o_dn_user.get().strip()
        pw = self.o_dn_pass.get()
        if not user or not pw:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.")
            return
        if self._ket_noi_neu_can():
            self.app.gui_dang_nhap_tai_khoan(user, pw)

    def _bam_dang_ky(self) -> None:
        user = self.o_dk_user.get().strip()
        ten = self.o_dk_ten.get().strip() or user[:20]
        pw = self.o_dk_pass.get()
        repw = self.o_dk_repass.get()
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", user):
            messagebox.showwarning(
                "Tên đăng nhập không hợp lệ",
                "Tên đăng nhập phải dài 3–30 ký tự, chỉ gồm chữ cái, số và '_', '.', '-'.",
            )
            return
        if not (1 <= len(ten) <= 20):
            messagebox.showwarning("Tên không hợp lệ", "Tên hiển thị phải từ 1 đến 20 ký tự.")
            return
        if len(pw) < 6:
            messagebox.showwarning("Mật khẩu yếu", "Mật khẩu phải có tối thiểu 6 ký tự.")
            return
        if pw != repw:
            messagebox.showwarning("Mật khẩu không khớp", "Mật khẩu nhập lại không khớp.")
            return
        if self._ket_noi_neu_can():
            self.app.gui_dang_ky(user, pw, ten)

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
        ten = self.o_ten.get().strip() or self.o_dn_user.get().strip() or "Trần Hồng Công"
        self.app.bat_che_do_demo(ten)
