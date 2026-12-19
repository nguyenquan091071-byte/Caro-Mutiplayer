"""Kiểm thử tích hợp giải đấu 8 người với người chơi thật qua TCP (chế độ RAM).

Kịch bản:
1. 8 client đăng nhập, nâng cấp lên Cấp 5 / Hạng C.
2. Cả 8 đăng ký giải -> đủ 8 người, vòng bảng A/B tự khởi động.
3. Lấy 1 fixture vòng bảng, 2 người chơi thật vào trận (che_do='giai').
4. Đánh vài nước luân phiên, kiểm tra CAP_NHAT_BAN_CO.
5. Một người rời trận -> trận kết thúc, điểm bảng giải đấu được cập nhật.
"""

import socket
import threading
import time
import uuid
from typing import Dict, List, Optional

from dung_chung.giao_thuc import receive_message, send_message
from may_chu.khoi_chay_may_chu import MayChuCaro

HOST = "127.0.0.1"
SO_NGUOI = 8
SO_NUOC_DI = 4


class ClientGiai:
    def __init__(self, host: str, port: int, chi_so: int, timeout: float = 8.0) -> None:
        self.chi_so = chi_so
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        self.token = ""
        self.ma_nguoi_choi = ""
        self.ten = f"Giai{chi_so}"
        # Trạng thái trận hiện tại
        self.ma_tran: Optional[str] = None
        self.phe_quan: Optional[str] = None
        self.phien_ban = 0
        self.luot_hien_tai = "X"
        self.o_da_di: set = set()

    def gui(self, loai: str, data: dict = None, request_id: str = None) -> str:
        req = request_id or str(uuid.uuid4())
        goi = {"request_id": req, "type": loai, "data": data or {}}
        if self.token and loai not in ("DANG_NHAP", "ECHO"):
            goi["session_token"] = self.token
        send_message(self.sock, goi)
        return req

    def nhan(self, timeout: float = 8.0) -> dict:
        self.sock.settimeout(timeout)
        return receive_message(self.sock)

    def nhan_theo_loai(self, loai: str, timeout: float = 8.0) -> dict:
        het_han = time.time() + timeout
        while time.time() < het_han:
            goi = self.nhan(timeout=max(0.1, het_han - time.time()))
            if goi.get("type") == loai:
                return goi
        raise AssertionError(f"Client {self.chi_so}: không nhận được {loai}")

    def dang_nhap(self) -> None:
        self.gui("DANG_NHAP", {"ten_hien_thi": self.ten})
        goi = self.nhan_theo_loai("DANG_NHAP_RESULT")
        assert goi["status"] == "SUCCESS", goi
        self.token = goi["data"]["session_token"]
        self.ma_nguoi_choi = goi["data"]["nguoi_choi"]["ma_nguoi_choi"]

    def dang_ky_giai(self) -> dict:
        self.gui("DANG_KY_GIAI", {"bac_xep_hang": "C"})
        goi_tb = self.nhan_theo_loai("THONG_BAO")
        goi_giai = self.nhan_theo_loai("GIAI_DAU_RESULT")
        return goi_giai["data"]

    def vao_tran_giai(self, ma_tran_giai: str) -> dict:
        self.gui("VAO_TRAN_GIAI", {"ma_tran_giai": ma_tran_giai})
        goi = self.nhan_theo_loai("BAT_DAU_TRAN")
        d = goi["data"]
        self.ma_tran = d["ma_tran"]
        self.phe_quan = d["phe_quan"]
        self.phien_ban = d.get("phien_ban", 0)
        self.luot_hien_tai = d.get("luot_hien_tai", "X")
        return d

    def danh_co(self, dong: int, cot: int) -> dict:
        self.gui("DANH_CO", {
            "ma_tran": self.ma_tran,
            "dong": dong,
            "cot": cot,
            "phien_ban_ky_vong": self.phien_ban,
        })
        goi = self.nhan_theo_loai("CAP_NHAT_BAN_CO")
        d = goi["data"]
        self.phien_ban = d["phien_ban"]
        self.luot_hien_tai = d["luot_hien_tai"]
        self.o_da_di.add((d["dong"], d["cot"]))
        # Có thể nhận thêm CAP_NHAT_BAN_CO của đối thủ (không chặn ở đây)
        return d

    def tim_o_trong(self) -> tuple:
        for h in range(19):
            for c in range(19):
                if (h, c) not in self.o_da_di:
                    return (h, c)
        raise AssertionError("Bàn cờ đã đầy")

    def roi_tran(self) -> None:
        self.gui("ROI_PHONG", {"ma_tran": self.ma_tran})
        self.nhan_theo_loai("ROI_PHONG_RESULT")

    def lay_giai_dau(self) -> dict:
        self.gui("LAY_GIAI_DAU")
        goi = self.nhan_theo_loai("GIAI_DAU_RESULT")
        return goi["data"]

    def dong(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def _o_trong_chung(a: ClientGiai, b: ClientGiai) -> tuple:
    da_di = a.o_da_di | b.o_da_di
    for h in range(19):
        for c in range(19):
            if (h, c) not in da_di:
                return (h, c)
    raise AssertionError("Bàn cờ đã đầy")


def chay_kiem_thu() -> None:
    may_chu = MayChuCaro(host=HOST, port=0, in_memory=True)
    luong = threading.Thread(target=may_chu.khoi_chay, daemon=True)
    luong.start()
    port = None
    for _ in range(50):
        port = may_chu.port_thuc_te
        if port:
            break
        time.sleep(0.1)
    if not port:
        raise RuntimeError("Máy chủ test không khởi động được.")

    clients: List[ClientGiai] = [ClientGiai(HOST, port, i) for i in range(SO_NGUOI)]
    try:
        # 1. Đăng nhập 8 người
        for c in clients:
            c.dang_nhap()

        # 2. Nâng cấp hồ sơ lên Cấp 5 / Hạng C để đủ điều kiện giải
        with may_chu.csdl.khoa:
            for c in clients:
                nc = may_chu.csdl._nguoi_choi[c.ma_nguoi_choi]
                nc["cap_do"] = 5
                nc["diem_kinh_nghiem"] = 500
                nc["bac_xep_hang"] = "C"
                nc["diem_xep_hang"] = 600

        # 3. Đăng ký giải lần lượt (đảm bảo thứ tự đăng ký)
        ma_giai_dau = None
        for c in clients:
            data = c.dang_ky_giai()
            ma_giai_dau = data.get("ma_giai_dau") or ma_giai_dau
        assert ma_giai_dau, "Không lấy được mã giải đấu"

        # 4. Kiểm tra vòng bảng đã khởi động với 8 người
        data_giai = clients[0].lay_giai_dau()
        assert data_giai["trang_thai"] == "vong_bang", data_giai["trang_thai"]
        assert data_giai["so_nguoi_dang_ky"] == SO_NGUOI, data_giai["so_nguoi_dang_ky"]
        assert len(data_giai["bang_a"]) == 4 and len(data_giai["bang_b"]) == 4

        # 5. Tìm fixture vòng bảng đầu tiên còn 'cho'
        fixtures = may_chu.csdl.lay_danh_sach_fixture(ma_giai_dau)
        fixture = next(f for f in fixtures if f["trang_thai"] == "cho" and f["vong"] == "vong_bang")
        ma_1, ma_2 = fixture["ma_nguoi_choi_1"], fixture["ma_nguoi_choi_2"]
        nguoi_1 = next(c for c in clients if c.ma_nguoi_choi == ma_1)
        nguoi_2 = next(c for c in clients if c.ma_nguoi_choi == ma_2)
        ma_tran_giai = fixture["ma_tran_giai"]

        # 6. Hai người chơi thật vào trận giải
        d1 = nguoi_1.vao_tran_giai(ma_tran_giai)
        d2 = nguoi_2.vao_tran_giai(ma_tran_giai)
        assert d1["che_do"] == "giai" and d2["che_do"] == "giai"
        assert d1["ma_tran"] == d2["ma_tran"]
        assert {d1["phe_quan"], d2["phe_quan"]} == {"X", "O"}
        ma_tran = d1["ma_tran"]

        # 7. Đánh SO_NUOC_DI nước luân phiên
        # Lưu ý: server gửi CAP_NHAT_BAN_CO cho CẢ HAI người chơi mỗi nước,
        # nên cả hai đều phải đọc để buffer không tồn đọng gói tin cũ.
        for i in range(SO_NUOC_DI):
            luot = nguoi_1.luot_hien_tai
            nguoi_di = nguoi_1 if luot == nguoi_1.phe_quan else nguoi_2
            o_kia = nguoi_2 if nguoi_di is nguoi_1 else nguoi_1
            dong, cot = _o_trong_chung(nguoi_1, nguoi_2)
            time.sleep(2.6)  # tôn trọng rate limit 2.5s/người
            kq = nguoi_di.danh_co(dong, cot)
            assert kq["phe_quan"] == luot, (kq["phe_quan"], luot)
            # Đối thủ cũng nhận thông báo cùng nước đi này
            o_kia.nhan_theo_loai("CAP_NHAT_BAN_CO")
            # Đồng bộ trạng thái lượt/phiên bản/ô đã đi cho cả hai
            for c in (nguoi_1, nguoi_2):
                c.luot_hien_tai = kq["luot_hien_tai"]
                c.phien_ban = kq["phien_ban"]
                c.o_da_di.add((kq["dong"], kq["cot"]))

        # 8. Một người rời trận -> trận kết thúc, đối thủ thắng
        nguoi_thua = nguoi_1
        nguoi_thang = nguoi_2
        diem_bang_truoc = {c.ma_nguoi_choi: 0 for c in (nguoi_1, nguoi_2)}
        data_truoc = nguoi_1.lay_giai_dau()
        for bang in ("bang_a", "bang_b"):
            for p in data_truoc[bang]:
                if p["ma_nguoi_choi"] in diem_bang_truoc:
                    diem_bang_truoc[p["ma_nguoi_choi"]] = p["diem_bang"]

        nguoi_thua.roi_tran()
        # Đối thủ nhận KET_THUC_TRAN
        goi_kt = nguoi_thang.nhan_theo_loai("KET_THUC_TRAN", timeout=5.0)
        assert goi_kt["data"]["ma_tran"] == ma_tran
        assert goi_kt["data"]["ly_do_ket_thuc"] == "roi_tran"

        # 9. Kiểm tra điểm bảng giải đấu đã cập nhật (người thắng +3)
        time.sleep(0.3)
        data_sau = nguoi_1.lay_giai_dau()
        diem_sau = {}
        for bang in ("bang_a", "bang_b"):
            for p in data_sau[bang]:
                if p["ma_nguoi_choi"] in diem_bang_truoc:
                    diem_sau[p["ma_nguoi_choi"]] = p["diem_bang"]
        assert diem_sau.get(nguoi_thang.ma_nguoi_choi, 0) == diem_bang_truoc[nguoi_thang.ma_nguoi_choi] + 3, (diem_bang_truoc, diem_sau)
        assert diem_sau.get(nguoi_thua.ma_nguoi_choi, 0) == diem_bang_truoc[nguoi_thua.ma_nguoi_choi], (diem_bang_truoc, diem_sau)

        print("PASS TOAN BO KIEM THU GIAI DAU TICH HOP (8 NGUOI, 2 NGUOI CHOI THAT)!")
    finally:
        for c in clients:
            c.dong()
        may_chu.dung()
        luong.join(timeout=2.0)
        time.sleep(0.3)


if __name__ == "__main__":
    chay_kiem_thu()
