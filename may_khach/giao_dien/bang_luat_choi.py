# may_khach/giao_dien/bang_luat_choi.py
# Chức năng N01.3 (FR-03): Cửa sổ hiển thị Luật chơi 19x19, Rank, XP, Hình phạt & Giải đấu.

import tkinter as tk
from tkinter import ttk

from may_khach.giao_dien.giao_dien_chung import MAU

NOI_DUNG_LUAT_CHOI = """
1. LUẬT CHƠI CỜ CARO 19×19
• Bàn cờ kích thước 19×19 (tọa độ hàng 0–18, cột 0–18).
• Quân X luôn đi trước, hai người đánh luân phiên.
• Đủ 5 quân liên tiếp theo hàng ngang, dọc hoặc chéo là THẮNG (không xét chặn 2 đầu).
• Ván Đấu thường đầy 361 ô thì HÒA. Ván Đấu Rank và Đấu Giải không có Hòa (hết giờ tổng hoặc đầy bàn sẽ so tổng thời gian đã dùng, ai dùng ít hơn thắng).

2. CHẾ ĐỘ CHƠI & ĐỒNG HỒ (3 ĐỒNG HỒ)
• Đấu với Bot (N01.4): 3 cấp độ (Dễ / Trung bình / Khó), không tính Rank/XP, rời phòng không phạt.
• Đấu thường / Tạo phòng (N02, N03): Có phòng chờ, chọn quân X/O, chọn thời gian Tự do hoặc Tùy chỉnh (tối đa 15 phút), được Chơi lại (khi đối thủ đồng ý).
• Đấu Rank (N04): Ghép cùng bậc hoặc chênh tối đa 1 bậc, vào thẳng bàn cờ 7 phút, random X/O.

3. HỆ THỐNG RANK (E → A), XP (CẤP 1–10) & GIẢI ĐẤU 8 NGƯỜI
• Bậc Rank: E (0–249), D (≥250), C (≥500), B (≥750), A (≥1000).
• Giới hạn tối đa 3 ván tính Rank/XP mỗi cặp đấu trong 24 giờ.
• XP: Thắng +30 XP, Hòa +15 XP, Thua +10 XP. Đạt Cấp 5 (400 XP) mở khóa Đấu Giải 8 người (chia 2 bảng A/B, vòng tròn rồi Bán kết – Chung kết).

4. CHỐNG PHÁ GAME & TOÀN VẸN MẠNG (BM)
• Tốc độ gửi: Tối thiểu 2,5 giây/nước đi; tối đa 1 tin nhắn/5 giây (≤ 300 ký tự).
• Mất kết nối giữa trận: Tạm dừng và chờ tối đa 60 giây để khôi phục phiên.
• Rời phòng giữa trận với người: Xử thua ngay, cấm Rank 30 giây và phải chơi xong 1 trận Đấu thường.
"""


def mo_bang_luat_choi(cha: tk.Misc) -> None:
    cua_so = tk.Toplevel(cha)
    cua_so.title("Hướng dẫn & Luật chơi - Caro 19×19")
    cua_so.geometry("640x510")
    cua_so.resizable(False, False)
    cua_so.configure(bg=MAU["nen"])
    cua_so.transient(cha)
    cua_so.grab_set()

    thanh_tren = tk.Frame(cua_so, bg=MAU["nen_toi"], padx=16, pady=12)
    thanh_tren.pack(fill="x")
    tk.Label(
        thanh_tren,
        text="📖 HƯỚNG DẪN & LUẬT CHƠI CARO MULTIPLAYER",
        font=("Segoe UI", 12, "bold"),
        fg="#f8fafc",
        bg=MAU["nen_toi"],
    ).pack(anchor="w")

    khung_chu = tk.Frame(cua_so, bg=MAU["the"], highlightbackground=MAU["vien"], highlightthickness=1)
    khung_chu.pack(fill="both", expand=True, padx=16, pady=14)

    o_van_ban = tk.Text(
        khung_chu,
        wrap="word",
        font=("Segoe UI", 10),
        bg=MAU["the"],
        fg=MAU["chu_chinh"],
        relief="flat",
        padx=14,
        pady=12,
    )
    thanh_cuon = ttk.Scrollbar(khung_chu, command=o_van_ban.yview)
    o_van_ban.configure(yscrollcommand=thanh_cuon.set)

    o_van_ban.insert("1.0", NOI_DUNG_LUAT_CHOI.strip())
    o_van_ban.configure(state="disabled")

    o_van_ban.pack(side="left", fill="both", expand=True)
    thanh_cuon.pack(side="right", fill="y")

    ttk.Button(cua_so, text="Đã hiểu", style="Primary.TButton", command=cua_so.destroy).pack(pady=(0, 14))
