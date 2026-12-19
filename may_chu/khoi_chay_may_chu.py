"""Điểm khởi chạy Máy chủ TCP Caro Multiplayer (Giai đoạn 2-4: Phiên, Sảnh, Ghép trận, Đánh cờ, Bot, BXH, Giải đấu)."""

import argparse
from datetime import datetime
import os
import socket
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from dung_chung.giao_thuc import ConnectionClosedError, FramingError, receive_message, send_message
from dung_chung.hang_so import (
    HOST_MAC_DINH,
    LOAI_CHOI_LAI,
    LOAI_CHOI_VOI_MAY,
    LOAI_CHON_QUAN,
    LOAI_CHON_THOI_GIAN,
    LOAI_DANH_CO,
    LOAI_DANG_KY,
    LOAI_DANG_KY_GIAI,
    LOAI_DANG_NHAP,
    LOAI_DOI_TEN,
    LOAI_ECHO,
    LOAI_GUI_CHAT,
    LOAI_HUY_DANG_KY_GIAI,
    LOAI_HUY_TIM_TRAN,
    LOAI_KHOI_PHUC_PHIEN,
    LOAI_LAY_BXH,
    LOAI_LAY_GIAI_DAU,
    LOAI_LAY_PHONG_DANG_DAU,
    LOAI_PING,
    LOAI_PHAN_HOI_CHOI_LAI,
    LOAI_PONG,
    LOAI_ROI_PHONG,
    LOAI_SAN_SANG,
    LOAI_TAO_PHONG,
    LOAI_THOAT_XEM,
    LOAI_TIM_TRAN,
    LOAI_VAO_PHONG,
    LOAI_VAO_TRAN_GIAI,
    LOAI_XEM_DAU,
    PORT_MAC_DINH,
    SU_KIEN_KHONG_CAN_PHIEN,
    SV_DANG_NHAP_OK,
    SV_DANG_KY_OK,
    SV_CAP_NHAT_HO_SO,
    SV_DOI_TEN_OK,
    SV_DOI_THU_KET_NOI_LAI,
    SV_DOI_THU_ROT_MANG,
    SV_DS_PHONG_DANG_DAU,
    SV_DU_LIEU_BXH,
    SV_DU_LIEU_GIAI,
    SV_ECHO_RESULT,
    SV_KET_THUC_TRAN,
    SV_KHOI_PHUC_OK,
    SV_THONG_BAO,
    THOI_GIAN_KHOI_PHUC_S,
    tao_loi,
    tao_phan_hoi,
)
from may_chu.bao_mat_va_ket_noi import BaoMatVaKetNoi, LoiGoiTin
from may_chu.bot_caro import BotCaro
from may_chu.giai_doan_4 import GiaiDoan4
from may_chu.ket_noi_csdl import KhoDuLieu
from may_chu.quan_ly_phien import LoiNghiepVu, QuanLyPhien
from may_chu.sanh_va_ghep_tran import QuanLySanhVaGhepTran
from may_chu.xu_ly_tran_dau import XuLyTranDau


class MayChuCaro:
    """Máy chủ TCP đa luồng xử lý kết nối và điều phối sự kiện Giai đoạn 2."""

    def __init__(
        self,
        host: str = HOST_MAC_DINH,
        port: int = PORT_MAC_DINH,
        in_memory: Optional[bool] = None,
        on_su_kien: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self.host = host
        self.port = port
        self.on_su_kien = on_su_kien
        self.csdl = KhoDuLieu(buoc_in_memory=in_memory)
        self.phien = QuanLyPhien(self.csdl)
        self.sanh = QuanLySanhVaGhepTran(self.csdl)
        # Giai đoạn 3: lõi đánh cờ 19x19 + Bot 3 cấp độ
        self.xu_ly_tran = XuLyTranDau(bot_engine=BotCaro())
        # Giai đoạn 4: BXH, Rank/XP, giải đấu, chơi lại
        self.giai_doan_4 = GiaiDoan4(self.csdl, self.sanh, self.phien)
        # Bộ lọc bảo mật: rate limit, idempotency, kiểm tra cấu trúc gói tin
        self.bao_mat = BaoMatVaKetNoi()
        # Thread-local ghi lại phản hồi gửi về client (phục vụ idempotency)
        self._tls = threading.local()

        self._khoa_gui_sock: Dict[socket.socket, threading.Lock] = {}
        self._khoa_quan_ly = threading.Lock()
        self._server_sock: Optional[socket.socket] = None
        self._dang_chay = False
        self.port_thuc_te: Optional[int] = None
        self._dia_chi_sock: Dict[socket.socket, str] = {}

    def _ghi_log(
        self,
        muc_do: str,
        nguon: str,
        loai: str,
        trang_thai: str,
        chi_tiet: str,
        ma_loi: str = "",
    ) -> None:
        if self.on_su_kien is None:
            return
        try:
            self.on_su_kien(
                {
                    "thoi_gian": datetime.now().strftime("%H:%M:%S"),
                    "muc_do": muc_do,
                    "nguon": nguon,
                    "loai": loai,
                    "trang_thai": trang_thai,
                    "chi_tiet": chi_tiet,
                    "ma_loi": ma_loi,
                }
            )
        except Exception:
            pass

    def _mo_ta_nguon(self, sock: socket.socket, ma_nguoi_choi: Optional[str] = None) -> str:
        addr = self._dia_chi_sock.get(sock, "?")
        if ma_nguoi_choi:
            hs = self.csdl.lay_nguoi_choi(ma_nguoi_choi)
            if hs:
                return f"{hs.get('ten_hien_thi', '?')} ({addr})"
        return addr

    def lay_thong_ke(self) -> Dict[str, Any]:
        """Trả về thống kê tức thời cho Giao diện Server."""
        with self._khoa_quan_ly:
            so_ket_noi = len(self._khoa_gui_sock)
        with self.sanh._khoa:
            ds_phong = [
                {
                    "ma_phong": p.ma_phong,
                    "so_nguoi": len(p.thanh_vien),
                    "trang_thai": p.trang_thai,
                }
                for p in self.sanh._phong.values()
            ]
            ds_tran = [
                {
                    "ma_tran": t.ma_tran[:8],
                    "che_do": t.che_do,
                    "trang_thai": t.trang_thai,
                    "phien_ban": t.phien_ban,
                }
                for t in self.sanh._tran.values()
                if t.trang_thai in ("dang_choi", "tam_dung")
            ]
        return {
            "so_ket_noi": so_ket_noi,
            "so_phong": len(ds_phong),
            "so_tran": len(ds_tran),
            "ds_phong": ds_phong,
            "ds_tran": ds_tran,
        }

    def khoi_chay(self) -> None:
        # Đảm bảo log tiếng Việt không làm crash luồng khi stdout bị pipe (cp1252)
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")
                except Exception:
                    pass
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((self.host, self.port))
            srv.listen(64)
            self._server_sock = srv
            self.port_thuc_te = srv.getsockname()[1]
            self._dang_chay = True
            che_do_db = "MySQL Pool" if self.csdl.dung_mysql else "RAM nội bộ"
            print(f"[MAY_CHU] Đang lắng nghe tại {self.host}:{self.port_thuc_te} ({che_do_db})")
            self._ghi_log("INFO", "SERVER", "SERVER_START", "SUCCESS", f"Lắng nghe tại {self.host}:{self.port_thuc_te} ({che_do_db})")

            # Luồng nền: đồng bộ 3 đồng hồ mỗi 1 giây cho mọi trận đang diễn ra
            luong_dong_ho = threading.Thread(target=self._vong_lap_dong_ho, daemon=True)
            luong_dong_ho.start()

            while self._dang_chay:
                try:
                    client_sock, dia_chi = srv.accept()
                except OSError:
                    break
                with self._khoa_quan_ly:
                    self._khoa_gui_sock[client_sock] = threading.Lock()
                    self._dia_chi_sock[client_sock] = f"{dia_chi[0]}:{dia_chi[1]}"
                luong = threading.Thread(
                    target=self._xu_ly_client,
                    args=(client_sock, dia_chi),
                    daemon=True,
                )
                luong.start()

    def dung(self) -> None:
        self._dang_chay = False
        self._ghi_log("INFO", "SERVER", "SERVER_STOP", "SUCCESS", "Máy chủ đã dừng.")
        if self._server_sock:
            try:
                self._server_sock.close()
            except OSError:
                pass

    # --- Luồng đồng hồ nền (MOD-03) ---
    def _vong_lap_dong_ho(self) -> None:
        while self._dang_chay:
            time.sleep(1.0)
            try:
                self._tick_dong_ho()
            except Exception as loi:
                print(f"[MAY_CHU] Lỗi luồng đồng hồ: {loi}")

    def _tick_dong_ho(self) -> None:
        for tran in self.sanh.lay_danh_sach_tran_dang_dau():
            if tran.thoi_luong_giay is None:
                continue
            try:
                thong_diep = self.xu_ly_tran.cap_nhat_dong_ho_1_giay(tran)
            except Exception as loi:
                print(f"[MAY_CHU] Lỗi cập nhật đồng hồ {tran.ma_tran}: {loi}")
                continue
            if thong_diep:
                self._phat_danh_sach_thong_diep(thong_diep)
                self._sau_khi_phat_thong_diep(thong_diep)

    def _sau_khi_phat_thong_diep(self, thong_diep: List[Tuple[str, str, Dict[str, Any]]]) -> None:
        """Hook sau khi phát thông điệp: cập nhật Rank/XP, dọn chỉ mục trận, đẩy hồ sơ & tiến triển giải đấu."""
        da_xu_ly: set = set()
        for _ma, loai, du_lieu in thong_diep:
            if loai == SV_KET_THUC_TRAN and isinstance(du_lieu, dict):
                ma_tran = du_lieu.get("ma_tran")
                if not ma_tran or ma_tran in da_xu_ly:
                    continue
                da_xu_ly.add(ma_tran)
                tran = self.sanh.lay_tran_theo_ma(ma_tran)
                try:
                    self.xu_ly_tran.don_dep_tran(ma_tran)
                    self.giai_doan_4.xu_ly_ket_thuc_tran(du_lieu)
                    self.sanh.don_dep_sau_ket_thuc(ma_tran)
                    if tran:
                        for ma_nc in (tran.nguoi_choi_x, tran.nguoi_choi_o):
                            if ma_nc:
                                hs_moi = self.csdl.lay_nguoi_choi(ma_nc)
                                if hs_moi:
                                    self._gui_toi_nguoi_choi(ma_nc, SV_CAP_NHAT_HO_SO, hs_moi)
                except Exception as loi:
                    print(f"[MAY_CHU] Lỗi xử lý kết thúc trận: {loi}")

    def _gui_toi_socket(self, sock: socket.socket, goi: Dict[str, Any]) -> None:
        with self._khoa_quan_ly:
            khoa = self._khoa_gui_sock.get(sock)
        if not khoa:
            return
        try:
            with khoa:
                send_message(sock, goi)
            # Ghi lại phản hồi để idempotency có thể replay khi client retry
            ghi = getattr(self._tls, "ghi_phan_hoi", None)
            if ghi is not None and sock is getattr(self._tls, "sock_yeu_cau", None):
                ghi.append(goi)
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
        addr = f"{dia_chi[0]}:{dia_chi[1]}"
        print(f"[MAY_CHU] Client kết nối: {addr}")
        self._ghi_log("INFO", addr, "KET_NOI", "SUCCESS", "Client kết nối TCP mới.")
        try:
            while True:
                goi = receive_message(sock)
                self._xu_ly_goi_tin(sock, goi)
        except FramingError as loi:
            self._ghi_log("ERROR", addr, "FRAMING", "ERROR", f"Lỗi framing gói tin: {loi}", "FRAMING_ERROR")
        except (ConnectionClosedError, OSError):
            pass
        finally:
            self._don_dep_ngat_ket_noi(sock, dia_chi)

    def _don_dep_ngat_ket_noi(self, sock: socket.socket, dia_chi: Tuple[str, int]) -> None:
        ma_nguoi_choi = self.phien.go_ket_noi(sock)
        nguon = self._mo_ta_nguon(sock, ma_nguoi_choi)
        with self._khoa_quan_ly:
            self._khoa_gui_sock.pop(sock, None)
            self._dia_chi_sock.pop(sock, None)
        try:
            sock.close()
        except OSError:
            pass

        if ma_nguoi_choi:
            doi_thu, thong_diep = self.sanh.xu_ly_mat_ket_noi(ma_nguoi_choi)
            self._phat_danh_sach_thong_diep(thong_diep)
            self._sau_khi_phat_thong_diep(thong_diep)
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
        self._ghi_log("INFO", nguon, "NGAT_KET_NOI", "SUCCESS", "Client đã ngắt kết nối.")

    def _khi_het_han_khoi_phuc(self, ma_nguoi_choi: str) -> None:
        thong_diep = self.sanh.xu_ly_het_han_khoi_phuc(ma_nguoi_choi)
        self._phat_danh_sach_thong_diep(thong_diep)
        self._sau_khi_phat_thong_diep(thong_diep)

    def _xu_ly_goi_tin(self, sock: socket.socket, goi: Dict[str, Any]) -> None:
        """Cổng nhận gói tin: kiểm tra cấu trúc → xác thực phiên → idempotency → dispatch nghiệp vụ."""
        # 1. Kiểm tra kích thước/định dạng JSON & cấu trúc gói tin
        try:
            goi = self.bao_mat.kiem_tra_cau_truc(goi)
        except LoiGoiTin as loi:
            req_id = goi.get("request_id") if isinstance(goi, dict) else None
            loai_tam = str(goi.get("type", "?")) if isinstance(goi, dict) else "?"
            self._ghi_log("ERROR", self._mo_ta_nguon(sock), loai_tam, "ERROR", loi.thong_diep, loi.ma_loi)
            self._gui_toi_socket(sock, tao_loi(loi.ma_loi, loi.thong_diep, req_id))
            return

        ma_yeu_cau = goi["request_id"]
        loai = goi["type"]
        du_lieu = goi["data"]

        # 2. Xác thực phiên cho các sự kiện cần phiên
        ma_nguoi_choi: Optional[str] = None
        if loai not in SU_KIEN_KHONG_CAN_PHIEN:
            try:
                ma_nguoi_choi = self.phien.xac_thuc_phien(goi.get("session_token"))
                self.phien.gan_ket_noi(ma_nguoi_choi, sock)
            except LoiNghiepVu as loi:
                self._ghi_log("ERROR", self._mo_ta_nguon(sock), loai, "ERROR", loi.thong_diep, loi.ma_loi)
                self._gui_toi_socket(sock, tao_loi(loi.ma_loi, loi.thong_diep, ma_yeu_cau))
                return

        nguon = self._mo_ta_nguon(sock, ma_nguoi_choi)
        self._ghi_log("INFO", nguon, loai, "RECEIVED", f"data={du_lieu}")

        # 3. Idempotency: lọc trùng request_id (chỉ với sự kiện cần phiên)
        if ma_nguoi_choi:
            req = self.bao_mat.bat_dau_request(ma_nguoi_choi, goi)
            if req.trang_thai == "da_xu_ly":
                self._gui_toi_socket(sock, req.phan_hoi_cache)
                return
            if req.trang_thai == "dang_xu_ly":
                self._gui_toi_socket(sock, tao_loi("REQUEST_IN_PROGRESS", "Yêu cầu đang được xử lý.", ma_yeu_cau))
                return
            if req.trang_thai == "xung_dot":
                self._gui_toi_socket(sock, tao_loi("REQUEST_CONFLICT", "request_id đã dùng cho yêu cầu khác.", ma_yeu_cau))
                return
            if req.trang_thai == "qua_tai":
                self._gui_toi_socket(sock, tao_loi("SERVER_BUSY", "Máy chủ đang quá tải, vui lòng thử lại.", ma_yeu_cau))
                return
            # trang_thai == "moi" → xử lý nghiệp vụ và ghi cache phản hồi
            self._tls.ghi_phan_hoi = []
            self._tls.sock_yeu_cau = sock
            try:
                self._dieu_phoi_goi_tin(sock, goi, ma_nguoi_choi, ma_yeu_cau, loai, du_lieu)
            finally:
                ds_ghi = getattr(self._tls, "ghi_phan_hoi", None)
                phan_hoi = ds_ghi[-1] if ds_ghi else tao_phan_hoi("OK", {}, ma_yeu_cau)
                self.bao_mat.hoan_tat_request(ma_nguoi_choi, ma_yeu_cau, phan_hoi)
                self._tls.ghi_phan_hoi = None
                self._tls.sock_yeu_cau = None
            return

        # Sự kiện không cần phiên: dispatch trực tiếp
        self._dieu_phoi_goi_tin(sock, goi, ma_nguoi_choi, ma_yeu_cau, loai, du_lieu)

    def _dieu_phoi_goi_tin(
        self,
        sock: socket.socket,
        goi: Dict[str, Any],
        ma_nguoi_choi: Optional[str],
        ma_yeu_cau: str,
        loai: str,
        du_lieu: Dict[str, Any],
    ) -> None:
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
                    ma_nc = ket_qua["nguoi_choi"]["ma_nguoi_choi"]
                    trang_thai_cu, doi_thu = self.sanh.lay_trang_thai_khi_khoi_phuc(ma_nc)
                    if trang_thai_cu:
                        tran_kp = self.sanh.lay_tran_cua_nguoi(ma_nc)
                        if tran_kp:
                            self.xu_ly_tran.tiep_tuc_sau_khoi_phuc(tran_kp)
                    ket_qua["phong_hoac_tran"] = trang_thai_cu
                    self._gui_toi_socket(sock, tao_phan_hoi(SV_DANG_NHAP_OK, ket_qua, ma_yeu_cau))
                    if doi_thu:
                        self._gui_toi_nguoi_choi(doi_thu, SV_DOI_THU_KET_NOI_LAI, {})
                    return
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DANG_NHAP_OK, ket_qua, ma_yeu_cau))
                return

            if loai == LOAI_KHOI_PHUC_PHIEN:
                token = du_lieu.get("khoa_phien") or goi.get("session_token") or ""
                ket_qua, _ = self.phien.khoi_phuc_phien(token, sock)
                ma_nguoi_choi = ket_qua["nguoi_choi"]["ma_nguoi_choi"]
                trang_thai_cu, doi_thu = self.sanh.lay_trang_thai_khi_khoi_phuc(ma_nguoi_choi)
                tran_khoi_phuc = self.sanh.lay_tran_cua_nguoi(ma_nguoi_choi)
                if tran_khoi_phuc:
                    self.xu_ly_tran.tiep_tuc_sau_khoi_phuc(tran_khoi_phuc)
                ket_qua["phong_hoac_tran"] = trang_thai_cu
                self._gui_toi_socket(sock, tao_phan_hoi(SV_KHOI_PHUC_OK, ket_qua, ma_yeu_cau))
                if doi_thu:
                    self._gui_toi_nguoi_choi(doi_thu, SV_DOI_THU_KET_NOI_LAI, {})
                return

            # --- Giai đoạn 3 & 4: đánh cờ, Bot, chat, BXH, giải đấu, chơi lại ---
            if loai in (LOAI_DANH_CO, LOAI_GUI_CHAT):
                self._kiem_tra_quyen_va_trang_thai(goi, ma_nguoi_choi, loai, du_lieu)
                self._kiem_tra_rate_limit(ma_nguoi_choi, loai)

            if loai == LOAI_CHOI_VOI_MAY:
                cap_do = du_lieu.get("cap_do_bot", du_lieu.get("ma_bot", "trung_binh"))
                thong_diep = self.sanh.choi_voi_may(ma_nguoi_choi, cap_do)
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_DANH_CO:
                tran = self.sanh.lay_tran_cua_nguoi(ma_nguoi_choi)
                if tran is None or tran.trang_thai != "dang_choi":
                    raise LoiNghiepVu("NOT_IN_MATCH", "Bạn không trong trận đấu nào.")
                thong_diep = self.xu_ly_tran.danh_co(
                    tran,
                    ma_nguoi_choi,
                    du_lieu.get("dong"),
                    du_lieu.get("cot"),
                    getattr(tran, "cap_do_bot", "trung_binh"),
                )
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                self._sau_khi_phat_thong_diep(thong_diep)
                return

            if loai == LOAI_GUI_CHAT:
                thong_diep = self.sanh.gui_chat(
                    ma_nguoi_choi,
                    du_lieu.get("ma_tran"),
                    du_lieu.get("ma_phong"),
                    du_lieu.get("noi_dung", ""),
                )
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_CHOI_LAI:
                thong_diep = self.giai_doan_4.choi_lai(
                    ma_nguoi_choi, du_lieu.get("ma_phong"), du_lieu.get("ma_tran")
                )
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_PHAN_HOI_CHOI_LAI:
                thong_diep = self.giai_doan_4.phan_hoi_choi_lai(
                    ma_nguoi_choi,
                    du_lieu.get("ma_tran"),
                    du_lieu.get("ma_phong"),
                    bool(du_lieu.get("dong_y", False)),
                )
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_LAY_BXH:
                kq = self.giai_doan_4.lay_bang_xep_hang(ma_nguoi_choi)
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DU_LIEU_BXH, kq, ma_yeu_cau))
                return

            if loai == LOAI_LAY_GIAI_DAU:
                kq = self.giai_doan_4.lay_giai_dau(ma_nguoi_choi)
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DU_LIEU_GIAI, kq, ma_yeu_cau))
                return

            if loai == LOAI_DANG_KY_GIAI:
                kq = self.giai_doan_4.dang_ky_giai(ma_nguoi_choi, du_lieu.get("bac_xep_hang"))
                self._gui_toi_socket(sock, tao_phan_hoi(SV_THONG_BAO, kq, ma_yeu_cau))
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DU_LIEU_GIAI, self.giai_doan_4.lay_giai_dau(ma_nguoi_choi), ma_yeu_cau))
                return

            if loai == LOAI_HUY_DANG_KY_GIAI:
                kq = self.giai_doan_4.huy_dang_ky_giai(ma_nguoi_choi, du_lieu.get("ma_giai_dau"))
                self._gui_toi_socket(sock, tao_phan_hoi(SV_THONG_BAO, kq, ma_yeu_cau))
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DU_LIEU_GIAI, self.giai_doan_4.lay_giai_dau(ma_nguoi_choi), ma_yeu_cau))
                return

            if loai == LOAI_VAO_TRAN_GIAI:
                thong_diep = self.giai_doan_4.vao_tran_giai(ma_nguoi_choi, du_lieu.get("ma_tran_giai"))
                self._phat_danh_sach_thong_diep(thong_diep, ma_yeu_cau, ma_nguoi_choi)
                return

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
                self._sau_khi_phat_thong_diep(thong_diep)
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

            self._ghi_log("ERROR", self._mo_ta_nguon(sock, ma_nguoi_choi), loai, "ERROR", f"Sự kiện '{loai}' chưa được hỗ trợ.", "UNSUPPORTED_EVENT")
            self._gui_toi_socket(
                sock,
                tao_loi("UNSUPPORTED_EVENT", f"Sự kiện '{loai}' chưa được hỗ trợ.", ma_yeu_cau),
            )
        except LoiNghiepVu as loi:
            self._ghi_log("ERROR", self._mo_ta_nguon(sock, ma_nguoi_choi), loai, "ERROR", loi.thong_diep, loi.ma_loi)
            self._gui_toi_socket(sock, tao_loi(loi.ma_loi, loi.thong_diep, ma_yeu_cau))
        except LoiGoiTin as loi:
            self._ghi_log("ERROR", self._mo_ta_nguon(sock, ma_nguoi_choi), loai, "ERROR", loi.thong_diep, loi.ma_loi)
            self._gui_toi_socket(sock, tao_loi(loi.ma_loi, loi.thong_diep, ma_yeu_cau))
        except Exception as loi:
            self._ghi_log("ERROR", self._mo_ta_nguon(sock, ma_nguoi_choi), loai, "ERROR", f"Lỗi máy chủ: {loi}", "INTERNAL_ERROR")
            self._gui_toi_socket(sock, tao_loi("INTERNAL_ERROR", f"Lỗi máy chủ: {loi}", ma_yeu_cau))

    # --- Bộ lọc bảo mật (MOD-01) ---
    def _kiem_tra_quyen_va_trang_thai(
        self, goi: Dict[str, Any], ma_nguoi_choi: Optional[str], loai: str, du_lieu: Dict[str, Any]
    ) -> None:
        """Kiểm tra quyền/trạng thái thật cho DANH_CO (bỏ qua khi chưa có trận để nghiệp vụ báo lỗi)."""
        if loai != LOAI_DANH_CO or not ma_nguoi_choi:
            return
        tran = self.sanh.lay_tran_cua_nguoi(ma_nguoi_choi)
        if tran is None or tran.trang_thai != "dang_choi":
            return
        la_khan_gia = ma_nguoi_choi not in (tran.nguoi_choi_x, tran.nguoi_choi_o)
        phe = None if la_khan_gia else ("X" if tran.nguoi_choi_x == ma_nguoi_choi else "O")
        o_da_co_quan = None
        dong, cot = du_lieu.get("dong"), du_lieu.get("cot")
        if type(dong) is int and type(cot) is int and 0 <= dong < 19 and 0 <= cot < 19:
            o_da_co_quan = tran.ban_co[dong][cot] != ""
        ket_qua = self.bao_mat.kiem_tra_quyen_va_trang_thai(
            goi,
            ma_nguoi_choi=ma_nguoi_choi,
            la_khan_gia=la_khan_gia,
            phien_ban_hien_tai=tran.phien_ban,
            luot_hien_tai=tran.luot_hien_tai,
            phe_nguoi_choi=phe,
            o_da_co_quan=o_da_co_quan,
        )
        if not ket_qua.hop_le:
            raise LoiGoiTin(ket_qua.ma_loi, ket_qua.thong_diep)

    def _kiem_tra_rate_limit(self, ma_nguoi_choi: Optional[str], loai: str) -> None:
        ket_qua = self.bao_mat.kiem_tra_rate_limit(ma_nguoi_choi or "", loai)
        if not ket_qua.hop_le:
            raise LoiGoiTin(ket_qua.ma_loi, ket_qua.thong_diep)


def main() -> None:
    parser = argparse.ArgumentParser(description="Khởi chạy Máy chủ TCP Caro Multiplayer")
    parser.add_argument("--host", default=os.getenv("SERVER_HOST", HOST_MAC_DINH))
    parser.add_argument("--port", type=int, default=int(os.getenv("SERVER_PORT", str(PORT_MAC_DINH))))
    parser.add_argument("--in-memory", action="store_true", help="Chạy bằng RAM nội bộ không cần MySQL")
    parser.add_argument("--gui", action="store_true", help="Mở giao diện giám sát Máy chủ (Tkinter)")
    args = parser.parse_args()

    if args.gui:
        from may_chu.giao_dien_may_chu import GiaoDienMayChu

        GiaoDienMayChu(host=args.host, port=args.port, in_memory=args.in_memory).chay()
        return

    may_chu = MayChuCaro(host=args.host, port=args.port, in_memory=args.in_memory or None)
    try:
        may_chu.khoi_chay()
    except KeyboardInterrupt:
        print("\n[MAY_CHU] Đang dừng máy chủ...")
        may_chu.dung()


if __name__ == "__main__":
    main()
