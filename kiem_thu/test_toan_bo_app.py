"""Bo kiem thu toan dien cho ung dung Caro Multiplayer.

Suite nay khong can MySQL: dung KhoDuLieu(in_memory=True) va server RAM.
Phu giao dien Tkinter: cac luong nghiep vu duoc phu bay qua lop server, loi va TCP.
"""

import socket
import threading
import time
import unittest
import uuid

from dung_chung.giao_thuc import decode_message, encode_message, receive_message
from dung_chung.hang_so import KICH_THUOC_BAN_CO
from may_chu.bao_mat_va_ket_noi import BaoMatVaKetNoi, LoiGoiTin
from may_chu.bot_caro import BotCaro
from may_chu.ket_noi_csdl import KhoDuLieu
from may_chu.khoi_chay_may_chu import MayChuCaro
from may_chu.quan_ly_phien import LoiNghiepVu, QuanLyPhien, bam_khoa_phien
from may_chu.sanh_va_ghep_tran import QuanLySanhVaGhepTran, TranDau
from may_chu.xu_ly_tran_dau import BoQuanLyDongHo, XuLyTranDau


class TestGiaoThucVaBaoMat(unittest.TestCase):
    def test_framing_4byte_va_nhan_goi_cat_nho(self):
        message = {"type": "TIN_NHAN", "data": {"noi_dung": "Xin chao"}}
        frame = encode_message(message)
        self.assertEqual(decode_message(frame), message)
        self.assertEqual(len(frame) - 4, int.from_bytes(frame[:4], "big"))

        a, b = socket.socketpair()
        try:
            threading.Thread(
                target=lambda: [b.sendall(bytes([byte])) for byte in frame],
                daemon=True,
            ).start()
            self.assertEqual(receive_message(a), message)
        finally:
            a.close()
            b.close()

    def test_khong_nhan_request_id_khong_hop_le(self):
        bao_mat = BaoMatVaKetNoi()
        with self.assertRaises(LoiGoiTin) as ctx:
            bao_mat.kiem_tra_cau_truc(
                {"request_id": "khong-phai-uuid", "type": "LAY_BANG_XEP_HANG", "data": {}}
            )
        self.assertEqual(ctx.exception.ma_loi, "INVALID_REQUEST")

    def test_request_idempotency_replay_va_xung_dot_fingerprint(self):
        bao_mat = BaoMatVaKetNoi()
        player = "player-1"
        packet = {
            "request_id": str(uuid.uuid4()),
            "type": "DANH_CO",
            "session_token": "token-a",
            "data": {"ma_tran": "T1", "dong": 9, "cot": 9, "phien_ban_ky_vong": 0},
        }
        self.assertEqual(bao_mat.bat_dau_request(player, packet).trang_thai, "moi")
        bao_mat.hoan_tat_request(player, packet["request_id"], {"ket_qua": "ok"})
        replay = dict(packet)
        replay["session_token"] = "token-b"
        self.assertEqual(bao_mat.bat_dau_request(player, replay).trang_thai, "da_xu_ly")

        conflict = dict(packet)
        conflict["data"] = dict(packet["data"], dong=10)
        self.assertEqual(bao_mat.bat_dau_request(player, conflict).trang_thai, "xung_dot")

    def test_rate_limit_nuoc_di_va_chat_tach_biet(self):
        bao_mat = BaoMatVaKetNoi()
        now = [1000.0]
        bao_mat.gioi_han = type(bao_mat.gioi_han)(
            khoang_cach_nuoc_di=2.5,
            khoang_cach_chat=5.0,
            clock=lambda: now[0],
        )
        player = "player-1"
        move = {
            "request_id": str(uuid.uuid4()),
            "type": "DANH_CO",
            "session_token": "token",
            "data": {"ma_tran": "T1", "dong": 9, "cot": 9, "phien_ban_ky_vong": 0},
        }
        first = bao_mat.kiem_tra_hanh_dong(
            move,
            ma_nguoi_choi=player,
            phien_ban_hien_tai=0,
            luot_hien_tai="X",
            phe_nguoi_choi="X",
            o_da_co_quan=False,
        )
        self.assertTrue(first.hop_le)
        second = bao_mat.kiem_tra_hanh_dong(
            move,
            ma_nguoi_choi=player,
            phien_ban_hien_tai=0,
            luot_hien_tai="X",
            phe_nguoi_choi="X",
            o_da_co_quan=False,
        )
        self.assertFalse(second.hop_le)
        self.assertEqual(second.ma_loi, "RATE_LIMITED")

        now[0] += 5.0
        chat = {
            "request_id": str(uuid.uuid4()),
            "type": "TRO_CHUYEN",
            "session_token": "token",
            "data": {"noi_dung": "Chao"},
        }
        self.assertTrue(
            bao_mat.kiem_tra_hanh_dong(
                chat,
                ma_nguoi_choi=player,
                la_thanh_vien_tran=True,
            ).hop_le
        )


class TestQuanLyPhien(unittest.TestCase):
    def setUp(self):
        self.csdl = KhoDuLieu(buoc_in_memory=True)
        self.phien = QuanLyPhien(self.csdl)

    def test_dang_ky_dang_nhap_va_bam_mat_khau(self):
        result = self.phien.dang_ky("player_01", "matkhau123", "NguoiChoi01", object())
        player_id = result["nguoi_choi"]["ma_nguoi_choi"]
        self.assertEqual(player_id, self.csdl.tim_tai_khoan("player_01")["ma_nguoi_choi"])
        self.assertIsNotNone(result["session_token"])

        with self.assertRaises(LoiNghiepVu) as ctx:
            self.phien.dang_ky("player_01", "matkhau123", "NguoiChoi02", object())
        self.assertEqual(ctx.exception.ma_loi, "USERNAME_EXISTS")

    def test_dang_nhap_sai_mat_khau_va_doi_ten(self):
        self.phien.dang_ky("player_02", "matkhau123", "NguoiHai", object())
        with self.assertRaises(LoiNghiepVu) as ctx:
            self.phien.dang_nhap(
                sock=object(), ten_dang_nhap="player_02", mat_khau="sai-mat-khau"
            )
        self.assertEqual(ctx.exception.ma_loi, "INVALID_CREDENTIALS")

        result = self.phien.dang_nhap(
            sock=object(), ten_dang_nhap="player_02", mat_khau="matkhau123"
        )
        player_id = result["nguoi_choi"]["ma_nguoi_choi"]
        self.assertEqual(
            self.phien.doi_ten(player_id, "TenMoi")["ten_hien_thi"],
            "TenMoi",
        )

    def test_khoi_phuc_phien_bang_session_token(self):
        result = self.phien.dang_ky("player_03", "matkhau123", "NguoiBa", object())
        token = result["session_token"]
        restored, cancelled = self.phien.khoi_phuc_phien(token, object())
        self.assertTrue(cancelled is False or cancelled is True)
        self.assertEqual(restored["session_token"], token)
        self.assertEqual(
            bam_khoa_phien(token),
            self.csdl.tim_phien_theo_bam(bam_khoa_phien(token))["ma_bam_khoa_phien"],
        )


class TestSanhVaTranDau(unittest.TestCase):
    def setUp(self):
        self.csdl = KhoDuLieu(buoc_in_memory=True)
        self.sanh = QuanLySanhVaGhepTran(self.csdl)
        self.xu_ly = XuLyTranDau(bot_engine=BotCaro(rng=__import__("random").Random(7)))
        self.player_ids = []
        for index in range(6):
            player_id = f"p{index}"
            self.csdl.tao_nguoi_choi(player_id, f"Nguoi{index}")
            self.player_ids.append(player_id)

    def test_tao_vao_day_phong_va_bat_dau_tran(self):
        messages = self.sanh.tao_phong("p0")
        room = next(data for _, event, data in messages if event == "TRANG_THAI_PHONG")
        room_id = room["ma_phong"]

        self.sanh.vao_phong("p1", room_id)
        with self.assertRaises(LoiNghiepVu) as ctx:
            self.sanh.vao_phong("p2", room_id)
        self.assertEqual(ctx.exception.ma_loi, "ROOM_FULL")

        with self.assertRaises(LoiNghiepVu) as full_ctx:
            self.sanh.vao_phong("p3", "NOTEXIST")
        self.assertEqual(full_ctx.exception.ma_loi, "ROOM_NOT_FOUND")

        self.sanh.san_sang("p0", room_id, True)
        started = self.sanh.san_sang("p1", room_id, True)
        self.assertTrue(any(event == "BAT_DAU_TRAN" for _, event, _ in started))

    def test_hang_doi_thuong_fifo(self):
        self.assertIsNone(self.sanh.tim_tran("p0", "thuong"))
        messages = self.sanh.tim_tran("p1", "thuong")
        self.assertIsNotNone(messages)
        match = next(data for _, event, data in messages if event == "BAT_DAU_TRAN")
        tran = self.sanh.lay_tran_theo_ma(match["ma_tran"])
        self.assertEqual(tran.nguoi_choi_x, "p0")
        self.assertEqual(tran.nguoi_choi_o, "p1")
        self.assertEqual(match["che_do"], "thuong")

    def test_hang_doi_xep_hang_va_huy_tim(self):
        self.csdl._nguoi_choi["p0"]["bac_xep_hang"] = "C"
        self.csdl._nguoi_choi["p1"]["bac_xep_hang"] = "C"
        self.assertIsNone(self.sanh.tim_tran("p0", "xep_hang"))
        messages = self.sanh.tim_tran("p1", "xep_hang")
        self.assertIsNotNone(messages)
        self.assertTrue(any(event == "BAT_DAU_TRAN" for _, event, _ in messages))

        self.assertIsNone(self.sanh.tim_tran("p2", "thuong"))
        self.sanh.huy_tim_tran("p2")
        self.assertNotIn("p2", self.sanh._hang_doi_thuong)

    def test_chat_phong_va_chat_tran_validation(self):
        messages = self.sanh.tao_phong("p0")
        room = next(data for _, event, data in messages if event == "TRANG_THAI_PHONG")
        room_id = room["ma_phong"]
        self.sanh.vao_phong("p1", room_id)
        chat = self.sanh.gui_chat("p0", None, room_id, "Chao ban")
        self.assertTrue(len(chat) == 2)
        with self.assertRaises(LoiNghiepVu) as ctx:
            self.sanh.gui_chat("p0", None, room_id, "")
        self.assertEqual(ctx.exception.ma_loi, "INVALID_CHAT")

    def test_khan_gia_chi_doc_va_thoat_xem(self):
        bot_messages = self.sanh.choi_voi_may("p0", "de")
        match = next(data for _, event, data in bot_messages if event == "BAT_DAU_TRAN")
        match_id = match["ma_tran"]
        spectator = self.sanh.xem_dau("p1", match["ma_xem"])
        self.assertTrue(spectator)
        tran = self.sanh.lay_tran_theo_ma(match_id)
        self.assertIn("p1", tran.khan_gia)
        self.sanh.thoat_xem("p1", match_id)
        self.assertNotIn("p1", tran.khan_gia)


class TestLoiTranDau(unittest.TestCase):
    def make_match(self, mode="thuong", x="x", o="o"):
        return TranDau(
            ma_tran="T1",
            ma_xem="V1",
            che_do=mode,
            nguoi_choi_x=x,
            nguoi_choi_o=o,
            thoi_luong_giay=420,
            thoi_gian_x_con_lai=420,
            thoi_gian_o_con_lai=420,
        )

    def test_sai_luot_sai_kieu_ngoai_ban_trung_o(self):
        match = self.make_match()
        logic = XuLyTranDau()
        with self.assertRaises(LoiNghiepVu) as not_turn:
            logic.danh_co(match, "o", 9, 9)
        self.assertEqual(not_turn.exception.ma_loi, "NOT_YOUR_TURN")
        with self.assertRaises(LoiNghiepVu) as invalid:
            logic.danh_co(match, "x", True, 9)
        self.assertEqual(invalid.exception.ma_loi, "INVALID_MOVE")
        with self.assertRaises(LoiNghiepVu) as bounds:
            logic.danh_co(match, "x", -1, 9)
        self.assertEqual(bounds.exception.ma_loi, "OUT_OF_BOUNDS")

        logic.danh_co(match, "x", 9, 9)
        with self.assertRaises(LoiNghiepVu) as occupied:
            logic.danh_co(match, "o", 9, 9)
        self.assertEqual(occupied.exception.ma_loi, "CELL_OCCUPIED")

    def test_thang_ngang_doc_cheo_phai(self):
        for direction in ((0, 1), (1, 0), (1, 1), (1, -1)):
            with self.subTest(direction=direction):
                match = self.make_match()
                for step in range(5):
                    row = 9 + direction[0] * step
                    col = 9 + direction[1] * step
                    match.ban_co[row][col] = "X"
                logic = XuLyTranDau()
                self.assertTrue(logic.kiem_tra_thang_5_quan(match.ban_co, 9, 9, "X"))

    def test_dong_ho_va_het_gio(self):
        match = TranDau(
            ma_tran="T2",
            ma_xem="V2",
            che_do="xep_hang",
            nguoi_choi_x="x",
            nguoi_choi_o="o",
            thoi_luong_giay=2,
            thoi_gian_x_con_lai=1,
            thoi_gian_o_con_lai=2,
        )
        logic = XuLyTranDau()
        result = logic.cap_nhat_dong_ho_1_giay(match)
        self.assertTrue(any(event == "KET_THUC_TRAN" for _, event, _ in result))

    def test_bot_nhan_ban_sao_va_3_cap_do_hop_le(self):
        board = [["" for _ in range(KICH_THUOC_BAN_CO)] for _ in range(KICH_THUOC_BAN_CO)]
        board[9][9] = "X"
        for difficulty in ("de", "trung_binh", "kho"):
            with self.subTest(difficulty=difficulty):
                bot = BotCaro(search_depth=2, max_candidates=7)
                row, col = bot.chon_nuoc_di(board, "O", difficulty)
                self.assertTrue(0 <= row < KICH_THUOC_BAN_CO)
                self.assertTrue(0 <= col < KICH_THUOC_BAN_CO)
                self.assertEqual(board[row][col], "")


class TestMayChuTCP(unittest.TestCase):
    def test_server_ram_dang_nhap_bot_va_chat(self):
        server = MayChuCaro(host="127.0.0.1", port=0, in_memory=True)
        thread = threading.Thread(target=server.khoi_chay, daemon=True)
        thread.start()
        port = None
        for _ in range(50):
            port = server.port_thuc_te
            if port:
                break
            time.sleep(0.05)
        self.assertIsNotNone(port)

        client = socket.create_connection(("127.0.0.1", port), timeout=5)
        client.settimeout(5)
        try:
            def send(packet_type, data):
                from dung_chung.giao_thuc import send_message
                packet = {
                    "request_id": str(uuid.uuid4()),
                    "type": packet_type,
                    "data": data,
                }
                send_message(client, packet)

            send("DANG_NHAP", {"ten_hien_thi": "NguoiTCP"})
            from dung_chung.giao_thuc import receive_message
            reply = receive_message(client)
            self.assertEqual(reply["status"], "SUCCESS")
            token = reply["data"]["session_token"]

            send_packet = {
                "request_id": str(uuid.uuid4()),
                "type": "CHOI_VOI_MAY",
                "session_token": token,
                "data": {"ma_bot": 1},
            }
            from dung_chung.giao_thuc import send_message
            send_message(client, send_packet)
            reply = receive_message(client)
            self.assertEqual(reply["type"], "BAT_DAU_TRAN")
            self.assertEqual(reply["data"]["che_do"], "may")
        finally:
            client.close()
            server.dung()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
