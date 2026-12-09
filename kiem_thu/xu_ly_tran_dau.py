import time
from may_chu.xu_ly_tran_dau import QuanLyTranDau, QUAN_X, QUAN_O


class BotGiaLap:
    def chon_nuoc_di(self, ban_co, quan_bot, cap_do):
        # Cố tình sửa thử ban_co để kiểm tra tính năng bảo vệ deep copy
        ban_co[0][0] = 99
        for h in range(19):
            for c in range(19):
                if ban_co[h][c] == 0:
                    return h, c
        return 0, 0


def chay_tat_ca_test():
    ql = QuanLyTranDau()

    # 1. Test chặn kiểu dữ liệu sai (bool) và đánh sai lượt
    ql.tao_tran_moi("P1", "u1", "u2")
    assert ql.xu_ly_nuoc_di("P1", "u1", True, 5)[0]["loi"] == "KIEU_TOA_DO_KHONG_HOP_LE"
    assert ql.xu_ly_nuoc_di("P1", "u2", 5, 5)[0]["loi"] == "CHUA_TOI_LUOT"

    # 2. Test thắng 5 quân liên tiếp
    for i in range(4):
        assert ql.xu_ly_nuoc_di("P1", "u1", 9, 5 + i)[0]["hop_le"] is True
        assert ql.xu_ly_nuoc_di("P1", "u2", 10, 5 + i)[0]["hop_le"] is True

    kq_thang = ql.xu_ly_nuoc_di("P1", "u1", 9, 9)[0]
    assert kq_thang["da_ket_thuc"] is True
    assert kq_thang["nguoi_thang"] == QUAN_X
    assert kq_thang["ly_do_ket_thuc"] == "DU_5_QUAN"

    # 3. Test đấu với Bot & bảo vệ ma trận RAM
    tran_bot = ql.tao_tran_moi("P_BOT", "u1", "BOT_1", la_dau_voi_bot=True, cap_do_bot=2)
    phan_hoi = ql.xu_ly_nuoc_di("P_BOT", "u1", 9, 9, bot_engine=BotGiaLap())
    assert len(phan_hoi) == 2
    assert tran_bot.ban_co[0][0] == QUAN_O  # Không bị dính giá trị 99 từ BotGiaLap

    # 4. Test quét hết giờ tự động
    tran_timeout = ql.tao_tran_moi("P_TIME", "u1", "u2")
    tran_timeout.dong_ho.gioi_han_luot = 0.05
    time.sleep(0.08)
    ds_het_gio = ql.quet_het_gio_tat_ca_tran()
    assert len(ds_het_gio) == 1
    assert ds_het_gio[0]["nguoi_thang"] == QUAN_O
    assert ds_het_gio[0]["nuoc_vua_danh"] is None

    print("PASS TOAN BO 4 BAI KIEM THU!")


if __name__ == "__main__":
    chay_tat_ca_test()
