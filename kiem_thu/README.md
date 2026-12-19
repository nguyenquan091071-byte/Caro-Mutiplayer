# TCP Echo

## Chay bo kiem thu toan dien

```powershell
python -m unittest kiem_thu.test_toan_bo_app -v
python -m unittest discover -v
```

`test_toan_bo_app.py` phu cac linh vuc: framing TCP, validation va bao mat goi tin,
idempotency, rate limit, dang ky/dang nhap/khoi phuc phien, phong choi, hang doi,
chat, khan gia, bot, nuoc di, 4 huong thang va dong ho.

Terminal 1: `python -m kiem_thu.server_echo`

Terminal 2: `python -m kiem_thu.client_echo --message "goi tin thu nghiem"`
