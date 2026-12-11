# TCP Echo

Terminal 1: `python -m kiem_thu.server_echo`

Terminal 2: `python -m kiem_thu.client_echo --message "goi tin thu nghiem"`

# Kiem thu Giai doan 4

Chay tai thu muc goc cua repository:

```powershell
python -m unittest discover -v
python -m compileall -q dung_chung may_chu may_khach kiem_thu
```

Bo test Giai doan 4 kiem tra:

- khoi phuc phien trong 60 giay va xu ly het han;
- luu nuoc di, dung luot va dong bo snapshot cho khan gia;
- tinh rank/XP idempotent, khong tinh lai cung mot tran;
- giai dau 8 nguoi chia bang A/B;
- TCP server/client truyen request qua 4-byte framing.

## Chay kiem thu MySQL

Khong ghi mat khau vao source code. Sao chep `.env.example` thanh `.env`, dien
`MYSQL_PASSWORD` tren may ca nhan, sau do cai phu thuoc:

```powershell
python -m pip install -r requirements.txt
```

Nap schema theo tai lieu trong `co_so_du_lieu/README.md`. Khong chay lenh
xoa database tren database co du lieu that.
