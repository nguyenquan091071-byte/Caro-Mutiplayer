# may_khach/giao_dien/giao_dien_chung.py
# Bảng màu, font chữ và cấu hình ttk.Style thống nhất cho toàn bộ giao diện Máy khách.

import tkinter as tk
from tkinter import ttk
from typing import Optional, Tuple

MAU = {
    "nen": "#f1f5f9",
    "nen_toi": "#0f172a",
    "thanh_tren": "#1e293b",
    "the": "#ffffff",
    "vien": "#cbd5e1",
    "chu_chinh": "#0f172a",
    "chu_phu": "#475569",
    "chu_mo": "#64748b",
    "chinh": "#2563eb",
    "chinh_hover": "#1d4ed8",
    "xanh_la": "#059669",
    "xanh_la_hover": "#047857",
    "do": "#dc2626",
    "do_hover": "#b91c1c",
    "vang": "#d97706",
    "x_mau": "#dc2626",
    "o_mau": "#2563eb",
    "ban_co": "#f3d9a4",
    "ban_co_vien": "#78350f",
    "ban_co_luoi": "#92400e",
}


def cau_hinh_theme(root: tk.Misc) -> None:
    """Áp dụng theme 'clam' và các style nút, bảng, tab hiện đại."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", font=("Segoe UI", 10), background=MAU["nen"], foreground=MAU["chu_chinh"])
    style.configure("TFrame", background=MAU["nen"])
    style.configure("Card.TFrame", background=MAU["the"])
    style.configure("TLabel", background=MAU["the"], foreground=MAU["chu_chinh"], font=("Segoe UI", 10))
    style.configure("TEntry", padding=5, fieldbackground="#ffffff")
    style.configure("TCombobox", padding=4)
    style.configure("TRadiobutton", background=MAU["the"], font=("Segoe UI", 9))

    # Nút mặc định (xám nhạt tinh tế)
    style.configure(
        "TButton",
        font=("Segoe UI", 9, "bold"),
        padding=(10, 6),
        background="#e2e8f0",
        foreground=MAU["chu_chinh"],
        borderwidth=0,
    )
    style.map("TButton", background=[("active", "#cbd5e1"), ("disabled", "#f1f5f9")], foreground=[("disabled", "#94a3b8")])

    # Nút chính (Xanh dương)
    style.configure("Primary.TButton", background=MAU["chinh"], foreground="#ffffff", font=("Segoe UI", 10, "bold"), padding=(12, 7))
    style.map("Primary.TButton", background=[("active", MAU["chinh_hover"]), ("disabled", "#93c5fd")], foreground=[("disabled", "#eff6ff")])

    # Nút thành công (Xanh lá)
    style.configure("Success.TButton", background=MAU["xanh_la"], foreground="#ffffff", font=("Segoe UI", 10, "bold"), padding=(12, 7))
    style.map("Success.TButton", background=[("active", MAU["xanh_la_hover"]), ("disabled", "#a7f3d0")], foreground=[("disabled", "#ecfdf5")])

    # Nút cảnh báo / thoát (Đỏ)
    style.configure("Danger.TButton", background=MAU["do"], foreground="#ffffff", font=("Segoe UI", 9, "bold"), padding=(10, 6))
    style.map("Danger.TButton", background=[("active", MAU["do_hover"]), ("disabled", "#fca5a5")], foreground=[("disabled", "#fef2f2")])

    # Nút phụ trên thanh tối
    style.configure("Header.TButton", background="#334155", foreground="#f8fafc", font=("Segoe UI", 9, "bold"), padding=(10, 5))
    style.map("Header.TButton", background=[("active", "#475569")])

    # Notebook (Tab)
    style.configure("TNotebook", background=MAU["the"], borderwidth=0)
    style.configure("TNotebook.Tab", font=("Segoe UI", 9, "bold"), padding=(14, 6), background="#e2e8f0", foreground=MAU["chu_phu"])
    style.map("TNotebook.Tab", background=[("selected", MAU["chinh"])], foreground=[("selected", "#ffffff")])

    # Treeview (Bảng dữ liệu)
    style.configure(
        "Treeview",
        background="#ffffff",
        fieldbackground="#ffffff",
        foreground=MAU["chu_chinh"],
        rowheight=28,
        font=("Segoe UI", 9),
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        background=MAU["thanh_tren"],
        foreground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        padding=(8, 6),
        borderwidth=0,
    )
    style.map("Treeview.Heading", background=[("active", "#334155")])
    style.map("Treeview", background=[("selected", "#dbeafe")], foreground=[("selected", "#1e3a8a")])


def tao_the(
    cha: tk.Misc,
    tieu_de: Optional[str] = None,
    padx: int = 14,
    pady: int = 12,
) -> Tuple[tk.Frame, tk.Frame]:
    """Tạo thẻ phẳng nền trắng có viền mảnh, trả về (khung_ngoai, khung_noi_dung)."""
    ngoai = tk.Frame(cha, bg=MAU["the"], highlightbackground=MAU["vien"], highlightthickness=1)
    if tieu_de:
        dau = tk.Frame(ngoai, bg="#f8fafc", padx=padx, pady=7)
        dau.pack(fill="x")
        tk.Label(
            dau, text=tieu_de, bg="#f8fafc", fg=MAU["chu_chinh"], font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")
        tk.Frame(ngoai, bg="#e2e8f0", height=1).pack(fill="x")
    noi_dung = tk.Frame(ngoai, bg=MAU["the"], padx=padx, pady=pady)
    noi_dung.pack(fill="both", expand=True)
    return ngoai, noi_dung
