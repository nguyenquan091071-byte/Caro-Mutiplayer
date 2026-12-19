"""Giao diện giám sát Máy chủ TCP Caro Multiplayer (Tkinter).

Ghi nhận toàn bộ hoạt động Client gửi về Server, lỗi phát sinh/báo lỗi về Server,
và trạng thái kết nối/phòng/trận theo thời gian thực.

Chạy:
    python -m may_chu.giao_dien_may_chu
    python -m may_chu.khoi_chay_may_chu --gui
"""

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, Optional

from dung_chung.hang_so import HOST_MAC_DINH, PORT_MAC_DINH
from may_chu.khoi_chay_may_chu import MayChuCaro


class GiaoDienMayChu:
    def __init__(
        self,
        host: str = HOST_MAC_DINH,
        port: int = PORT_MAC_DINH,
        in_memory: bool = True,
    ) -> None:
        self.root = tk.Tk()
        self.root.title("Máy chủ Caro Multiplayer 19×19 - Bảng điều khiển & Giám sát")
        self.root.geometry("1040x680")
        self.root.minsize(920, 580)
        self.root.configure(bg="#f1f5f9")

        self.hang_doi: queue.Queue = queue.Queue()
        self.may_chu: Optional[MayChuCaro] = None
        self.luong_sv: Optional[threading.Thread] = None
        self.tong_goi_tin = 0
        self.tong_loi = 0

        self._cau_hinh_style()
        self._tao_giao_dien(host, port, in_memory)

        self.root.protocol("WM_DELETE_WINDOW", self._khi_dong)
        self.root.after(100, self._xu_ly_hang_doi)
        self.root.after(1000, self._cap_nhat_thong_ke)

    def _cau_hinh_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", font=("Segoe UI", 9), background="#f1f5f9")
        style.configure("TButton", font=("Segoe UI", 9, "bold"), padding=(10, 5))
        style.configure("Start.TButton", background="#059669", foreground="#ffffff")
        style.map("Start.TButton", background=[("active", "#047857"), ("disabled", "#a7f3d0")])
        style.configure("Stop.TButton", background="#dc2626", foreground="#ffffff")
        style.map("Stop.TButton", background=[("active", "#b91c1c"), ("disabled", "#fca5a5")])
        style.configure("Treeview", rowheight=26, font=("Segoe UI", 9), background="#ffffff", fieldbackground="#ffffff")
        style.configure("Treeview.Heading", background="#1e293b", foreground="#ffffff", font=("Segoe UI", 9, "bold"), padding=(6, 5))
        style.configure("TNotebook.Tab", font=("Segoe UI", 9, "bold"), padding=(12, 6))

    def _tao_giao_dien(self, host: str, port: int, in_memory: bool) -> None:
        # 1. Thanh điều khiển trên cùng
        thanh_tren = tk.Frame(self.root, bg="#0f172a", padx=16, pady=12)
        thanh_tren.pack(fill="x")

        tk.Label(
            thanh_tren,
            text="🖥 SERVER CARO MULTIPLAYER",
            fg="#f8fafc",
            bg="#0f172a",
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left", padx=(0, 16))

        tk.Label(thanh_tren, text="Host:", fg="#cbd5e1", bg="#0f172a").pack(side="left")
        self.o_host = ttk.Entry(thanh_tren, width=14)
        self.o_host.insert(0, host)
        self.o_host.pack(side="left", padx=(4, 10))

        tk.Label(thanh_tren, text="Port:", fg="#cbd5e1", bg="#0f172a").pack(side="left")
        self.o_port = ttk.Entry(thanh_tren, width=7)
        self.o_port.insert(0, str(port))
        self.o_port.pack(side="left", padx=(4, 10))

        self.bien_ram = tk.BooleanVar(value=in_memory)
        tk.Checkbutton(
            thanh_tren,
            text="RAM nội bộ",
            variable=self.bien_ram,
            bg="#0f172a",
            fg="#e2e8f0",
            selectcolor="#1e293b",
            activebackground="#0f172a",
            activeforeground="#ffffff",
        ).pack(side="left", padx=(0, 12))

        self.nut_bat = ttk.Button(thanh_tren, text="▶ Khởi động", style="Start.TButton", command=self.bat_server)
        self.nut_bat.pack(side="left", padx=4)

        self.nut_dung = ttk.Button(
            thanh_tren, text="⏹ Dừng", style="Stop.TButton", command=self.dung_server, state="disabled"
        )
        self.nut_dung.pack(side="left", padx=4)

        self.nhan_trang_thai = tk.Label(
            thanh_tren,
            text="● Đã dừng",
            fg="#fca5a5",
            bg="#1e293b",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        )
        self.nhan_trang_thai.pack(side="right")

        # 2. Thanh thẻ thống kê
        thanh_tk = tk.Frame(self.root, bg="#f1f5f9", padx=16, pady=10)
        thanh_tk.pack(fill="x")

        self.nhan_kn = self._tao_o_thong_ke(thanh_tk, "Kết nối", "0", "#2563eb")
        self.nhan_phong = self._tao_o_thong_ke(thanh_tk, "Phòng chờ", "0", "#059669")
        self.nhan_tran = self._tao_o_thong_ke(thanh_tk, "Trận đang đấu", "0", "#d97706")
        self.nhan_goi = self._tao_o_thong_ke(thanh_tk, "Gói tin nhận", "0", "#475569")
        self.nhan_loi = self._tao_o_thong_ke(thanh_tk, "Lỗi ghi nhận", "0", "#dc2626")

        # 3. Thanh công cụ lọc log
        thanh_loc = tk.Frame(self.root, bg="#f1f5f9", padx=16)
        thanh_loc.pack(fill="x", pady=(0, 6))
        self.bien_hien_ping = tk.BooleanVar(value=False)
        tk.Checkbutton(
            thanh_loc,
            text="Hiển thị gói tin PING (Heartbeat)",
            variable=self.bien_hien_ping,
            bg="#f1f5f9",
        ).pack(side="left")
        ttk.Button(thanh_loc, text="🗑 Xóa nhật ký", command=self._xoa_log).pack(side="right")

        # 4. Notebook 3 tab: Hoạt động Client | Nhật ký Lỗi | Trạng thái Phòng & Trận
        so_tab = ttk.Notebook(self.root)
        so_tab.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        # Tab 1: Hoạt động
        tab_hd = tk.Frame(so_tab, bg="#ffffff")
        so_tab.add(tab_hd, text="  📋 Hoạt động Client  ")
        self.bang_hd = ttk.Treeview(
            tab_hd,
            columns=("thoi_gian", "nguon", "loai", "trang_thai", "chi_tiet"),
            show="headings",
        )
        for ma, ten, rong in [
            ("thoi_gian", "Thời gian", 80),
            ("nguon", "Client / Người chơi", 200),
            ("loai", "Sự kiện", 170),
            ("trang_thai", "Trạng thái", 95),
            ("chi_tiet", "Chi tiết gói tin", 430),
        ]:
            self.bang_hd.heading(ma, text=ten)
            self.bang_hd.column(ma, width=rong, anchor="center" if ma in ("thoi_gian", "trang_thai") else "w")
        self.bang_hd.tag_configure("ERROR", background="#fee2e2", foreground="#991b1b")
        self.bang_hd.tag_configure("INFO", background="#ffffff", foreground="#0f172a")
        cuon_hd = ttk.Scrollbar(tab_hd, orient="vertical", command=self.bang_hd.yview)
        self.bang_hd.configure(yscrollcommand=cuon_hd.set)
        self.bang_hd.pack(side="left", fill="both", expand=True)
        cuon_hd.pack(side="right", fill="y")

        # Tab 2: Nhật ký lỗi
        tab_loi = tk.Frame(so_tab, bg="#ffffff")
        so_tab.add(tab_loi, text="  ⚠ Nhật ký Lỗi  ")
        self.bang_loi = ttk.Treeview(
            tab_loi,
            columns=("thoi_gian", "nguon", "ma_loi", "loai", "chi_tiet"),
            show="headings",
        )
        for ma, ten, rong in [
            ("thoi_gian", "Thời gian", 80),
            ("nguon", "Nguồn", 190),
            ("ma_loi", "Mã lỗi", 160),
            ("loai", "Sự kiện", 150),
            ("chi_tiet", "Thông điệp lỗi", 395),
        ]:
            self.bang_loi.heading(ma, text=ten)
            self.bang_loi.column(ma, width=rong, anchor="center" if ma == "thoi_gian" else "w")
        self.bang_loi.tag_configure("ERROR", background="#fef2f2", foreground="#991b1b")
        cuon_loi = ttk.Scrollbar(tab_loi, orient="vertical", command=self.bang_loi.yview)
        self.bang_loi.configure(yscrollcommand=cuon_loi.set)
        self.bang_loi.pack(side="left", fill="both", expand=True)
        cuon_loi.pack(side="right", fill="y")

        # Tab 3: Phòng & Trận
        tab_tt = tk.Frame(so_tab, bg="#ffffff", padx=10, pady=10)
        so_tab.add(tab_tt, text="  🌐 Phòng & Trận đang chạy  ")
        self.bang_tt = ttk.Treeview(
            tab_tt,
            columns=("loai", "ma", "chi_tiet", "trang_thai"),
            show="headings",
        )
        for ma, ten, rong in [
            ("loai", "Loại", 100),
            ("ma", "Mã phòng / trận", 180),
            ("chi_tiet", "Thông tin", 360),
            ("trang_thai", "Trạng thái", 160),
        ]:
            self.bang_tt.heading(ma, text=ten)
            self.bang_tt.column(ma, width=rong, anchor="center" if ma in ("loai", "trang_thai") else "w")
        self.bang_tt.pack(fill="both", expand=True)

    def _tao_o_thong_ke(self, cha: tk.Misc, nhan: str, gia_tri: str, mau: str) -> tk.Label:
        the = tk.Frame(cha, bg="#ffffff", highlightbackground="#cbd5e1", highlightthickness=1, padx=14, pady=8)
        the.pack(side="left", fill="x", expand=True, padx=4)
        tk.Label(the, text=nhan, bg="#ffffff", fg="#64748b", font=("Segoe UI", 8, "bold")).pack(anchor="w")
        lbl = tk.Label(the, text=gia_tri, bg="#ffffff", fg=mau, font=("Segoe UI", 14, "bold"))
        lbl.pack(anchor="w")
        return lbl

    def bat_server(self) -> None:
        if self.may_chu is not None:
            return
        host = self.o_host.get().strip() or HOST_MAC_DINH
        try:
            port = int(self.o_port.get().strip())
        except ValueError:
            messagebox.showerror("Lỗi cổng", "Port phải là số nguyên.")
            return

        in_mem = True if self.bien_ram.get() else None
        self.may_chu = MayChuCaro(
            host=host,
            port=port,
            in_memory=in_mem,
            on_su_kien=self.hang_doi.put,
        )
        self.luong_sv = threading.Thread(target=self._chay_nen, daemon=True)
        self.luong_sv.start()

        self.nut_bat.configure(state="disabled")
        self.nut_dung.configure(state="normal")
        che_do = "RAM" if self.may_chu.csdl.dung_mysql is False else "MySQL"
        self.nhan_trang_thai.configure(text=f"● Đang chạy ({host}:{port} | {che_do})", fg="#4ade80")

    def _chay_nen(self) -> None:
        try:
            if self.may_chu:
                self.may_chu.khoi_chay()
        except Exception as loi:
            self.hang_doi.put(
                {
                    "thoi_gian": "--:--:--",
                    "muc_do": "ERROR",
                    "nguon": "SERVER",
                    "loai": "SERVER_ERROR",
                    "trang_thai": "ERROR",
                    "chi_tiet": str(loi),
                    "ma_loi": "BIND_FAILED",
                }
            )

    def dung_server(self) -> None:
        if self.may_chu:
            self.may_chu.dung()
            self.may_chu = None
        self.nut_bat.configure(state="normal")
        self.nut_dung.configure(state="disabled")
        self.nhan_trang_thai.configure(text="● Đã dừng", fg="#fca5a5")

    def _xu_ly_hang_doi(self) -> None:
        try:
            while True:
                ev = self.hang_doi.get_nowait()
                self._ghi_su_kien_ui(ev)
        except queue.Empty:
            pass
        self.root.after(100, self._xu_ly_hang_doi)

    def _ghi_su_kien_ui(self, ev: Dict[str, Any]) -> None:
        loai = ev.get("loai", "")
        muc_do = ev.get("muc_do", "INFO")
        trang_thai = ev.get("trang_thai", "")

        if trang_thai == "RECEIVED":
            self.tong_goi_tin += 1
            self.nhan_goi.configure(text=str(self.tong_goi_tin))

        if loai == "PING" and not self.bien_hien_ping.get():
            return

        tag = "ERROR" if muc_do == "ERROR" else "INFO"
        self.bang_hd.insert(
            "",
            "end",
            values=(ev.get("thoi_gian", ""), ev.get("nguon", ""), loai, trang_thai, ev.get("chi_tiet", "")),
            tags=(tag,),
        )
        # Giới hạn 500 dòng tránh tốn RAM
        children = self.bang_hd.get_children()
        if len(children) > 500:
            self.bang_hd.delete(children[0])
        self.bang_hd.yview_moveto(1.0)

        if muc_do == "ERROR":
            self.tong_loi += 1
            self.nhan_loi.configure(text=str(self.tong_loi))
            self.bang_loi.insert(
                "",
                "end",
                values=(
                    ev.get("thoi_gian", ""),
                    ev.get("nguon", ""),
                    ev.get("ma_loi", "ERROR"),
                    loai,
                    ev.get("chi_tiet", ""),
                ),
                tags=("ERROR",),
            )
            self.bang_loi.yview_moveto(1.0)

    def _cap_nhat_thong_ke(self) -> None:
        if self.may_chu:
            tk_sv = self.may_chu.lay_thong_ke()
            self.nhan_kn.configure(text=str(tk_sv["so_ket_noi"]))
            self.nhan_phong.configure(text=str(tk_sv["so_phong"]))
            self.nhan_tran.configure(text=str(tk_sv["so_tran"]))

            for muc in self.bang_tt.get_children():
                self.bang_tt.delete(muc)
            for p in tk_sv["ds_phong"]:
                self.bang_tt.insert(
                    "", "end", values=("Phòng", p["ma_phong"], f"{p['so_nguoi']}/2 người", p["trang_thai"])
                )
            for t in tk_sv["ds_tran"]:
                self.bang_tt.insert(
                    "",
                    "end",
                    values=("Trận đấu", t["ma_tran"], f"Chế độ: {t['che_do']} | Nước: {t['phien_ban']}", t["trang_thai"]),
                )
        self.root.after(1000, self._cap_nhat_thong_ke)

    def _xoa_log(self) -> None:
        for tv in (self.bang_hd, self.bang_loi):
            for muc in tv.get_children():
                tv.delete(muc)

    def _khi_dong(self) -> None:
        self.dung_server()
        self.root.destroy()

    def chay(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    GiaoDienMayChu().chay()
