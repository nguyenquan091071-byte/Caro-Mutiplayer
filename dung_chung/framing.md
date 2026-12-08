# 4 byte framing

Frame co dang `[4 byte unsigned Big Endian do dai JSON UTF-8] + [payload]`. `giao_thuc.py` doc du header va lap `recv()` den khi du payload, xu ly duoc cat goi, dinh goi va ngat ket noi.
