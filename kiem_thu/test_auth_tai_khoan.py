import unittest

from may_chu.ket_noi_csdl import KhoDuLieu
from may_chu.khoi_chay_may_chu import MayChuCaro
from may_chu.quan_ly_phien import LoiNghiepVu, QuanLyPhien


class KiemThuTaiKhoan(unittest.TestCase):
    def setUp(self) -> None:
        self.csdl = KhoDuLieu(buoc_in_memory=True)
        self.phien = QuanLyPhien(self.csdl)

    def test_dang_ky_va_dang_nhap_bang_mat_khau(self) -> None:
        ket_qua = self.phien.dang_ky("demo_user", "MatKhau123", "NguoiChoi", object())

        self.assertEqual(ket_qua["nguoi_choi"]["ten_hien_thi"], "NguoiChoi")
        dang_nhap = self.phien.dang_nhap(
            sock=object(), ten_dang_nhap="DEMO_USER", mat_khau="MatKhau123"
        )
        self.assertEqual(
            dang_nhap["nguoi_choi"]["ma_nguoi_choi"],
            ket_qua["nguoi_choi"]["ma_nguoi_choi"],
        )

    def test_tu_choi_sai_mat_khau_va_ten_dang_nhap_trung(self) -> None:
        self.phien.dang_ky("demo_user", "MatKhau123", "NguoiChoi", object())

        with self.assertRaises(LoiNghiepVu):
            self.phien.dang_nhap(
                sock=object(), ten_dang_nhap="demo_user", mat_khau="SaiMatKhau"
            )
        with self.assertRaises(LoiNghiepVu):
            self.phien.dang_ky("DEMO_USER", "MatKhau456", "NguoiChoiKhac", object())

    def test_server_xu_ly_goi_dang_ky_tai_khoan(self) -> None:
        server = MayChuCaro(in_memory=True)
        phan_hoi = []
        server._gui_toi_socket = lambda _sock, goi: phan_hoi.append(goi)

        server._xu_ly_goi_tin(
            object(),
            {
                "request_id": "test-registration",
                "type": "DANG_KY",
                "data": {
                    "ten_dang_nhap": "demo_user",
                    "mat_khau": "MatKhau123",
                    "ten_hien_thi": "NguoiChoi",
                },
            },
        )

        self.assertEqual(phan_hoi[0]["type"], "DANG_KY_RESULT")
        self.assertEqual(phan_hoi[0]["status"], "SUCCESS")


if __name__ == "__main__":
    unittest.main()
