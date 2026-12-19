# may_khach/ket_noi_mang.py
# Tầng mạng Máy khách: dùng trực tiếp 4-byte framing từ dung_chung.giao_thuc của nhóm,
# chuẩn gói tin JSON theo dung_chung/dinh_dang_goi_tin.md (request_id, type, data, session_token).

import json
import os
import queue
import socket
import tempfile
import threading
import time
import uuid
from typing import Any, Dict, Optional

from dung_chung.giao_thuc import (
    ConnectionClosedError,
    FramingError,
    receive_message,
    send_message,
)

# --- Tham số kết nối & luật tốc độ ---
HOST_MAC_DINH = "127.0.0.1"
PORT_MAC_DINH = 5000            # Khớp cổng mặc định trong kiem_thu/client_echo.py

KICH_THUOC_BAN_CO = 19          # Bàn cờ 19x19 (tọa độ 0..18)
THOI_GIAN_CHO_NUOC_DI_S = 2.5   # Tối thiểu 2,5 giây / nước đi
THOI_GIAN_CHO_CHAT_S = 5.0      # Tối đa 1 tin nhắn / 5 giây
DO_DAI_TIN_NHAN_TOI_DA = 300    # Tối đa 300 ký tự
CHU_KY_HEARTBEAT_S = 5.0        # Gửi PING mỗi 5 giây

# --- Mã loại gói tin (type) Máy khách -> Máy chủ ---
LOAI_ECHO = "ECHO"                              # Kiểm thử thông mạng với server_echo.py
LOAI_PING = "PING"
LOAI_PONG = "PONG"
LOAI_DANG_NHAP = "DANG_NHAP"                    # N01.1
LOAI_DANG_KY = "DANG_KY"                        # Đăng ký tài khoản
LOAI_KHOI_PHUC_PHIEN = "KHOI_PHUC_PHIEN"        # N01.5
LOAI_DOI_TEN = "DOI_TEN"                        # N02.3
LOAI_CHOI_VOI_MAY = "CHOI_VOI_MAY"              # N01.4
LOAI_TAO_PHONG = "TAO_PHONG"                    # N02.1
LOAI_VAO_PHONG = "VAO_PHONG"                    # N02.2
LOAI_TIM_TRAN = "TIM_TRAN"                      # N03.1 (thuong) / N04.1 (xep_hang)
LOAI_HUY_TIM_TRAN = "HUY_TIM_TRAN"              # N03.3
LOAI_LAY_BXH = "LAY_BANG_XEP_HANG"              # N04.3
LOAI_LAY_PHONG_DANG_DAU = "LAY_PHONG_DANG_DAU"  # N05.1
LOAI_XEM_DAU = "XEM_DAU"                        # N05.2
LOAI_THOAT_XEM = "THOAT_XEM"                    # N05.3
LOAI_LAY_GIAI_DAU = "LAY_GIAI_DAU"              # N06.1 / N06.3
LOAI_DANG_KY_GIAI = "DANG_KY_GIAI"              # N06.1
LOAI_HUY_DK_GIAI = "HUY_DANG_KY_GIAI"           # N06.2
LOAI_VAO_TRAN_GIAI = "VAO_TRAN_GIAI"            # N06.4
LOAI_SAN_SANG = "SAN_SANG"                      # N07.1
LOAI_CHON_QUAN = "CHON_QUAN"                    # N07.2
LOAI_CHON_THOI_GIAN = "CHON_THOI_GIAN"          # N07.3
LOAI_DANH_CO = "DANH_CO"                        # N08.1
LOAI_GUI_CHAT = "TRO_CHUYEN"                    # N09.1
LOAI_CHOI_LAI = "CHOI_LAI"                      # N09.3
LOAI_PHAN_HOI_CHOI_LAI = "PHAN_HOI_CHOI_LAI"    # N09.3: Đồng ý / từ chối chơi lại
LOAI_ROI_PHONG = "ROI_PHONG"                    # N09.4

# --- Mã loại gói tin (type) Máy chủ -> Máy khách ---
SV_ECHO_RESULT = "ECHO_RESULT"
SV_DANG_NHAP_OK = "DANG_NHAP_RESULT"
SV_DANG_KY_OK = "DANG_KY_RESULT"
SV_KHOI_PHUC_OK = "KHOI_PHUC_PHIEN_RESULT"
SV_DOI_TEN_OK = "DOI_TEN_RESULT"
SV_TRANG_THAI_PHONG = "TRANG_THAI_PHONG"
SV_BAT_DAU_TRAN = "BAT_DAU_TRAN"
SV_CAP_NHAT_BAN_CO = "CAP_NHAT_BAN_CO"
SV_CAP_NHAT_DONG_HO = "CAP_NHAT_DONG_HO"
SV_KET_THUC_TRAN = "KET_THUC_TRAN"
SV_TIN_NHAN_MOI = "TIN_NHAN_MOI"
SV_DS_KHAN_GIA = "DANH_SACH_KHAN_GIA"
SV_DS_PHONG_DANG_DAU = "PHONG_DANG_DAU_RESULT"
SV_DU_LIEU_BXH = "BANG_XEP_HANG_RESULT"
SV_DU_LIEU_GIAI = "GIAI_DAU_RESULT"
SV_DOI_THU_ROT_MANG = "DOI_THU_MAT_KET_NOI"
SV_DOI_THU_KET_NOI_LAI = "DOI_THU_KET_NOI_LAI"
SV_THONG_BAO = "THONG_BAO"
SV_CAP_NHAT_HO_SO = "CAP_NHAT_HO_SO"
SV_DE_NGHI_CHOI_LAI = "DE_NGHI_CHOI_LAI"
SV_LOI = "ERROR"

FILE_PHIEN_CUC_BO = os.path.join(tempfile.gettempdir(), "caro_multiplayer_session.json")


class KetNoiMangClient:
    """Quản lý TCP Socket đa luồng và đồng bộ gói tin theo dung_chung/giao_thuc.py."""

    def __init__(self, hang_doi_su_kien: queue.Queue):
        self.hang_doi = hang_doi_su_kien
        self.sock: Optional[socket.socket] = None
        self.dang_ket_noi: bool = False
        self.khoa_gui = threading.Lock()

        self.session_token: Optional[str] = self.doc_token_cuc_bo()
        self.rtt_ms: Optional[float] = None
        self._thoi_diem_gui: Dict[str, float] = {}

        self._luong_nhan: Optional[threading.Thread] = None
        self._luong_ping: Optional[threading.Thread] = None
        self._dung_co = threading.Event()

    def luu_token_cuc_bo(self, token: str, ten_hien_thi: str = "") -> None:
        self.session_token = token
        try:
            with open(FILE_PHIEN_CUC_BO, "w", encoding="utf-8") as f:
                json.dump({"session_token": token, "ten_hien_thi": ten_hien_thi}, f, ensure_ascii=False)
        except OSError:
            pass

    def doc_token_cuc_bo(self) -> Optional[str]:
        if not os.path.exists(FILE_PHIEN_CUC_BO):
            return None
        try:
            with open(FILE_PHIEN_CUC_BO, "r", encoding="utf-8") as f:
                return json.load(f).get("session_token")
        except (OSError, json.JSONDecodeError):
            return None

    def ket_noi(
        self,
        host: str = HOST_MAC_DINH,
        port: int = PORT_MAC_DINH,
        timeout: float = 5.0,
        bat_heartbeat: bool = True,
    ) -> bool:
        self.ngat_ket_noi(thong_bao_ui=False)
        try:
            s = socket.create_connection((host, port), timeout=timeout)
            s.settimeout(None)
            self.sock = s
            self.dang_ket_noi = True
            self._dung_co.clear()

            self._luong_nhan = threading.Thread(target=self._vong_lap_nhan, daemon=True)
            self._luong_nhan.start()

            if bat_heartbeat:
                self._luong_ping = threading.Thread(target=self._vong_lap_heartbeat, daemon=True)
                self._luong_ping.start()

            self.hang_doi.put({"type": "_TRANG_THAI_KET_NOI", "status": "SUCCESS", "data": {"connected": True}})
            return True
        except OSError as loi:
            self.dang_ket_noi = False
            self.hang_doi.put({
                "type": "_TRANG_THAI_KET_NOI",
                "status": "ERROR",
                "data": {"connected": False},
                "error": {"code": "CONNECT_FAILED", "message": f"Không kết nối được Máy chủ ({host}:{port}): {loi}"},
            })
            return False

    def ngat_ket_noi(self, thong_bao_ui: bool = True) -> None:
        self._dung_co.set()
        self.dang_ket_noi = False
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
        if thong_bao_ui:
            self.hang_doi.put({"type": "_TRANG_THAI_KET_NOI", "status": "SUCCESS", "data": {"connected": False}})

    def gui_goi_tin(self, loai: str, du_lieu: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """Đóng gói chuẩn {request_id, type, data, [session_token]} và gửi qua dung_chung.giao_thuc."""
        if not self.dang_ket_noi or not self.sock:
            self.hang_doi.put({
                "type": SV_LOI,
                "status": "ERROR",
                "data": {},
                "error": {"code": "NOT_CONNECTED", "message": "Chưa kết nối tới Máy chủ TCP."},
            })
            return None

        req_id = str(uuid.uuid4())
        goi: Dict[str, Any] = {
            "request_id": req_id,
            "type": loai,
            "data": du_lieu or {},
        }
        if self.session_token and loai not in (LOAI_DANG_NHAP, LOAI_DANG_KY, LOAI_ECHO):
            goi["session_token"] = self.session_token

        try:
            self._thoi_diem_gui[req_id] = time.perf_counter()
            with self.khoa_gui:
                send_message(self.sock, goi)
            return req_id
        except (FramingError, OSError) as loi:
            self._thoi_diem_gui.pop(req_id, None)
            self.ngat_ket_noi(thong_bao_ui=True)
            self.hang_doi.put({
                "type": SV_LOI,
                "status": "ERROR",
                "data": {},
                "error": {"code": "SEND_FAILED", "message": f"Lỗi gửi gói tin: {loi}"},
            })
            return None

    def _vong_lap_nhan(self) -> None:
        while not self._dung_co.is_set() and self.sock:
            try:
                goi = receive_message(self.sock)
                req_id = goi.get("request_id")
                if req_id and req_id in self._thoi_diem_gui:
                    t0 = self._thoi_diem_gui.pop(req_id)
                    self.rtt_ms = round((time.perf_counter() - t0) * 1000, 1)
                    self.hang_doi.put({"type": "_CAP_NHAT_RTT", "status": "SUCCESS", "data": {"rtt_ms": self.rtt_ms}})

                if goi.get("type") == LOAI_PONG:
                    continue

                self.hang_doi.put(goi)
            except (ConnectionClosedError, FramingError, OSError):
                break
        if not self._dung_co.is_set():
            self.ngat_ket_noi(thong_bao_ui=True)

    def _vong_lap_heartbeat(self) -> None:
        while not self._dung_co.wait(CHU_KY_HEARTBEAT_S):
            if not self.dang_ket_noi:
                break
            self.gui_goi_tin(LOAI_PING, {"thoi_gian_gui": time.time()})