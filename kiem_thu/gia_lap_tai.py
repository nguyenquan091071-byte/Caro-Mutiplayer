"""Giả lập tải Máy chủ TCP Caro Multiplayer: 20-50 client đồng thời.

Mỗi client: kết nối TCP -> Đăng nhập -> gửi N lượt PING đo RTT.
In tổng kết: số client thành công, RTT trung bình/min/max/p95, throughput.

Chạy:
    python kiem_thu/gia_lap_tai.py --so-client 30 --so-luot-ping 20
    python kiem_thu/gia_lap_tai.py --so-client 50 --port 5000
"""

import argparse
import socket
import statistics
import sys
import threading
import time
import uuid
from typing import List, Optional

from dung_chung.giao_thuc import receive_message, send_message
from may_chu.khoi_chay_may_chu import MayChuCaro

HOST = "127.0.0.1"
PORT = 0


class ClientTai:
    def __init__(self, chi_so: int, host: str, port: int) -> None:
        self.chi_so = chi_so
        self.host = host
        self.port = port
        self.sock: Optional[socket.socket] = None
        self.token: str = ""
        self.rtt_ms: List[float] = []
        self.loi: str = ""

    def ket_noi_va_dang_nhap(self, timeout: float = 10.0) -> bool:
        try:
            self.sock = socket.create_connection((self.host, self.port), timeout=timeout)
            self.sock.settimeout(timeout)
            req = str(uuid.uuid4())
            send_message(self.sock, {
                "request_id": req,
                "type": "DANG_NHAP",
                "data": {"ten_hien_thi": f"Tai{self.chi_so:03d}"},
            })
            goi = receive_message(self.sock)
            if goi.get("type") != "DANG_NHAP_RESULT" or goi.get("status") != "SUCCESS":
                self.loi = f"Đăng nhập thất bại: {goi.get('error')}"
                return False
            self.token = goi["data"]["session_token"]
            return True
        except Exception as loi:  # noqa: BLE001 - ghi nhận lỗi cho báo cáo
            self.loi = str(loi)
            return False

    def do_rtt(self, so_luot: int) -> None:
        if not self.sock:
            return
        for _ in range(so_luot):
            req = str(uuid.uuid4())
            goi = {"request_id": req, "type": "PING", "data": {"t": time.time()}}
            if self.token:
                goi["session_token"] = self.token
            try:
                t0 = time.perf_counter()
                send_message(self.sock, goi)
                nhan = receive_message(self.sock)
                if nhan.get("type") == "PONG":
                    self.rtt_ms.append((time.perf_counter() - t0) * 1000.0)
            except Exception as loi:  # noqa: BLE001
                self.loi = str(loi)
                break

    def dong(self) -> None:
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass


def chay_gia_lap(host: str, port: int, so_client: int, so_luot_ping: int) -> None:
    may_chu = MayChuCaro(host=host, port=port, in_memory=True)
    luong_sv = threading.Thread(target=may_chu.khoi_chay, daemon=True)
    luong_sv.start()
    # Chờ server sẵn sàng và lấy cổng thực tế do OS cấp
    port_thuc_te = None
    for _ in range(50):
        port_thuc_te = may_chu.port_thuc_te
        if port_thuc_te:
            break
        time.sleep(0.1)
    if not port_thuc_te:
        raise RuntimeError("Máy chủ giả lập tải không khởi động được.")
    port = port_thuc_te
    time.sleep(0.1)

    clients: List[ClientTai] = [ClientTai(i, host, port) for i in range(so_client)]
    t0 = time.perf_counter()

    # Giai đoạn 1: kết nối + đăng nhập đồng thời
    luong_dang_nhap = [
        threading.Thread(target=c.ket_noi_va_dang_nhap, daemon=True) for c in clients
    ]
    for t in luong_dang_nhap:
        t.start()
    for t in luong_dang_nhap:
        t.join(timeout=15.0)

    thanh_cong = [c for c in clients if c.sock and c.token]
    that_bai = [c for c in clients if c not in thanh_cong]

    # Giai đoạn 2: đo RTT đồng thời
    luong_ping = [threading.Thread(target=c.do_rtt, args=(so_luot_ping,), daemon=True) for c in thanh_cong]
    for t in luong_ping:
        t.start()
    for t in luong_ping:
        t.join(timeout=30.0)

    tong_thoi_gian = time.perf_counter() - t0
    tat_ca_rtt = [r for c in clients for r in c.rtt_ms]
    tong_ping = len(tat_ca_rtt)

    print("=" * 60)
    print(f"GIẢ LẬP TẢI: {so_client} client | {so_luot_ping} PING/client")
    print("=" * 60)
    print(f"Đăng nhập thành công : {len(thanh_cong)}/{so_client}")
    print(f"Đăng nhập thất bại : {len(that_bai)}")
    for c in that_bai[:5]:
        print(f"  - Client {c.chi_so}: {c.loi}")
    if tat_ca_rtt:
        print(f"Tổng số PING/PONG   : {tong_ping}")
        print(f"RTT trung bình      : {statistics.mean(tat_ca_rtt):.2f} ms")
        print(f"RTT min / max       : {min(tat_ca_rtt):.2f} / {max(tat_ca_rtt):.2f} ms")
        print(f"RTT trung vị        : {statistics.median(tat_ca_rtt):.2f} ms")
        if len(tat_ca_rtt) >= 20:
            p95 = statistics.quantiles(tat_ca_rtt, n=20)[18]
            print(f"RTT p95             : {p95:.2f} ms")
        print(f"Throughput          : {tong_ping / tong_thoi_gian:.1f} req/s")
    print(f"Tổng thời gian      : {tong_thoi_gian:.2f} s")
    print("=" * 60)

    for c in clients:
        c.dong()
    may_chu.dung()
    luong_sv.join(timeout=2.0)
    time.sleep(0.3)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Giả lập tải Máy chủ Caro Multiplayer")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT, help="Cổng server (0 = OS tự cấp)")
    parser.add_argument("--so-client", type=int, default=30, help="Số client đồng thời (20-50)")
    parser.add_argument("--so-luot-ping", type=int, default=20, help="Số lượt PING mỗi client")
    args = parser.parse_args()
    if not (1 <= args.so_client <= 200):
        parser.error("--so-client phải trong khoảng 1-200")
    chay_gia_lap(args.host, args.port, args.so_client, args.so_luot_ping)


if __name__ == "__main__":
    main()
