# 4 byte framing

TCP la luong byte, khong co ranh gioi goi tin. Frame co dang `[4 byte unsigned Big Endian do dai JSON UTF-8] + [payload]`. `receive_message()` doc du 4 byte header va lap `recv()` den khi du payload, nen xu ly duoc cat/dinh goi va ngat ket noi.
