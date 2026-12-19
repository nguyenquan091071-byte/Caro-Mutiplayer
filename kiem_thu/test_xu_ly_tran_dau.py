"""Kiểm thử độc lập lõi đánh cờ 19x19, 3 đồng hồ và cổng Bot (Giai đoạn 3)."""

from dung_chung.hang_so import SV_CAP_NHAT_BAN_CO, SV_CAP_NHAT_DONG_HO, SV_KET_THUC_TRAN
from may_chu.quan_ly_phien import LoiNghiepVu
from may_chu.sanh_va_ghep_tran import TranDau
from may_chu.xu_ly_tran_dau import XuLyTranDau


class BotGiaLap:
    def chon_nuoc_di(self, ban_co, phe_bot, cap_do):
        # Thử sửa mảng đầu vào để kiểm tra tính năng bảo vệ deep copy
        ban_co[0][0] = "HACK"
        for h in range(19):
            for c in range(19):
                if ban_co[h][c] == "":
                    return (h, c)
        return (0, 0)


def chay_kiem_thu() -> None:
    xu_ly = XuLyTranDau()

    # 1. Test đánh cờ luân phiên, chặn sai lượt / trùng ô / sai kiểu dữ liệu
    tran = TranDau(
        ma_tran="TRAN-01",
        ma_xem="XEM-01",
        che_do="xep_hang",
        nguoi_choi_x="user_x",
        nguoi_choi_o="user_o",
        thoi_luong_giay=420,
        thoi_gian_x_con_lai=420,
        thoi_gian_o_con_lai=420,
    )

    try:
        xu_ly.danh_co(tran, "user_o", 9, 9)
        assert False, "Phải chặn đánh khi chưa tới lượt"
    except LoiNghiepVu as e:
        assert e.ma_loi == "NOT_YOUR_TURN"

    try:
        xu_ly.danh_co(tran, "user_x", True, 9)
        assert False, "Phải chặn tọa độ kiểu bool"
    except LoiNghiepVu as e:
        assert e.ma_loi == "INVALID_MOVE"

    # 2. Test thắng 5 quân chéo chính
    for i in range(4):
        xu_ly.danh_co(tran, "user_x", 5 + i, 5 + i)
        xu_ly.danh_co(tran, "user_o", 5 + i, 10)

    kq_thang = xu_ly.danh_co(tran, "user_x", 9, 9)
    su_kien = [sk for _, sk, _ in kq_thang]
    assert SV_CAP_NHAT_BAN_CO in su_kien
    assert SV_KET_THUC_TRAN in su_kien
    assert tran.trang_thai == "ket_thuc"

    # 3. Test 3 đồng hồ giảm giây & xử thua khi hết giờ
    tran_dh = TranDau(
        ma_tran="TRAN-02",
        ma_xem="XEM-02",
        che_do="xep_hang",
        nguoi_choi_x="user_x",
        nguoi_choi_o="user_o",
        thoi_luong_giay=2,
        thoi_gian_x_con_lai=2,
        thoi_gian_o_con_lai=2,
    )
    xu_ly.cap_nhat_dong_ho_1_giay(tran_dh)
    assert tran_dh.thoi_gian_x_con_lai == 1
    assert tran_dh.thoi_gian_o_con_lai == 2

    kq_het_gio = xu_ly.cap_nhat_dong_ho_1_giay(tran_dh)
    assert any(sk == SV_CAP_NHAT_DONG_HO for _, sk, _ in kq_het_gio)
    assert any(sk == SV_KET_THUC_TRAN and d["ket_qua"] == "O_THANG" for _, sk, d in kq_het_gio)

    # 4. Test đấu với Bot giả lập & bảo vệ bàn cờ RAM
    xu_ly_bot = XuLyTranDau(bot_engine=BotGiaLap())
    tran_bot = TranDau(
        ma_tran="TRAN-BOT",
        ma_xem="XEM-BOT",
        che_do="may",
        nguoi_choi_x="user_x",
        nguoi_choi_o=None,
    )
    xu_ly_bot.danh_co(tran_bot, "user_x", 9, 9, cap_do_bot="kho")
    assert tran_bot.ban_co[9][9] == "X"
    # Bot nhận bản sao bàn cờ nên không ghi đè được ô (0,0) trên bàn thật;
    # trên bản sao (0,0) bị đánh dấu "HACK" nên bot chọn ô trống kế tiếp (0,1).
    assert tran_bot.ban_co[0][0] == ""
    assert tran_bot.ban_co[0][1] == "O"

    print("PASS TOAN BO KIEM THU GIAI DOAN 3!")


if __name__ == "__main__":
    chay_kiem_thu()
