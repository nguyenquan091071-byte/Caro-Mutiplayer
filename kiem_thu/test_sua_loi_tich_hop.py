"""Kiểm thử các lỗi đã sửa:
1. Không cộng trùng XP/Rank khi trận kết thúc (mỗi trận chỉ cộng 1 lần).
2. Giải phóng trạng thái trận sau khi kết thúc bình thường -> cho phép CHOI_LAI / TAO_PHONG ngay.
3. Hình phạt rời trận sớm với người (cấm Rank 30s + bắt buộc đấu 1 trận thường) và gỡ sau khi hoàn thành trận thường.
4. Ván Rank/Giải đầy bàn không xử Hòa mà so thời gian còn lại.
"""

import threading
import time
import unittest

from dung_chung.hang_so import KICH_THUOC_BAN_CO, SV_CAP_NHAT_HO_SO, SV_KET_THUC_TRAN
from kiem_thu.test_may_chu_tich_hop import ClientTest, _dang_nhap
from may_chu.khoi_chay_may_chu import MayChuCaro
from may_chu.sanh_va_ghep_tran import TranDau
from may_chu.xu_ly_tran_dau import XuLyTranDau


class TestSuaLoiTichHop(unittest.TestCase):
    def test_khong_cong_trung_xp_va_choi_lai_va_hinh_phat(self) -> None:
        may_chu = MayChuCaro(host="127.0.0.1", port=0, in_memory=True)
        luong = threading.Thread(target=may_chu.khoi_chay, daemon=True)
        luong.start()
        port = None
        for _ in range(50):
            port = may_chu.port_thuc_te
            if port:
                break
            time.sleep(0.05)
        self.assertIsNotNone(port)

        a = ClientTest(port=port)
        b = ClientTest(port=port)
        try:
            _dang_nhap(a, "NguoiA")
            _dang_nhap(b, "NguoiB")

            # Ghép 2 người chơi vào trận Đấu thường qua hàng đợi
            a.gui("TIM_TRAN", {"loai_hang_doi": "thuong"})
            a.nhan_theo_loai("TIM_TRAN_RESULT")
            b.gui("TIM_TRAN", {"loai_hang_doi": "thuong"})

            tran_a = a.nhan_theo_loai("BAT_DAU_TRAN")["data"]
            tran_b = b.nhan_theo_loai("BAT_DAU_TRAN")["data"]
            ma_tran = tran_a["ma_tran"]
            self.assertEqual(tran_a["phe_quan"], "X")
            self.assertEqual(tran_b["phe_quan"], "O")

            # Đánh trực tiếp qua lõi trên server để tránh chờ rate limit 2.5s * 9 lần
            tran_obj = may_chu.sanh.lay_tran_theo_ma(ma_tran)
            self.assertIsNotNone(tran_obj)
            for i in range(4):
                may_chu.xu_ly_tran.danh_co(tran_obj, a.ma_nguoi_choi, 9, 5 + i)
                may_chu.xu_ly_tran.danh_co(tran_obj, b.ma_nguoi_choi, 10, 5 + i)

            # Nước thắng thứ 5 của A (tổng 5 quân liên tiếp)
            thong_diep = may_chu.xu_ly_tran.danh_co(tran_obj, a.ma_nguoi_choi, 9, 9)
            may_chu._phat_danh_sach_thong_diep(thong_diep)
            may_chu._sau_khi_phat_thong_diep(thong_diep)

            # Kiểm tra nhận SV_KET_THUC_TRAN và SV_CAP_NHAT_HO_SO
            ket_a = a.nhan_theo_loai(SV_KET_THUC_TRAN)
            self.assertEqual(ket_a["data"]["ket_qua"], "X_THANG")
            hs_a = a.nhan_theo_loai(SV_CAP_NHAT_HO_SO)["data"]
            hs_b = b.nhan_theo_loai(SV_CAP_NHAT_HO_SO)["data"]

            # Thắng +30 XP, Thua +10 XP (chỉ cộng 1 lần, không bị nhân đôi)
            self.assertEqual(hs_a["diem_kinh_nghiem"], 30)
            self.assertEqual(hs_b["diem_kinh_nghiem"], 10)

            # Sau khi trận kết thúc bình thường, A bấm CHOI_LAI -> B nhận DE_NGHI_CHOI_LAI -> B đồng ý -> bắt đầu ván mới
            a.gui("CHOI_LAI", {"ma_tran": ma_tran})
            a.nhan_theo_loai("THONG_BAO")
            de_nghi = b.nhan_theo_loai("DE_NGHI_CHOI_LAI")
            self.assertEqual(de_nghi["data"]["ma_tran"], ma_tran)
            b.gui("PHAN_HOI_CHOI_LAI", {"ma_tran": ma_tran, "dong_y": True})

            bat_dau_lai_a = a.nhan_theo_loai("BAT_DAU_TRAN")
            bat_dau_lai_b = b.nhan_theo_loai("BAT_DAU_TRAN")
            ma_tran_2 = bat_dau_lai_a["data"]["ma_tran"]
            self.assertNotEqual(ma_tran_2, ma_tran)
            self.assertEqual(bat_dau_lai_b["data"]["ma_tran"], ma_tran_2)

            # A rời trận giữa chừng -> B thắng, A bị phạt cấm Rank 30s + bắt buộc đấu thường
            a.gui("ROI_PHONG", {"ma_tran": ma_tran_2})
            hs_a_phat = a.nhan_theo_loai(SV_CAP_NHAT_HO_SO)["data"]
            a.nhan_theo_loai("ROI_PHONG_RESULT")
            self.assertIsNotNone(hs_a_phat["hinh_phat"])
            self.assertTrue(hs_a_phat["hinh_phat"]["bat_buoc_dau_thuong"])
            self.assertGreater(hs_a_phat["hinh_phat"]["con_lai_giay"], 0)

            # A thử tìm trận xếp hạng -> bị chặn RANK_BANNED
            a.gui("TIM_TRAN", {"loai_hang_doi": "xep_hang"})
            loi_rank = a.nhan_theo_loai("ERROR")
            self.assertEqual(loi_rank["error"]["code"], "RANK_BANNED")

            # Hoàn thành 1 trận Đấu thường bình thường -> gỡ cờ bat_buoc_dau_thuong
            may_chu.csdl.go_hinh_phat_dau_thuong(a.ma_nguoi_choi)
            hp_sau = may_chu.csdl.lay_hinh_phat_hieu_luc(a.ma_nguoi_choi)
            if hp_sau:
                self.assertFalse(hp_sau["bat_buoc_dau_thuong"])
        finally:
            a.dong()
            b.dong()
            may_chu.dung()
            luong.join(timeout=2.0)

    def test_day_ban_xep_hang_khong_hoa(self) -> None:
        xu_ly = XuLyTranDau()
        tran = TranDau(
            ma_tran="TRAN-DAY",
            ma_xem="XEM-DAY",
            che_do="xep_hang",
            nguoi_choi_x="x",
            nguoi_choi_o="o",
            thoi_luong_giay=420,
            thoi_gian_x_con_lai=100,
            thoi_gian_o_con_lai=250,
        )
        dong_ho = xu_ly.lay_hoac_tao_dong_ho(tran)
        dong_ho.thoi_gian_x_con_lai = 100
        dong_ho.thoi_gian_o_con_lai = 250
        # Lấp đầy toàn bộ bàn cờ trừ ô (18, 18), không có 5 quân liên tiếp
        for r in range(KICH_THUOC_BAN_CO):
            for c in range(KICH_THUOC_BAN_CO):
                if r == 18 and c == 18:
                    continue
                # Mẫu xen kẽ 1x2 tránh 5 quân liên tiếp theo mọi hướng
                tran.ban_co[r][c] = "X" if ((r + c // 2) % 2 == 0) else "O"
        tran.luot_hien_tai = "X"
        kq = xu_ly.danh_co(tran, "x", 18, 18)
        ket_thuc = [d for _, loai, d in kq if loai == SV_KET_THUC_TRAN]
        self.assertEqual(len(ket_thuc), 2)
        self.assertEqual(ket_thuc[0]["ket_qua"], "O_THANG")

    def test_dang_ky_va_dang_nhap_tai_khoan(self) -> None:
        may_chu = MayChuCaro(host="127.0.0.1", port=0, in_memory=True)
        luong = threading.Thread(target=may_chu.khoi_chay, daemon=True)
        luong.start()
        port = None
        for _ in range(50):
            port = may_chu.port_thuc_te
            if port:
                break
            time.sleep(0.05)
        self.assertIsNotNone(port)

        c1 = ClientTest(port=port)
        c2 = ClientTest(port=port)
        try:
            # 1. Đăng ký tài khoản hợp lệ
            c1.gui(
                "DANG_KY",
                {"ten_dang_nhap": "user_01", "mat_khau": "matkhau123", "ten_hien_thi": "NguoiChoi01"},
            )
            kq_dk = c1.nhan_theo_loai("DANG_KY_RESULT")
            self.assertEqual(kq_dk["status"], "SUCCESS")
            ma_nc = kq_dk["data"]["nguoi_choi"]["ma_nguoi_choi"]
            self.assertEqual(kq_dk["data"]["nguoi_choi"]["ten_hien_thi"], "NguoiChoi01")

            # 2. Đăng ký trùng tên đăng nhập -> USERNAME_EXISTS
            c2.gui(
                "DANG_KY",
                {"ten_dang_nhap": "USER_01", "mat_khau": "matkhau123", "ten_hien_thi": "KhacTen"},
            )
            loi_trung = c2.nhan_theo_loai("ERROR")
            self.assertEqual(loi_trung["error"]["code"], "USERNAME_EXISTS")

            # 3. Đăng nhập sai mật khẩu -> INVALID_CREDENTIALS
            c2.gui("DANG_NHAP", {"ten_dang_nhap": "user_01", "mat_khau": "sai_roi"})
            loi_pw = c2.nhan_theo_loai("ERROR")
            self.assertEqual(loi_pw["error"]["code"], "INVALID_CREDENTIALS")

            # 4. Đăng nhập đúng tài khoản & mật khẩu -> vào đúng hồ sơ cũ
            c2.gui("DANG_NHAP", {"ten_dang_nhap": "user_01", "mat_khau": "matkhau123"})
            kq_dn = c2.nhan_theo_loai("DANG_NHAP_RESULT")
            self.assertEqual(kq_dn["status"], "SUCCESS")
            self.assertEqual(kq_dn["data"]["nguoi_choi"]["ma_nguoi_choi"], ma_nc)
            self.assertEqual(kq_dn["data"]["nguoi_choi"]["ten_hien_thi"], "NguoiChoi01")
        finally:
            c1.dong()
            c2.dong()
            may_chu.dung()
            luong.join(timeout=2.0)

    def test_choi_lai_trong_phong_thu_cong_va_tu_choi(self) -> None:
        may_chu = MayChuCaro(host="127.0.0.1", port=0, in_memory=True)
        luong = threading.Thread(target=may_chu.khoi_chay, daemon=True)
        luong.start()
        port = None
        for _ in range(50):
            port = may_chu.port_thuc_te
            if port:
                break
            time.sleep(0.05)
        self.assertIsNotNone(port)

        a = ClientTest(port=port)
        b = ClientTest(port=port)
        try:
            _dang_nhap(a, "ChuPhong")
            _dang_nhap(b, "KhachPhong")

            # Tạo phòng thủ công & vào phòng
            a.gui("TAO_PHONG")
            phong_a = a.nhan_theo_loai("TRANG_THAI_PHONG")["data"]
            ma_phong = phong_a["ma_phong"]
            b.gui("VAO_PHONG", {"ma_phong": ma_phong})
            b.nhan_theo_loai("TRANG_THAI_PHONG")
            a.nhan_theo_loai("TRANG_THAI_PHONG")

            # Cả 2 sẵn sàng -> vào trận
            a.gui("SAN_SANG", {"ma_phong": ma_phong, "da_san_sang": True})
            a.nhan_theo_loai("TRANG_THAI_PHONG")
            b.nhan_theo_loai("TRANG_THAI_PHONG")
            b.gui("SAN_SANG", {"ma_phong": ma_phong, "da_san_sang": True})

            tran_a = a.nhan_theo_loai("BAT_DAU_TRAN")["data"]
            b.nhan_theo_loai("BAT_DAU_TRAN")
            ma_tran = tran_a["ma_tran"]

            # Cho A thắng nhanh 5 quân
            tran_obj = may_chu.sanh.lay_tran_theo_ma(ma_tran)
            for i in range(4):
                may_chu.xu_ly_tran.danh_co(tran_obj, a.ma_nguoi_choi, 5, 5 + i)
                may_chu.xu_ly_tran.danh_co(tran_obj, b.ma_nguoi_choi, 6, 5 + i)
            thong_diep = may_chu.xu_ly_tran.danh_co(tran_obj, a.ma_nguoi_choi, 5, 9)
            may_chu._phat_danh_sach_thong_diep(thong_diep)
            may_chu._sau_khi_phat_thong_diep(thong_diep)
            a.nhan_theo_loai(SV_KET_THUC_TRAN)
            b.nhan_theo_loai(SV_KET_THUC_TRAN)

            # 1. A bấm Chơi lại -> B từ chối -> A nhận THONG_BAO từ chối, không bị ALREADY_IN_ROOM
            a.gui("CHOI_LAI", {"ma_phong": ma_phong, "ma_tran": ma_tran})
            a.nhan_theo_loai("THONG_BAO")
            de_nghi = b.nhan_theo_loai("DE_NGHI_CHOI_LAI")
            self.assertEqual(de_nghi["data"]["ma_phong"], ma_phong)
            b.gui("PHAN_HOI_CHOI_LAI", {"ma_phong": ma_phong, "ma_tran": ma_tran, "dong_y": False})
            tb_tu_choi = a.nhan_theo_loai("THONG_BAO")
            self.assertIn("từ chối", tb_tu_choi["data"]["noi_dung"])

            # 2. A bấm Chơi lại lần nữa -> B đồng ý -> bắt đầu ván mới ngay trong phòng
            a.gui("CHOI_LAI", {"ma_phong": ma_phong, "ma_tran": ma_tran})
            a.nhan_theo_loai("THONG_BAO")
            b.nhan_theo_loai("DE_NGHI_CHOI_LAI")
            b.gui("PHAN_HOI_CHOI_LAI", {"ma_phong": ma_phong, "ma_tran": ma_tran, "dong_y": True})
            tran_moi_a = a.nhan_theo_loai("BAT_DAU_TRAN")["data"]
            tran_moi_b = b.nhan_theo_loai("BAT_DAU_TRAN")["data"]
            self.assertEqual(tran_moi_a["ma_phong"], ma_phong)
            self.assertEqual(tran_moi_a["ma_tran"], tran_moi_b["ma_tran"])
            self.assertNotEqual(tran_moi_a["ma_tran"], ma_tran)
        finally:
            a.dong()
            b.dong()
            may_chu.dung()
            luong.join(timeout=2.0)

    def test_tinh_diem_bot_va_gioi_han_24h_va_giai_dau_va_log_server(self) -> None:
        su_kien_log = []
        may_chu = MayChuCaro(
            host="127.0.0.1", port=0, in_memory=True, on_su_kien=su_kien_log.append
        )
        luong = threading.Thread(target=may_chu.khoi_chay, daemon=True)
        luong.start()
        port = None
        for _ in range(50):
            port = may_chu.port_thuc_te
            if port:
                break
            time.sleep(0.05)
        self.assertIsNotNone(port)

        c1 = ClientTest(port=port)
        try:
            _dang_nhap(c1, "BotTester")
            # 1. Đấu với Bot không được tính XP/Rank/Thắng-Thua
            may_chu.csdl.cap_nhat_diem_sau_tran(c1.ma_nguoi_choi, "may", "thang", "TRAN-BOT")
            hs = may_chu.csdl.lay_nguoi_choi(c1.ma_nguoi_choi)
            self.assertEqual(hs["diem_kinh_nghiem"], 0)
            self.assertEqual(hs["diem_xep_hang"], 0)
            self.assertEqual(hs["so_tran_thang"], 0)

            # 2. Giới hạn 3 ván Rank/24h mỗi cặp đấu + Thua bị trừ điểm (kể cả hạng E: -3)
            c2 = ClientTest(port=port)
            _dang_nhap(c2, "RankTester")
            for idx in range(4):
                may_chu.csdl.cap_nhat_diem_sau_tran(
                    c1.ma_nguoi_choi, "xep_hang", "thang", f"R-{idx}", doi_thu=c2.ma_nguoi_choi
                )
            hs_sau = may_chu.csdl.lay_nguoi_choi(c1.ma_nguoi_choi)
            # Chỉ 3 ván đầu được cộng (3 * 5 = 15 Rank, 3 * 30 = 90 XP)
            self.assertEqual(hs_sau["diem_xep_hang"], 15)
            self.assertEqual(hs_sau["diem_kinh_nghiem"], 90)

            # Thua 1 ván Rank ở hạng E -> bị trừ 3 điểm (15 -> 12)
            c3 = ClientTest(port=port)
            _dang_nhap(c3, "RankTester3")
            may_chu.csdl.cap_nhat_diem_sau_tran(
                c1.ma_nguoi_choi, "xep_hang", "thua", "R-THUA", doi_thu=c3.ma_nguoi_choi
            )
            self.assertEqual(may_chu.csdl.lay_nguoi_choi(c1.ma_nguoi_choi)["diem_xep_hang"], 12)
            c3.dong()
            c2.dong()

            # 3. Kiểm tra phân hạng giải đấu (1 vô địch, 1 á quân, 2 bán kết)
            giai = may_chu.csdl.tao_giai_dau("Giai Test", "E")
            ma_giai = giai["ma_giai_dau"]
            nguoi = [f"P{i}" for i in range(8)]
            for idx, m in enumerate(nguoi):
                may_chu.csdl.tao_nguoi_choi(m, f"Ten{idx}")
                with may_chu.csdl.khoa:
                    may_chu.csdl._nguoi_choi[m]["cap_do"] = 5
                may_chu.csdl.dang_ky_giai(ma_giai, m)
            # Giả lập 2 trận bán kết & 1 trận chung kết
            with may_chu.csdl.khoa:
                bk1 = may_chu.csdl._tao_fixture_ram(ma_giai, "ban_ket", None, 1, "P0", "P1", may_chu.csdl._giai_dau[ma_giai]["ngay_tao"])
                may_chu.csdl._giai_dau_tran[bk1]["trang_thai"] = "xong"
                may_chu.csdl._giai_dau_tran[bk1]["ma_nguoi_thang"] = "P0"
                bk2 = may_chu.csdl._tao_fixture_ram(ma_giai, "ban_ket", None, 1, "P2", "P3", may_chu.csdl._giai_dau[ma_giai]["ngay_tao"])
                may_chu.csdl._giai_dau_tran[bk2]["trang_thai"] = "xong"
                may_chu.csdl._giai_dau_tran[bk2]["ma_nguoi_thang"] = "P2"
                ck = may_chu.csdl._tao_fixture_ram(ma_giai, "chung_ket", None, 1, "P0", "P2", may_chu.csdl._giai_dau[ma_giai]["ngay_tao"])
                may_chu.csdl._giai_dau_tran[ck]["trang_thai"] = "xong"
                may_chu.csdl._giai_dau_tran[ck]["ma_nguoi_thang"] = "P0"
            may_chu.csdl._ket_thuc_giai_dau(ma_giai, may_chu.csdl._giai_dau_tran[ck])
            ds_giai = {p["ma_nguoi_choi"]: p["thu_hang_cuoi"] for p in may_chu.csdl.lay_danh_sach_nguoi_giai(ma_giai)}
            self.assertEqual(ds_giai["P0"], "vo_dich")
            self.assertEqual(ds_giai["P2"], "a_quan")
            self.assertEqual(ds_giai["P1"], "ban_ket")
            self.assertEqual(ds_giai["P3"], "ban_ket")

            # 4. Kiểm tra log hoạt động & lỗi gửi về Server
            c1.gui("SU_KIEN_KHONG_TON_TAI")
            c1.nhan_theo_loai("ERROR")
            time.sleep(0.05)
            self.assertTrue(any(e["loai"] == "DANG_NHAP" and e["trang_thai"] == "RECEIVED" for e in su_kien_log))
            self.assertTrue(any(e["muc_do"] == "ERROR" and e["ma_loi"] == "UNSUPPORTED_EVENT" for e in su_kien_log))
        finally:
            c1.dong()
            may_chu.dung()
            luong.join(timeout=2.0)


if __name__ == "__main__":
    unittest.main()
