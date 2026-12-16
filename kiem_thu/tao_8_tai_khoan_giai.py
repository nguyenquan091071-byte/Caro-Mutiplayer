"""Tạo 8 tài khoản thử nghiệm hạng E, cấp 5 bằng MySQL."""

import secrets
import sys
import uuid

from may_chu.ket_noi_csdl import KhoDuLieu
from may_chu.quan_ly_phien import _bam_mat_khau


def main() -> None:
    csdl = KhoDuLieu()
    if not csdl.dung_mysql:
        raise RuntimeError("Không kết nối được MySQL; kiểm tra .env và schema trước khi chạy.")

    tai_khoan = []
    for so in range(1, 9):
        ten_dang_nhap = f"caro_demo{so:02d}"
        ten_hien_thi = f"NguoiChoi{so:02d}"
        if csdl.tim_tai_khoan(ten_dang_nhap) or csdl.tim_nguoi_choi_theo_ten(ten_hien_thi):
            raise RuntimeError(
                f"Tên đăng nhập hoặc tên hiển thị đã tồn tại: {ten_dang_nhap}/{ten_hien_thi}"
            )
        mat_khau = secrets.token_urlsafe(18)
        muoi = secrets.token_hex(16)
        tai_khoan.append(
            (
                str(uuid.uuid4()),
                ten_dang_nhap,
                ten_hien_thi,
                _bam_mat_khau(mat_khau, muoi),
                muoi,
                mat_khau,
            )
        )

    with csdl.ket_noi() as conn:
        cur = conn.cursor()
        try:
            for ma, user, ten, digest, muoi, _ in tai_khoan:
                cur.execute(
                    """
                    INSERT INTO nguoi_choi
                        (ma_nguoi_choi, ten_hien_thi, bac_xep_hang, diem_xep_hang,
                         diem_kinh_nghiem, cap_do, so_tran_thang, so_tran_thua)
                    VALUES (%s, %s, 'E', 0, 400, 5, 0, 0)
                    """,
                    (ma, ten),
                )
                cur.execute(
                    """
                    INSERT INTO tai_khoan
                        (ma_nguoi_choi, ten_dang_nhap, mat_khau_bam, muoi_bam)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (ma, user, digest, muoi),
                )
        finally:
            cur.close()

    print("Đã tạo 8 tài khoản hạng E, cấp 5. Lưu thông tin đăng nhập:")
    for _, user, ten, _, _, mat_khau in tai_khoan:
        print(f"{user}\t{mat_khau}\t({ten})")


if __name__ == "__main__":
    try:
        main()
    except Exception as loi:
        print(f"Lỗi tạo tài khoản: {loi}", file=sys.stderr)
        raise
