@"
# HỆ THỐNG GAME CỜ CARO MULTIPLAYER (MÔ HÌNH LẬP TRÌNH MẠNG)

> **Đồ án môn học:** Phân tích Thiết kế Hệ thống & Lập trình mạng  
> **Trường:** Đại học Kiến trúc Đà Nẵng – Khoa Công nghệ Thông tin (Lớp 23CT1)  
> **Giảng viên hướng dẫn:** TS. Đặng Hùng Vĩ  
> **Nhóm thực hiện:** Nhóm Tứ Quý

---

## 1. Giới thiệu tổng quan
**Caro Multiplayer** là nền tảng chơi cờ Caro trực tuyến (bàn cờ 19×19, luật 5 quân liên tiếp) được xây dựng theo kiến trúc **Client – Server (TCP Socket thuần + Đa luồng)** bằng ngôn ngữ **Python** và lưu trữ dữ liệu trên **MySQL**.

### Các tính năng chính:
* **Quản lý phiên & Khôi phục kết nối (`MOD-01`, `MOD-04`):** Đăng nhập nhanh bằng tên hiển thị (1–20 ký tự), cấp UUID, băm khóa phiên; tự động tạm dừng trận đấu và mở cửa sổ **60 giây** để khôi phục phiên nếu mất kết nối đột ngột.
* **Sảnh chờ, Phòng chơi & Ghép trận (`MOD-02`):** Tạo/vào phòng bằng mã riêng; hàng đợi ghép trận tự động theo nguyên tắc **FIFO** cho chế độ Đấu thường và Đấu xếp hạng (chênh lệch tối đa 1 bậc).
* **Thi đấu thời gian thực & 3 đồng hồ (`MOD-03`):** Bàn cờ 19×19 xử lý trên RAM của Server, vận hành 3 đồng hồ đếm ngược, trò chuyện trực tiếp trong trận và chế độ **Chơi với máy (Bot 3 cấp độ khó)**.
* **Xếp hạng, Kinh nghiệm & Giải đấu (`MOD-05`, `MOD-06`):** Hệ thống bậc xếp hạng từ **E đến A**, cấp độ từ **1 đến 10**; tổ chức giải đấu **8 người cùng hạng** (cấp 5+) chia 2 bảng A/B đấu vòng tròn và loại trực tiếp.
* **Khán giả & Bảo mật gói tin (`MOD-07`, `BM`):** Xem trực tiếp trận đấu qua mã xem (chỉ đọc); kiểm tra phiên bản bàn cờ, chống gửi trùng gói tin qua ``request_id`` và giới hạn tốc độ (Rate Limit: 1 nước đi/2,5 giây; 1 tin nhắn/5 giây).

---

## 2. Công nghệ & Kiến trúc mạng
* **Ngôn ngữ lập trình:** Python 3.10+
* **Giao thức mạng:** TCP Socket (``socket.AF_INET``, ``socket.SOCK_STREAM``) + Đa luồng (``threading``, ``queue.Queue``).
* **Kỹ thuật đóng gói (Framing):** *Length-Prefixed Framing* (``[4 bytes độ dài gói tin] + [Chuỗi JSON UTF-8]``) nhằm chống hiện tượng dính gói/cắt gói trên luồng TCP.
* **Giao diện người dùng (Client):** Python Tkinter (vẽ bàn cờ 19×19 bằng ``Canvas``).
* **Cơ sở dữ liệu:** MySQL (24 bảng, 4 view, 2 trigger) kết nối qua ``mysql-connector-python``.

---

## 3. Cấu trúc thư mục dự án
````text
Caro-Mutiplayer/
├── co_so_du_lieu/
│   └── caro_schema_mysql.sql       # Script khởi tạo 23 bảng, 4 view, 2 trigger MySQL
├── dung_chung/                     # Thư viện dùng chung cho Máy chủ và Máy khách
│   ├── __init__.py
│   ├── giao_thuc.py                # Đóng gói/giải mã gói tin TCP (4-byte header + JSON)
│   └── hang_so.py                  # Mã sự kiện, mã lỗi, tham số bàn cờ 19x19
├── may_chu/
│   ├── __init__.py
│   ├── khoi_chay_may_chu.py        # Mở cổng TCP Socket, chấp nhận kết nối & quản lý luồng
│   ├── ket_noi_csdl.py             # Connection Pool kết nối MySQL đa luồng
│   ├── quan_ly_phien.py            # MOD-01: Cấp UUID, băm khóa phiên, khôi phục phiên 60s
│   ├── sanh_va_ghep_tran.py        # MOD-02 & MOD-07: Phòng chơi, ghép trận FIFO, khán giả
│   ├── xu_ly_tran_dau.py           # MOD-03: Bàn cờ 19x19 trên RAM, 3 đồng hồ, Bot 3 cấp độ
│   ├── bao_mat_va_ket_noi.py       # MOD-04 & BM: Rate limit, chống trùng request_id, phạt
│   └── xep_hang_va_giai_dau.py     # MOD-05 & MOD-06: Tính Rank/XP, Giải đấu 8 người (A/B)
├── may_khach/
│   ├── __init__.py
│   ├── khoi_chay_may_khach.py      # Điểm khởi chạy ứng dụng Desktop Tkinter
│   ├── ket_noi_mang.py             # Luồng nền nhận gói tin từ Máy chủ & đo độ trễ RTT
│   └── giao_dien/                  # Các màn hình: Đăng nhập, Sảnh, Bàn cờ 19x19, Giải đấu
├── kiem_thu/
│   ├── gia_lap_tai.py              # Script giả lập nhiều TCP Client chạy bộ test T01–T22
│   └── tao_8_tai_khoan_giai.py     # Tạo 8 tài khoản thử nghiệm hạng E, cấp 5
├── .gitignore
├── requirements.txt
└── README.md

## Chay Giai doan 1

```powershell
python -m unittest discover -v
python -m kiem_thu.server_echo
python -m kiem_thu.client_echo --message "goi tin thu nghiem"
```

SQL nam tai `co_so_du_lieu/caro_schema_mysql.sql`; giao thuc va framing nam trong `dung_chung/`.

### Tài khoản và giải đấu thử nghiệm

- Đăng ký hoặc đăng nhập bằng tên đăng nhập và mật khẩu tại màn hình client. Mật khẩu được lưu bằng PBKDF2-HMAC-SHA256.
- Sau khi cấu hình MySQL trong `.env` và nạp schema, chạy `python -m kiem_thu.tao_8_tai_khoan_giai` để tạo 8 tài khoản hạng E, cấp 5. Mật khẩu ngẫu nhiên chỉ được in một lần; hãy lưu lại an toàn.
- Đăng nhập từng tài khoản và đăng ký giải hạng E trong client.
