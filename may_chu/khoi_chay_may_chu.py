"""Điểm khởi chạy Máy chủ TCP Caro Multiplayer (Giai đoạn 2: Phiên, Sảnh, Ghép trận FIFO, Khán giả)."""

import argparse
import os
import socket
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from dung_chung.giao_thuc import ConnectionClosedError, FramingError, receive_message, send_message
from dung_chung.hang_so import (
    HOST_MAC_DINH,
    LOAI_CHON_QUAN,
    LOAI_CHON_THOI_GIAN,
    LOAI_CHOI_VOI_MAY,
    LOAI_DANH_CO,
    LOAI_DANG_NHAP,
    LOAI_DANG_KY_GIAI,
    LOAI_DOI_TEN,
    LOAI_ECHO,
    LOAI_HUY_TIM_TRAN,
    LOAI_KHOI_PHUC_PHIEN,
    LOAI_LAY_PHONG_DANG_DAU,
    LOAI_LAY_BXH,
    LOAI_LAY_GIAI_DAU,
    LOAI_PING,
    LOAI_PONG,
    LOAI_ROI_PHONG,
    LOAI_SAN_SANG,
    LOAI_TAO_PHONG,
    LOAI_THOAT_XEM,
    LOAI_GUI_CHAT,
    LOAI_CHOI_LAI,
    LOAI_HUY_DK_GIAI,
    LOAI_VAO_TRAN_GIAI,
    LOAI_TIM_TRAN,
    LOAI_VAO_PHONG,
    LOAI_XEM_DAU,
    PORT_MAC_DINH,
    SU_KIEN_KHONG_CAN_PHIEN,
    SV_DANG_NHAP_OK,
    SV_DOI_TEN_OK,
    SV_DOI_THU_KET_NOI_LAI,
    SV_DOI_THU_ROT_MANG,
    SV_DS_PHONG_DANG_DAU,
    SV_ECHO_RESULT,
    SV_KHOI_PHUC_OK,
    SV_BAT_DAU_TRAN,
    SV_CAP_NHAT_BAN_CO,
    SV_CAP_NHAT_DONG_HO,
    SV_DU_LIEU_BXH,
    SV_DU_LIEU_GIAI,
    SV_KET_THUC_TRAN,
    SV_TIN_NHAN_MOI,
    THOI_GIAN_KHOI_PHUC_S,
    tao_loi,
    tao_phan_hoi,
)
from may_chu.ket_noi_csdl import KhoDuLieu
from may_chu.xu_ly_tran_dau import XuLyTranDau
from may_chu.bot_caro import BotCaro
from may_chu.quan_ly_phien import LoiNghiepVu, QuanLyPhien
from may_chu.sanh_va_ghep_tran import QuanLySanhVaGhepTran
from may_chu.giai_doan_4 import QuanLyGiaiDau4
from may_chu.giai_doan_4 import QuanLyRankXP4


class MayChuCaro:
    """Máy chủ TCP đa luồng xử lý kết nối và điều phối sự kiện Giai đoạn 2."""

    def __init__(self, host: str = HOST_MAC_DINH, port: int = PORT_MAC_DINH, in_memory: Optional[bool] = None) -> None:
        self.host = host
        self.port = port
        self.csdl = KhoDuLieu(buoc_in_memory=in_memory)
        self.phien = QuanLyPhien(self.csdl)
        self.sanh = QuanLySanhVaGhepTran(self.csdl)
        self.xu_ly_tran_dau = XuLyTranDau(BotCaro())
        self.rank_xp = QuanLyRankXP4(self.csdl)
        self._choi_lai: Dict[str, set[str]] = {}
        self._tran_gan_nhat: Dict[str, str] = {}
        self._quan_ly_giai = QuanLyGiaiDau4()
        self._giai_theo_bac: Dict[str, Any] = {}
        self._tran_giai: Dict[str, Dict[str, Any]] = {}
        self._doi_vao_tran_giai: Dict[str, set[str]] = {}
        self._lan_chat: Dict[str, float] = {}
        self._dung_dong_ho = threading.Event()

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
            threading.Thread(target=self._cap_nhat_dong_ho, daemon=True).start()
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
        self._dung_dong_ho.set()
        if self._server_sock:
            try:
                self._server_sock.close()
            except OSError:
                pass

    def _cap_nhat_dong_ho(self) -> None:
        while not self._dung_dong_ho.wait(1.0):
            self._xu_ly_het_han_vao_tran_giai()
            for tran in list(self.sanh._tran.values()):
                for nguoi_nhan, loai, du_lieu in self.xu_ly_tran_dau.cap_nhat_dong_ho_1_giay(tran):
                    if loai == SV_KET_THUC_TRAN:
                        tran.ket_qua = du_lieu.get("ket_qua")
                    self._gui_toi_nguoi_choi(nguoi_nhan, loai, du_lieu)
                if tran.trang_thai == "ket_thuc":
                    self._ghi_nhan_ket_qua_tran(tran)

    def _xu_ly_het_han_vao_tran_giai(self) -> None:
        now = time.monotonic()
        for ma_cap, info in list(self._tran_giai.items()):
            if info.get("dang_dau") or len(info["cho"]) != 1 or now - info.get("cho_luc", now) < THOI_GIAN_KHOI_PHUC_S:
                continue
            nguoi_thang = next(iter(info["cho"]))
            giai = info["giai"]
            self._tran_giai.pop(ma_cap, None)
            if info["vong"] == "vong_bang":
                self._quan_ly_giai.ghi_vong_bang(giai, info["a"], info["b"], nguoi_thang)
            else:
                self._quan_ly_giai.ghi_ket_qua_loai_truc_tiep(giai, nguoi_thang)
            self._lap_lich_giai(giai)
            self._phat_du_lieu_giai(giai)

    def _ghi_nhan_ket_qua_tran(self, tran) -> None:
        with self._khoa_quan_ly:
            if getattr(tran, "_da_ghi_nhan_ket_qua", False):
                return
            tran._da_ghi_nhan_ket_qua = True
        self._tran_gan_nhat[tran.nguoi_choi_x] = tran.ma_tran
        if tran.nguoi_choi_o:
            self._tran_gan_nhat[tran.nguoi_choi_o] = tran.ma_tran
        if tran.ket_qua in ("X_THANG", "O_THANG") and tran.nguoi_choi_o:
            thang = tran.nguoi_choi_x if tran.ket_qua == "X_THANG" else tran.nguoi_choi_o
            thua = tran.nguoi_choi_o if tran.ket_qua == "X_THANG" else tran.nguoi_choi_x
            try:
                if tran.che_do == "xep_hang":
                    self.rank_xp.them(thang)
                    self.rank_xp.them(thua)
                    self.rank_xp.tinh(tran.ma_tran, thang, thua)
                    self.csdl.cap_nhat_thong_ke_tran_xep_hang(thang, thua)
                else:
                    self.csdl.cap_nhat_ket_qua_tran(thang, thua)
            except Exception as loi:
                print(f"[KET_QUA] Khong luu duoc thong ke tran {tran.ma_tran}: {loi}")
        giai_info = self._tran_giai.pop(tran.ma_tran, None)
        if giai_info:
            giai, vong, a, b = giai_info["giai"], giai_info["vong"], giai_info["a"], giai_info["b"]
            thang = tran.nguoi_choi_x if tran.ket_qua == "X_THANG" else tran.nguoi_choi_o if tran.ket_qua == "O_THANG" else None
            if thang:
                if vong == "vong_bang":
                    self._quan_ly_giai.ghi_vong_bang(giai, a, b, thang)
                else:
                    self._quan_ly_giai.ghi_ket_qua_loai_truc_tiep(giai, thang)
            elif vong == "vong_bang":
                self._quan_ly_giai.ghi_vong_bang(giai, a, b, "HOA")
            else:
                ma_moi = str(uuid.uuid4())
                self._tran_giai[ma_moi] = {"giai": giai, "vong": vong, "a": a, "b": b, "cho": set()}
            self._lap_lich_giai(giai)
            self._phat_du_lieu_giai(giai)

    def _lap_lich_giai(self, giai) -> None:
        """Tao cap dau vong ke tiep sau khi ket qua vong truoc da day du."""
        if giai.vong == "vong_bang" and len(giai.ket_qua) == 0:
            for bang in (giai.bang_a, giai.bang_b):
                for i, a in enumerate(bang):
                    for b in bang[i + 1:]:
                        ma = str(uuid.uuid4())
                        self._tran_giai[ma] = {"giai": giai, "vong": "vong_bang", "a": a, "b": b, "cho": set()}
        if giai.vong == "ban_ket" and not any(x["giai"] is giai and x["vong"] == "ban_ket" for x in self._tran_giai.values()):
            for a, b in self._quan_ly_giai.vao_ban_ket(giai):
                ma = str(uuid.uuid4())
                self._tran_giai[ma] = {"giai": giai, "vong": "ban_ket", "a": a, "b": b, "cho": set()}
        if giai.vong == "chung_ket" and giai.chung_ket and not any(x["giai"] is giai and x["vong"] == "chung_ket" for x in self._tran_giai.values()):
            a, b = giai.chung_ket
            ma = str(uuid.uuid4())
            self._tran_giai[ma] = {"giai": giai, "vong": "chung_ket", "a": a, "b": b, "cho": set()}

    def _du_lieu_giai(self, giai, nguoi_choi: Optional[str] = None) -> Dict[str, Any]:
        def bang(ds):
            return [{"ten_hien_thi": (self.csdl.lay_nguoi_choi(p) or {}).get("ten_hien_thi", p), "ma_nguoi_choi": p, "diem_bang": giai.diem.get(p, 0), "hang_trong_bang": i, "so_tran_thang": 0, "so_tran_thua": 0, "thoi_gian_da_dung_ms": 0} for i, p in enumerate(sorted(ds, key=lambda x: (-giai.diem.get(x, 0), x)), 1)]
        cho = next((ma for ma, info in self._tran_giai.items() if not info.get("dang_dau") and info["giai"] is giai and nguoi_choi in (info["a"], info["b"])), None)
        return {"ma_giai_dau": giai.ma_giai, "ten_giai": f"Giai dau hang {getattr(giai, 'bac_xep_hang', 'E')}", "bac_xep_hang": getattr(giai, "bac_xep_hang", "E"), "trang_thai": giai.vong, "so_nguoi_dang_ky": len(giai.nguoi_choi), "bang_a": bang(giai.bang_a), "bang_b": bang(giai.bang_b), "ma_tran_giai_cho": cho}

    def _phat_du_lieu_giai(self, giai) -> None:
        for ma in giai.nguoi_choi:
            self._gui_toi_nguoi_choi(ma, SV_DU_LIEU_GIAI, self._du_lieu_giai(giai, ma))

    def _xu_ly_giai_dau(self, sock, loai: str, du_lieu: Dict[str, Any], ma_nguoi_choi: str, ma_yeu_cau: Optional[str]) -> None:
        ho_so = self.csdl.lay_nguoi_choi(ma_nguoi_choi) or {}
        bac = ho_so.get("bac_xep_hang", "E")
        if loai == LOAI_HUY_DK_GIAI:
            giai = next((g for g in self._giai_theo_bac.values() if g.ma_giai == du_lieu.get("ma_giai_dau")), None)
            if not giai:
                raise LoiNghiepVu("TOURNAMENT_NOT_FOUND", "Khong tim thay giai dau.")
            self._quan_ly_giai.huy_dang_ky(giai, ma_nguoi_choi)
            self._gui_toi_socket(sock, tao_phan_hoi(SV_DU_LIEU_GIAI, self._du_lieu_giai(giai, ma_nguoi_choi), ma_yeu_cau))
            self._phat_du_lieu_giai(giai)
            return

        giai = self._giai_theo_bac.get(bac)
        if giai and giai.vong == "ket_thuc" and loai == LOAI_DANG_KY_GIAI:
            giai = None
        if not giai and loai in (LOAI_LAY_GIAI_DAU, LOAI_DANG_KY_GIAI):
            giai = self._quan_ly_giai.tao(str(uuid.uuid4()))
            giai.bac_xep_hang = bac
            self._giai_theo_bac[bac] = giai

        if loai == LOAI_DANG_KY_GIAI:
            if int(ho_so.get("cap_do", 1)) < 5:
                raise LoiNghiepVu("LEVEL_TOO_LOW", "Can dat cap do 5 de dang ky giai.")
            if not giai:
                raise LoiNghiepVu("TOURNAMENT_NOT_FOUND", "Chua co giai dang mo cho bac nay.")
            self._quan_ly_giai.dang_ky(giai, ma_nguoi_choi)
            self._lap_lich_giai(giai)
            self._gui_toi_socket(sock, tao_phan_hoi(SV_DU_LIEU_GIAI, self._du_lieu_giai(giai, ma_nguoi_choi), ma_yeu_cau))
            self._phat_du_lieu_giai(giai)
            return

        if loai == LOAI_LAY_GIAI_DAU:
            data = self._du_lieu_giai(giai, ma_nguoi_choi) if giai else {"ma_giai_dau": None, "ten_giai": "Chua co giai", "bac_xep_hang": bac, "trang_thai": "dang_ky", "so_nguoi_dang_ky": 0, "bang_a": [], "bang_b": [], "ma_tran_giai_cho": None}
            self._gui_toi_socket(sock, tao_phan_hoi(SV_DU_LIEU_GIAI, data, ma_yeu_cau))
            return

        if loai == LOAI_VAO_TRAN_GIAI:
            ma_cap = du_lieu.get("ma_tran_giai")
            info = self._tran_giai.get(ma_cap)
            if not info or ma_nguoi_choi not in (info["a"], info["b"]):
                raise LoiNghiepVu("TOURNAMENT_MATCH_NOT_FOUND", "Khong tim thay cap dau dang cho cua ban.")
            info["cho"].add(ma_nguoi_choi)
            info.setdefault("cho_luc", time.monotonic())
            doi_thu = info["b"] if info["a"] == ma_nguoi_choi else info["a"]
            if doi_thu not in info["cho"]:
                self._gui_toi_socket(sock, tao_phan_hoi("VAO_TRAN_GIAI_RESULT", {"dang_cho_doi_thu": True}, ma_yeu_cau))
                self._gui_toi_nguoi_choi(doi_thu, "THONG_BAO", {"noi_dung": "Doi thu dang cho ban vao tran giai."})
                return
            ds_bat_dau = self.sanh.bat_dau_tran_giai(info["a"], info["b"])
            self._tran_giai.pop(ma_cap, None)
            ma_tran = ds_bat_dau[0][2]["ma_tran"]
            self._tran_giai[ma_tran] = {**info, "cho": set(), "ma_cap": ma_cap, "dang_dau": True}
            self._phat_danh_sach_thong_diep(ds_bat_dau, ma_yeu_cau, ma_nguoi_choi)
            return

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
        ma_tran = self.sanh._tran_cua_nguoi.get(ma_nguoi_choi)
        tran = self.sanh._tran.get(ma_tran) if ma_tran else None
        thong_diep = self.sanh.xu_ly_het_han_khoi_phuc(ma_nguoi_choi)
        self._phat_danh_sach_thong_diep(thong_diep)
        if tran and tran.trang_thai == "ket_thuc":
            self._ghi_nhan_ket_qua_tran(tran)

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

            if loai == LOAI_DANG_NHAP:
                ket_qua = self.phien.dang_nhap(du_lieu.get("ten_hien_thi", ""), sock)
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

            if loai == LOAI_CHOI_VOI_MAY:
                cap_do = {1: "de", 2: "trung_binh", 3: "kho"}.get(du_lieu.get("ma_bot"), "trung_binh")
                self._phat_danh_sach_thong_diep(self.sanh.choi_voi_may(ma_nguoi_choi, cap_do), ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_DANH_CO:
                ma_tran = du_lieu.get("ma_tran")
                tran = self.sanh._tran.get(ma_tran)
                if not tran:
                    raise LoiNghiepVu("MATCH_NOT_FOUND", "Khong tim thay tran dau.")
                expected = du_lieu.get("phien_ban_ky_vong")
                if expected is not None and expected != tran.phien_ban:
                    raise LoiNghiepVu("STALE_BOARD", "Ban co da thay doi; hay cap nhat truoc khi danh.")
                ds = self.xu_ly_tran_dau.danh_co(tran, ma_nguoi_choi, du_lieu.get("dong"), du_lieu.get("cot"), getattr(tran, "cap_do_bot", "trung_binh"))
                for _, loai_phan_hoi, data_phan_hoi in ds:
                    if loai_phan_hoi == SV_KET_THUC_TRAN:
                        tran.ket_qua = data_phan_hoi.get("ket_qua")
                self._phat_danh_sach_thong_diep(ds, ma_yeu_cau, ma_nguoi_choi)
                if tran.trang_thai == "ket_thuc":
                    self._ghi_nhan_ket_qua_tran(tran)
                return

            if loai == LOAI_GUI_CHAT:
                noi_dung = du_lieu.get("noi_dung")
                if not isinstance(noi_dung, str) or not noi_dung.strip() or len(noi_dung) > 300:
                    raise LoiNghiepVu("INVALID_CHAT", "Tin nhan phai co 1-300 ky tu.")
                ma_tran = du_lieu.get("ma_tran")
                tran = self.sanh._tran.get(ma_tran)
                if not tran or ma_nguoi_choi not in (tran.nguoi_choi_x, tran.nguoi_choi_o) or tran.trang_thai != "dang_choi":
                    raise LoiNghiepVu("NOT_IN_MATCH", "Ban khong o trong tran dang choi nay.")
                bay_gio = time.monotonic()
                if bay_gio - self._lan_chat.get(ma_nguoi_choi, 0) < 5:
                    raise LoiNghiepVu("RATE_LIMITED", "Moi tin nhan can cach nhau 5 giay.")
                self._lan_chat[ma_nguoi_choi] = bay_gio
                goi_chat = {"ma_tran": ma_tran, "ten_nguoi_gui": (self.csdl.lay_nguoi_choi(ma_nguoi_choi) or {}).get("ten_hien_thi", "?"), "noi_dung": noi_dung.strip()}
                for nguoi in (tran.nguoi_choi_x, tran.nguoi_choi_o):
                    if nguoi:
                        self._gui_toi_nguoi_choi(nguoi, SV_TIN_NHAN_MOI, goi_chat)
                return

            if loai == LOAI_CHOI_LAI:
                ma_tran_cu = self._tran_gan_nhat.get(ma_nguoi_choi)
                tran_cu = self.sanh._tran.get(ma_tran_cu)
                if not tran_cu or tran_cu.trang_thai != "ket_thuc" or not tran_cu.nguoi_choi_o:
                    raise LoiNghiepVu("MATCH_NOT_FOUND", "Khong co tran vua ket thuc de choi lai.")
                doi_thu = tran_cu.nguoi_choi_o if tran_cu.nguoi_choi_x == ma_nguoi_choi else tran_cu.nguoi_choi_x
                da_san_sang = self._choi_lai.setdefault(ma_tran_cu, set())
                da_san_sang.add(ma_nguoi_choi)
                if doi_thu not in da_san_sang:
                    self._gui_toi_nguoi_choi(doi_thu, "THONG_BAO", {"noi_dung": "Doi thu muon choi lai; bam Choi lai de dong y."})
                    self._gui_toi_socket(sock, tao_phan_hoi("CHOI_LAI_RESULT", {"dang_cho_doi_thu": True}, ma_yeu_cau))
                    return
                self._choi_lai.pop(ma_tran_cu, None)
                self._tran_gan_nhat.pop(tran_cu.nguoi_choi_x, None)
                self._tran_gan_nhat.pop(tran_cu.nguoi_choi_o, None)
                self._phat_danh_sach_thong_diep(self.sanh.bat_dau_choi_lai(tran_cu), ma_yeu_cau, ma_nguoi_choi)
                return

            if loai == LOAI_LAY_BXH:
                danh_sach = self.csdl.lay_bang_xep_hang()
                ban_than = self.csdl.lay_nguoi_choi(ma_nguoi_choi) or {}
                hang = next((dict(p) for p in danh_sach if p["ma_nguoi_choi"] == ma_nguoi_choi), dict(ban_than))
                if hang and "thu_hang" not in hang:
                    hang["thu_hang"] = self.csdl.lay_thu_hang(ma_nguoi_choi)
                self._gui_toi_socket(sock, tao_phan_hoi(SV_DU_LIEU_BXH, {"danh_sach": danh_sach, "ban_than": hang}, ma_yeu_cau))
                return

            if loai in (LOAI_LAY_GIAI_DAU, LOAI_DANG_KY_GIAI, LOAI_HUY_DK_GIAI, LOAI_VAO_TRAN_GIAI):
                self._xu_ly_giai_dau(sock, loai, du_lieu, ma_nguoi_choi, ma_yeu_cau)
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
        except ValueError as loi:
            self._gui_toi_socket(sock, tao_loi("INVALID_REQUEST", str(loi), ma_yeu_cau))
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
