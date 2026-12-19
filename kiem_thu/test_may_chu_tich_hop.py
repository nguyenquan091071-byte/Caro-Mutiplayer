"""Kiểm thử tích hợp Máy chủ TCP (chế độ RAM): đăng nhập, Bot, đánh cờ,
chat, BXH, giải đấu, rate limit và idempotency request_id."""

import socket
import threading
import time
import uuid

from dung_chung.giao_thuc import receive_message, send_message
from may_chu.khoi_chay_may_chu import MayChuCaro

HOST = "127.0.0.1"


class ClientTest:
    def __init__(self, host: str = HOST, port: int = 0, timeout: float = 5.0) -> None:
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        self.token: str = ""
        self.ma_nguoi_choi: str = ""

    def gui(self, loai: str, data: dict = None, request_id: str = None) -> str:
        req = request_id or str(uuid.uuid4())
        goi = {"request_id": req, "type": loai, "data": data or {}}
        if self.token and loai not in ("DANG_NHAP", "ECHO"):
            goi["session_token"] = self.token
        send_message(self.sock, goi)
        return req

    def nhan(self, timeout: float = 5.0) -> dict:
        self.sock.settimeout(timeout)
        return receive_message(self.sock)

    def nhan_theo_loai(self, loai: str, timeout: float = 5.0) -> dict:
        """Đọc các gói tin cho tới khi gặp `loai`, trả về gói đó."""
        het_han = time.time() + timeout
        while time.time() < het_han:
            goi = self.nhan(timeout=max(0.1, het_han - time.time()))
            if goi.get("type") == loai:
                return goi
        raise AssertionError(f"Không nhận được gói tin loại {loai} trong {timeout}s")

    def dong(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def _dang_nhap(a: ClientTest, ten: str) -> dict:
    a.gui("DANG_NHAP", {"ten_hien_thi": ten})
    goi = a.nhan_theo_loai("DANG_NHAP_RESULT")
    assert goi["status"] == "SUCCESS", goi
    a.token = goi["data"]["session_token"]
    a.ma_nguoi_choi = goi["data"]["nguoi_choi"]["ma_nguoi_choi"]
    return goi["data"]


def chay_kiem_thu() -> None:
    may_chu = MayChuCaro(host=HOST, port=0, in_memory=True)
    luong = threading.Thread(target=may_chu.khoi_chay, daemon=True)
    luong.start()
    # Chờ server sẵn sàng và lấy cổng thực tế do OS cấp
    port = None
    for _ in range(50):
        port = may_chu.port_thuc_te
        if port:
            break
        time.sleep(0.1)
    if not port:
        raise RuntimeError("Máy chủ test không khởi động được.")

    a = ClientTest(port=port)
    b = ClientTest(port=port)
    try:
        # 1. Đăng nhập 2 người chơi
        _dang_nhap(a, "AnTest")
        _dang_nhap(b, "BinhTest")

        # 2. Chơi với máy (Bot cấp 1 - Dễ)
        a.gui("CHOI_VOI_MAY", {"ma_bot": 1})
        goi_bat_dau = a.nhan_theo_loai("BAT_DAU_TRAN")
        d = goi_bat_dau["data"]
        assert d["che_do"] == "may" and d["phe_quan"] == "X" and d["trang_thai"] == "dang_choi"
        ma_tran = d["ma_tran"]
        assert d["ten_o"].startswith("Máy"), d["ten_o"]

        # 3. Đánh 1 nước -> nhận CAP_NHAT_BAN_CO của mình rồi của Bot
        req_danh = a.gui(
            "DANH_CO",
            {"ma_tran": ma_tran, "dong": 9, "cot": 9, "phien_ban_ky_vong": 0},
        )
        goi_nc1 = a.nhan_theo_loai("CAP_NHAT_BAN_CO")
        assert goi_nc1["data"]["dong"] == 9 and goi_nc1["data"]["cot"] == 9
        assert goi_nc1["data"]["phe_quan"] == "X" and goi_nc1["data"]["phien_ban"] == 1
        goi_nc2 = a.nhan_theo_loai("CAP_NHAT_BAN_CO")
        assert goi_nc2["data"]["phe_quan"] == "O" and goi_nc2["data"]["phien_ban"] == 2

        # 4. Idempotency: gửi lại đúng request_id + data của nước đi đầu
        #    -> server phải replay phản hồi cache, KHÔNG đánh thêm nước mới.
        a.gui(
            "DANH_CO",
            {"ma_tran": ma_tran, "dong": 9, "cot": 9, "phien_ban_ky_vong": 0},
            request_id=req_danh,
        )
        goi_replay = a.nhan_theo_loai("CAP_NHAT_BAN_CO", timeout=3.0)
        assert goi_replay["data"]["phien_ban"] == 2, goi_replay["data"]

        # 5. Rate limit: nước đi mới trong vòng 2.5s phải bị chặn
        a.gui("DANH_CO", {"ma_tran": ma_tran, "dong": 10, "cot": 10, "phien_ban_ky_vong": 2})
        goi_loi = a.nhan_theo_loai("ERROR", timeout=3.0)
        assert goi_loi["error"]["code"] == "RATE_LIMITED", goi_loi

        # 6. Chat trong trận
        a.gui("TRO_CHUYEN", {"ma_tran": ma_tran, "noi_dung": "Chào bot!"})
        goi_chat = a.nhan_theo_loai("TIN_NHAN_MOI")
        assert goi_chat["data"]["noi_dung"] == "Chào bot!"
        assert goi_chat["data"]["ten_nguoi_gui"] == "AnTest"

        # 7. Bảng xếp hạng
        a.gui("LAY_BANG_XEP_HANG")
        goi_bxh = a.nhan_theo_loai("BANG_XEP_HANG_RESULT")
        ds = goi_bxh["data"]["danh_sach"]
        assert len(ds) >= 2 and ds[0]["thu_hang"] == 1
        assert goi_bxh["data"]["ban_than"]["bac_xep_hang"] == "E"

        # 8. Giải đấu: nâng cấp hồ sơ lên Cấp 5 / Hạng C rồi đăng ký
        with may_chu.csdl.khoa:
            nc = may_chu.csdl._nguoi_choi[a.ma_nguoi_choi]
            nc["cap_do"] = 5
            nc["diem_kinh_nghiem"] = 500
            nc["bac_xep_hang"] = "C"
            nc["diem_xep_hang"] = 600
        a.gui("LAY_GIAI_DAU")
        goi_giai = a.nhan_theo_loai("GIAI_DAU_RESULT")
        assert goi_giai["data"]["bac_xep_hang"] == "C"
        a.gui("DANG_KY_GIAI", {"bac_xep_hang": "C"})
        goi_tb = a.nhan_theo_loai("THONG_BAO")
        assert "Đăng ký giải thành công" in goi_tb["data"]["noi_dung"]
        goi_giai2 = a.nhan_theo_loai("GIAI_DAU_RESULT")
        assert goi_giai2["data"]["so_nguoi_dang_ky"] == 1
        assert goi_giai2["data"]["da_dang_ky"] is True

        # 9. Người chơi thứ hai xem BXH & giải đấu
        b.gui("LAY_BANG_XEP_HANG")
        goi_bxh_b = b.nhan_theo_loai("BANG_XEP_HANG_RESULT")
        assert len(goi_bxh_b["data"]["danh_sach"]) >= 2

        # 10. Sự kiện không hỗ trợ -> UNSUPPORTED_EVENT
        b.gui("SU_KIEN_LA")
        goi_unsupported = b.nhan_theo_loai("ERROR", timeout=3.0)
        assert goi_unsupported["error"]["code"] == "UNSUPPORTED_EVENT"

        print("PASS TOAN BO KIEM THU TICH HOP MAY CHU (RAM)!")
    finally:
        a.dong()
        b.dong()
        may_chu.dung()
        luong.join(timeout=2.0)
        time.sleep(0.3)


if __name__ == "__main__":
    chay_kiem_thu()
