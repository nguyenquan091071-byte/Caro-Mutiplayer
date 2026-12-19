"""Điểm khởi chạy Máy chủ TCP Caro Multiplayer (Giai đoạn 2: Phiên, Sảnh, Ghép trận FIFO, Khán giả)."""

import argparse
import os
import socket
import threading
from typing import Any, Dict, List, Optional, Tuple

from dung_chung.giao_thuc import ConnectionClosedError, FramingError, receive_message, send_message
from dung_chung.hang_so import (
    HOST_MAC_DINH,
    LOAI_CHON_QUAN,
    LOAI_CHON_THOI_GIAN,
    LOAI_DANG_KY,
    LOAI_DANG_NHAP,
    LOAI_DOI_TEN,
    LOAI_ECHO,
    LOAI_HUY_TIM_TRAN,
    LOAI_KHOI_PHUC_PHIEN,
    LOAI_LAY_PHONG_DANG_DAU,
    LOAI_PING,
    LOAI_PONG,
    LOAI_ROI_PHONG,
    LOAI_SAN_SANG,
    LOAI_TAO_PHONG,
    LOAI_THOAT_XEM,
    LOAI_TIM_TRAN,
    LOAI_VAO_PHONG,
    LOAI_XEM_DAU,
    PORT_MAC_DINH,
    SU_KIEN_KHONG_CAN_PHIEN,
    SV_DANG_NHAP_OK,
    SV_DANG_KY_OK,
    SV_DOI_TEN_OK,
    SV_DOI_THU_KET_NOI_LAI,
    SV_DOI_THU_ROT_MANG,
    SV_DS_PHONG_DANG_DAU,
    SV_ECHO_RESULT,
    SV_KHOI_PHUC_OK,
    THOI_GIAN_KHOI_PHUC_S,
    tao_loi,
    tao_phan_hoi,
)
from may_chu.ket_noi_csdl import KhoDuLieu
from may_chu.quan_ly_phien import LoiNghiepVu, QuanLyPhien
from may_chu.sanh_va_ghep_tran import QuanLySanhVaGhepTran


class MayChuCaro:
    """Máy chủ TCP đa luồng xử lý kết nối và điều phối sự kiện Giai đoạn 2."""

    def __init__(self, host: str = HOST_MAC_DINH, port: int = PORT_MAC_DINH, in_memory: Optional[bool] = None) -> None:
        self.host = host
        self.port = port
        self.csdl = KhoDuLieu(buoc_in_memory=in_memory)
        self.phien = QuanLyPhien(self.csdl)
        self.sanh = QuanLySanhVaGhepTran(self.csdl)

        self._khoa_gui_sock: Dict[socket.socket, threading.Lock] = {}
        self._khoa_quan_ly = threading.Lock()
        self._server_sock: Optional[socket.socket] = None
        self._dang_chay = False

    def khoi_chay(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((self.host, self.port))
            srv.listen(64)
            self._server_sock = srv
            self._dang_chay = True
            che_do_db = "MySQL Pool" if self.csdl.dung_mysql else "RAM nội bộ"
            print(f"[MAY_CHU] Đang lắng nghe tại {self.host}:{self.port} ({che_do_db})")

            while self._dang_chay:
                try:
                    client_sock, dia_chi = srv.accept()
                except OSError:
                    break
                with self._khoa_quan_ly:
                    self._khoa_gui_sock[client_sock] = threading.Lock()
                luong = threading.Thread(
                    target=self._xu_ly_client,
                    args=(client_sock, dia_chi),
                    daemon=True,
                )
                luong.start()

    def dung(self) -> None:
        self._dang_chay = False
        if self._server_sock:
            try:
                self._server_sock.close()
            except OSError:
                pass

    def _gui_toi_socket(self, sock: socket.socket, goi: Dict[str, Any]) -> None:
        with self._khoa_quan_ly:
            khoa = self._khoa_gui_sock.get(sock)
        if not khoa:
            return
        try:
            with khoa:
                send_message(sock, goi)
        except (FramingError, OSError):
            pass

    def _gui_toi_nguoi_choi(
        self,
        ma_nguoi_choi: str,
        loai: str,
        du_lieu: Dict[str, Any],
        ma_yeu_cau: Optional[str] = None,
    ) -> None:
        sock = self.phien.lay_ket_noi(ma_nguoi_choi)
        if sock:
            self._gui_toi_socket(sock, tao_phan_hoi(loai, du_lieu, ma_yeu_cau))

    def _phat_danh_sach_thong_diep(
        self,
        danh_sach: List[Tuple[str, str, Dict[str, Any]]],
        ma_yeu_cau: Optional[str] = None,
        nguoi_yeu_cau: Optional[str] = None,
    ) -> None:
        for ma_nhan, loai, du_lieu in danh_sach:
            req_id = ma_yeu_cau if ma_nhan == nguoi_yeu_cau else None
            self._gui_toi_nguoi_choi(ma_nhan, loai, du_lieu, req_id)

    def _xu_ly_client(self, sock: socket.socket, dia_chi: Tuple[str, int]) -> None:
        print(f"[MAY_CHU] Client kết nối: {dia_chi[0]}:{dia_chi[1]}")
        try:
            while True:
                goi = receive_message(sock)
                self._xu_ly_goi_tin(sock, goi)
        except (ConnectionClosedError, FramingError, OSError):
            pass
        finally:
            self._don_dep_ngat_ket_noi(sock, dia_chi)

    def _don_dep_ngat_ket_noi(self, sock: socket.socket, dia_chi: Tuple[str, int]) -> None:
        ma_nguoi_choi = self.phien.go_ket_noi(sock)
        with self._khoa_quan_ly:
            self._khoa_gui_sock.pop(sock, None)
        try:
            sock.close()
        except OSError:
            pass

        if ma_nguoi_choi:
            doi_thu, thong_diep = self.sanh.xu_ly_mat_ket_noi(ma_nguoi_choi)
            self._phat_danh_sach_thong_diep(thong_diep)
            if doi_thu:
                self._gui_toi_nguoi_choi(
                    doi_thu,
                    SV_DOI_THU_ROT_MANG,
                    {"thoi_gian_cho_giay": THOI_GIAN_KHOI_PHUC_S},
                )
                self.phien.dat_hen_gio_mat_ket_noi(
                    ma_nguoi_choi,
                    self._khi_het_han_khoi_phuc,
                    THOI_GIAN_KHOI_PHUC_S,
                )
        print(f"[MAY_CHU] Client ngắt kết nối: {dia_chi[0]}:{dia_chi[1]}")

    def _khi_het_han_khoi_phuc(self, ma_nguoi_choi: str) -> None:
        thong_diep = self.sanh.xu_ly_het_han_khoi_phuc(ma_nguoi_choi)
        self._phat_danh_sach_thong_diep(thong_diep)

    def _xu_ly_goi_tin(self, sock: socket.socket, goi: Dict[str, Any]) -> None:
        ma_yeu_cau = goi.get("request_id")
        loai = goi.get("type")
        du_lieu = goi.get("data")
        if not isinstance(loai, str) or not loai:
            self._gui_toi_socket(sock, tao_loi("INVALID_REQUEST", "Thiếu trường type.", ma_yeu_cau))
            return
        if du_lieu is None:
            du_lieu = {}
        if not isinstance(du_lieu, dict):
            self._gui_toi_socket(sock, tao_loi("INVALID_REQUEST", "Trường data phải là JSON object.", ma_yeu_cau))
            return

        try:
            if loai == LOAI_ECHO:
                self._gui_toi_socket(sock, tao_phan_hoi(SV_ECHO_RESULT, goi, ma_yeu_cau))
                return

            if loai == LOAI_PING:
                self._gui_toi_socket(sock, tao_phan_hoi(LOAI_PONG, du_lieu, ma_yeu_cau))
                return

            if loai == LOAI_DANG_KY:
                ket_qua = self.phien.dang_ky(
                    du_lieu.get("ten_dang_nhap", ""),
                    du_lieu.get("mat_khau", ""),
                    du_lieu.get("ten_hien_thi", ""),
                    sock,
                )
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DANG_KY_OK, ket_qua, ma_yeu_cau))
                return

            if loai == LOAI_DANG_NHAP:
                ket_qua = self.phien.dang_nhap(
                    du_lieu.get("ten_hien_thi", ""),
                    sock,
                    ten_dang_nhap=du_lieu.get("ten_dang_nhap", ""),
                    mat_khau=du_lieu.get("mat_khau", ""),
                )
                if du_lieu.get("ten_dang_nhap"):
                    ma_nguoi_choi = ket_qua["nguoi_choi"]["ma_nguoi_choi"]
                    trang_thai_cu, doi_thu = self.sanh.lay_trang_thai_khi_khoi_phuc(ma_nguoi_choi)
                    ket_qua["phong_hoac_tran"] = trang_thai_cu
                    if doi_thu:
                        self._gui_toi_nguoi_choi(doi_thu, SV_DOI_THU_KET_NOI_LAI, {})
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DANG_NHAP_OK, ket_qua, ma_yeu_cau))
                return

            if loai == LOAI_KHOI_PHUC_PHIEN:
                token = du_lieu.get("khoa_phien") or goi.get("session_token") or ""
                ket_qua, _ = self.phien.khoi_phuc_phien(token, sock)
                ma_nguoi_choi = ket_qua["nguoi_choi"]["ma_nguoi_choi"]
                trang_thai_cu, doi_thu = self.sanh.lay_trang_thai_khi_khoi_phuc(ma_nguoi_choi)
                ket_qua["phong_hoac_tran"] = trang_thai_cu
                self._gui_toi_socket(sock, tao_phan_hoi(SV_KHOI_PHUC_OK, ket_qua, ma_yeu_cau))
                if doi_thu:
                    self._gui_toi_nguoi_choi(doi_thu, SV_DOI_THU_KET_NOI_LAI, {})
                return

            # Các sự kiện bên dưới bắt buộc có session_token hợp lệ
            if loai not in SU_KIEN_KHONG_CAN_PHIEN:
                ma_nguoi_choi = self.phien.xac_thuc_phien(goi.get("session_token"))
                self.phien.gan_ket_noi(ma_nguoi_choi, sock)
            else:
                ma_nguoi_choi = ""

            if loai == LOAI_DOI_TEN:
                ten_moi = du_lieu.get("ten_hien_thi_moi") or du_lieu.get("ten_hien_thi") or ""
                kq = self.phien.doi_ten(
                    ma_nguoi_choi,
                    ten_moi,
                    dang_tim_tran=self.sanh.dang_trong_hang_doi(ma_nguoi_choi),
                )
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DOI_TEN_OK, kq, ma_yeu_cau))
                return

            if loai == LOAI_TAO_PHONG:
                self._phat_danh_sach_thong_diep(self.sanh.tao_phong(ma_nguoi_choi), ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_VAO_PHONG:
                thong_diep = self.sanh.vao_phong(ma_nguoi_choi, du_lieu.get("ma_phong", ""))
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_CHON_QUAN:
                thong_diep = self.sanh.chon_quan(
                    ma_nguoi_choi,
                    du_lieu.get("ma_phong", ""),
                    du_lieu.get("phe_quan", ""),
                )
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_CHON_THOI_GIAN:
                thong_diep = self.sanh.chon_thoi_gian(
                    ma_nguoi_choi,
                    du_lieu.get("ma_phong", ""),
                    du_lieu.get("che_do_thoi_gian", "tu_do"),
                    du_lieu.get("thoi_luong_giay"),
                )
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_SAN_SANG:
                thong_diep = self.sanh.san_sang(
                    ma_nguoi_choi,
                    du_lieu.get("ma_phong", ""),
                    bool(du_lieu.get("da_san_sang", True)),
                )
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_ROI_PHONG:
                thong_diep = self.sanh.roi_phong(
                    ma_nguoi_choi,
                    du_lieu.get("ma_phong"),
                    du_lieu.get("ma_tran"),
                )
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                self._gui_toi_socket(sock, tao_phan_hoi("ROI_PHONG_RESULT", {}, ma_yeu_cau))
                return

            if loai == LOAI_TIM_TRAN:
                loai_hang_doi = du_lieu.get("loai_hang_doi", "thuong")
                thong_diep = self.sanh.tim_tran(ma_nguoi_choi, loai_hang_doi)
                if thong_diep:
                    self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                else:
                    self._gui_toi_socket(
                        sock,
                        tao_phan_hoi("TIM_TRAN_RESULT", {"loai_hang_doi": loai_hang_doi}, ma_yeu_cau),
                    )
                return

            if loai == LOAI_HUY_TIM_TRAN:
                self.sanh.huy_tim_tran(ma_nguoi_choi)
                self._gui_toi_socket(sock, tao_phan_hoi("HUY_TIM_TRAN_RESULT", {}, ma_yeu_cau))
                return

            if loai == LOAI_LAY_PHONG_DANG_DAU:
                ds = self.sanh.lay_phong_dang_dau()
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DS_PHONG_DANG_DAU, {"danh_sach": ds}, ma_yeu_cau))
                return

            if loai == LOAI_XEM_DAU:
                thong_diep = self.sanh.xem_dau(ma_nguoi_choi, du_lieu.get("ma_xem", ""))
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_THOAT_XEM:
                thong_diep = self.sanh.thoat_xem(ma_nguoi_choi, du_lieu.get("ma_tran"))
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                self._gui_toi_socket(sock, tao_phan_hoi("THOAT_XEM_RESULT", {}, ma_yeu_cau))
                return

            self._gui_toi_socket(
                sock,
                tao_loi("UNSUPPORTED_EVENT", f"Sự kiện '{loai}' chưa được hỗ trợ ở Giai đoạn 2.", ma_yeu_cau),
            )
        except LoiNghiepVu as loi:
            self._gui_toi_socket(sock, tao_loi(loi.ma_loi, loi.thong_diep, ma_yeu_cau))
        except Exception as loi:
            self._gui_toi_socket(sock, tao_loi("INTERNAL_ERROR", f"Lỗi máy chủ: {loi}", ma_yeu_cau))


def main() -> None:
    parser = argparse.ArgumentParser(description="Khởi chạy Máy chủ TCP Caro Multiplayer")
    parser.add_argument("--host", default=os.getenv("SERVER_HOST", HOST_MAC_DINH))
    parser.add_argument("--port", type=int, default=int(os.getenv("SERVER_PORT", str(PORT_MAC_DINH))))
    parser.add_argument("--in-memory", action="store_true", help="Chạy bằng RAM nội bộ không cần MySQL")
    args = parser.parse_args()

    may_chu = MayChuCaro(host=args.host, port=args.port, in_memory=args.in_memory or None)
    try:
        may_chu.khoi_chay()
    except KeyboardInterrupt:
        print("\n[MAY_CHU] Đang dừng máy chủ...")
        may_chu.dung()


if __name__ == "__main__":
    main()
