"""Bảo mật gói tin, chống gửi trùng và hỗ trợ reconnect cho Caro Multiplayer.

Giao thức tương thích với repository Caro-Mutiplayer:
    {
        "request_id": "UUID",
        "type": "DANH_CO",
        "session_token": "...",
        "data": {"ma_tran": "...", "dong": 9, "cot": 9,
                 "phien_ban_ky_vong": 0}
    }

Trách nhiệm của module:
- Kiểm tra cấu trúc gói tin sau khi dung_chung.giao_thuc đã decode JSON.
- Kiểm tra điều kiện hành động dựa trên trạng thái thật do Server truyền vào.
- Rate limit 1 nước đi/2,5 giây và 1 tin nhắn/5 giây.
- Chống xử lý trùng request_id, trả lại response cache khi retry.
- Ủy quyền reconnect cho QuanLyPhien đang có của nhóm (không tạo timer/session thứ hai).

Lưu ý bảo mật:
- Module KHÔNG tự xác thực token. Server phải gọi QuanLyPhien.xac_thuc_phien().
- Mọi thông tin về người chơi, lượt, bàn cờ và khán giả phải lấy từ Server,
  không tin các trường tự khai báo trong data của Client.
- Chống trùng là trong bộ nhớ một tiến trình; chưa phải idempotency bền vững qua
  restart nhiều process. Muốn bảo đảm qua restart cần lưu request_id/response vào DB.

Python 3.10+, chỉ dùng thư viện chuẩn.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Optional


# Dùng hằng số chung của nhóm khi module được chạy trong repository.
# Fallback chỉ phục vụ chạy unit test độc lập ngoài repository.
try:
    from dung_chung.hang_so import (
        DO_DAI_TIN_NHAN_TOI_DA,
        KICH_THUOC_BAN_CO,
        LOAI_DANG_KY,
        LOAI_DANG_NHAP,
        LOAI_DANH_CO,
        LOAI_DOI_TEN,
        LOAI_ECHO,
        LOAI_KHOI_PHUC_PHIEN,
        LOAI_PING,
        LOAI_GUI_CHAT as LOAI_TRO_CHUYEN,
        THOI_GIAN_CHO_CHAT_S,
        THOI_GIAN_CHO_NUOC_DI_S,
        THOI_GIAN_KHOI_PHUC_S,
        SU_KIEN_KHONG_CAN_PHIEN,
    )
except ImportError:  # pragma: no cover - fallback dùng ngoài source tree của nhóm
    LOAI_ECHO = "ECHO"
    LOAI_PING = "PING"
    LOAI_DANG_NHAP = "DANG_NHAP"
    LOAI_DANG_KY = "DANG_KY"
    LOAI_KHOI_PHUC_PHIEN = "KHOI_PHUC_PHIEN"
    LOAI_DANH_CO = "DANH_CO"
    LOAI_DOI_TEN = "DOI_TEN"
    LOAI_TRO_CHUYEN = "TRO_CHUYEN"
    THOI_GIAN_CHO_NUOC_DI_S = 2.5
    THOI_GIAN_CHO_CHAT_S = 5.0
    DO_DAI_TIN_NHAN_TOI_DA = 300
    KICH_THUOC_BAN_CO = 19
    THOI_GIAN_KHOI_PHUC_S = 60
    SU_KIEN_KHONG_CAN_PHIEN = {
        LOAI_ECHO,
        LOAI_PING,
        LOAI_DANG_KY,
        LOAI_DANG_NHAP,
        LOAI_DANG_KY,
        LOAI_KHOI_PHUC_PHIEN,
    }



@dataclass(frozen=True)
class KetQuaKiemTra:
    hop_le: bool
    ma_loi: str = ""
    thong_diep: str = ""
    retry_after: float = 0.0


@dataclass(frozen=True)
class KetQuaRequest:
    # moi | dang_xu_ly | da_xu_ly | xung_dot | qua_tai
    trang_thai: str
    phan_hoi_cache: Any = None


@dataclass
class _RequestEntry:
    fingerprint: str
    created_at: float
    completed_at: Optional[float] = None
    response: Any = None

    @property
    def completed(self) -> bool:
        return self.completed_at is not None


class LoiGoiTin(ValueError):
    def __init__(self, ma_loi: str, thong_diep: str) -> None:
        super().__init__(thong_diep)
        self.ma_loi = ma_loi
        self.thong_diep = thong_diep


class BoGioiHanTocDo:
    """Rate limit nguyên tử, tách theo người chơi và loại hành động."""

    def __init__(
        self,
        khoang_cach_nuoc_di: float = THOI_GIAN_CHO_NUOC_DI_S,
        khoang_cach_chat: float = THOI_GIAN_CHO_CHAT_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if khoang_cach_nuoc_di < 0 or khoang_cach_chat < 0:
            raise ValueError("Khoảng thời gian rate limit không được âm.")
        self.khoang_cach = {
            LOAI_DANH_CO: float(khoang_cach_nuoc_di),
            LOAI_TRO_CHUYEN: float(khoang_cach_chat),
        }
        self._clock = clock
        self._lan_cuoi: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    def kiem_tra(self, ma_nguoi_choi: str, loai: str) -> KetQuaKiemTra:
        loai = (loai or "").upper()
        khoang = self.khoang_cach.get(loai)
        if khoang is None:
            return KetQuaKiemTra(True)
        if not isinstance(ma_nguoi_choi, str) or not ma_nguoi_choi:
            return KetQuaKiemTra(False, "UNAUTHORIZED", "Chưa xác định được người chơi.")

        bay_gio = self._clock()
        khoa = (ma_nguoi_choi, loai)
        with self._lock:
            self._don_dep(bay_gio)
            lan_truoc = self._lan_cuoi.get(khoa)
            if lan_truoc is not None:
                con_lai = khoang - (bay_gio - lan_truoc)
                if con_lai > 1e-9:
                    return KetQuaKiemTra(
                        False,
                        "RATE_LIMITED",
                        f"Bạn cần chờ {con_lai:.1f} giây trước khi thực hiện hành động tiếp theo.",
                        retry_after=round(con_lai, 2),
                    )
            # Chỉ ghi nhận khi được phép; request bị chặn không kéo dài thời gian phạt.
            self._lan_cuoi[khoa] = bay_gio
        return KetQuaKiemTra(True)

    def _don_dep(self, bay_gio: float) -> None:
        # Mỗi người chỉ cần giữ mốc cuối trong một khoảng ngắn; tránh phình bộ nhớ.
        het_han = max(self.khoang_cach.values(), default=0.0) * 3 + 30.0
        for key, timestamp in list(self._lan_cuoi.items()):
            if bay_gio - timestamp > het_han:
                self._lan_cuoi.pop(key, None)

    def xoa_nguoi_choi(self, ma_nguoi_choi: str) -> None:
        with self._lock:
            for key in [key for key in self._lan_cuoi if key[0] == ma_nguoi_choi]:
                self._lan_cuoi.pop(key, None)


class BoChongTrungRequest:
    """Idempotency cache theo (player_id, request_id).

    Đang xử lý không bị tự động xóa/evict: nếu xóa một request in-flight,
    request retry có thể chạy nghiệp vụ lần hai. Chỉ entry đã hoàn tất mới hết TTL
    hoặc bị evict. Nếu cache đầy bởi request đang chạy, từ chối request mới.
    """

    def __init__(
        self,
        ttl_giay: float = 600.0,
        so_muc_toi_da: int = 20_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if ttl_giay <= 0 or so_muc_toi_da <= 0:
            raise ValueError("ttl_giay và so_muc_toi_da phải lớn hơn 0.")
        self.ttl_giay = float(ttl_giay)
        self.so_muc_toi_da = int(so_muc_toi_da)
        self._clock = clock
        self._entries: OrderedDict[tuple[str, str], _RequestEntry] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def _identity(ma_nguoi_choi: str) -> str:
        return hashlib.sha256(ma_nguoi_choi.encode("utf-8")).hexdigest()

    @staticmethod
    def _fingerprint(goi_tin: Mapping[str, Any]) -> str:
        # Token là credential, không phải nội dung nghiệp vụ. Bỏ token để retry
        # sau khôi phục phiên vẫn nhận cache nếu request_id + nội dung không đổi.
        payload = {
            key: value
            for key, value in goi_tin.items()
            if key not in {"session_token", "request_id"}
        }
        try:
            serialized = json.dumps(
                payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
        except (TypeError, ValueError) as exc:
            raise LoiGoiTin("INVALID_REQUEST", "Gói tin không thể chuẩn hóa JSON.") from exc
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def bat_dau(self, ma_nguoi_choi: str, goi_tin: Mapping[str, Any]) -> KetQuaRequest:
        request_id = goi_tin.get("request_id")
        if not isinstance(ma_nguoi_choi, str) or not ma_nguoi_choi:
            raise LoiGoiTin("UNAUTHORIZED", "Thiếu danh tính người chơi đã xác thực.")
        if not isinstance(request_id, str) or not request_id:
            raise LoiGoiTin("INVALID_REQUEST", "Thiếu request_id.")

        key = (self._identity(ma_nguoi_choi), request_id)
        fingerprint = self._fingerprint(goi_tin)
        bay_gio = self._clock()

        with self._lock:
            self._don_dep_het_han(bay_gio)
            entry = self._entries.get(key)
            if entry is not None:
                self._entries.move_to_end(key)
                if entry.fingerprint != fingerprint:
                    return KetQuaRequest("xung_dot")
                if entry.completed:
                    return KetQuaRequest("da_xu_ly", copy.deepcopy(entry.response))
                return KetQuaRequest("dang_xu_ly")

            self._evict_completed_until_room(target_size=self.so_muc_toi_da - 1)
            if len(self._entries) >= self.so_muc_toi_da:
                return KetQuaRequest("qua_tai")

            self._entries[key] = _RequestEntry(fingerprint=fingerprint, created_at=bay_gio)
            return KetQuaRequest("moi")

    def hoan_tat(self, ma_nguoi_choi: str, request_id: str, phan_hoi: Any) -> None:
        key = (self._identity(ma_nguoi_choi), request_id)
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return
            entry.response = copy.deepcopy(phan_hoi)
            entry.completed_at = self._clock()
            self._entries.move_to_end(key)
            self._evict_completed_until_room(target_size=self.so_muc_toi_da)

    def huy(self, ma_nguoi_choi: str, request_id: str) -> None:
        key = (self._identity(ma_nguoi_choi), request_id)
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None and not entry.completed:
                self._entries.pop(key, None)

    def xoa_nguoi_choi(self, ma_nguoi_choi: str) -> None:
        identity = self._identity(ma_nguoi_choi)
        with self._lock:
            for key in [key for key in self._entries if key[0] == identity]:
                self._entries.pop(key, None)

    def _don_dep_het_han(self, bay_gio: float) -> None:
        for key, entry in list(self._entries.items()):
            if entry.completed and entry.completed_at is not None:
                if bay_gio - entry.completed_at > self.ttl_giay:
                    self._entries.pop(key, None)

    def _evict_completed_until_room(self, target_size: int) -> None:
        while len(self._entries) > target_size:
            key_to_remove = next(
                (key for key, entry in self._entries.items() if entry.completed), None
            )
            if key_to_remove is None:
                return
            self._entries.pop(key_to_remove, None)


class BaoMatVaKetNoi:
    """Bộ kiểm tra bảo mật dùng giao thức type/data của dự án."""

    _TYPE_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")

    def __init__(self) -> None:
        self.gioi_han = BoGioiHanTocDo()
        self.chong_trung = BoChongTrungRequest()

    @classmethod
    def kiem_tra_cau_truc(cls, goi_tin: Any) -> dict[str, Any]:
        if not isinstance(goi_tin, dict):
            raise LoiGoiTin("INVALID_REQUEST", "Gói tin phải là JSON object.")

        loai = goi_tin.get("type")
        if not isinstance(loai, str) or not cls._TYPE_RE.fullmatch(loai):
            raise LoiGoiTin("INVALID_REQUEST", "Trường type không hợp lệ hoặc bị thiếu.")
        loai = loai.upper()

        request_id = goi_tin.get("request_id")
        if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 64:
            raise LoiGoiTin("INVALID_REQUEST", "request_id phải là chuỗi không rỗng, tối đa 64 ký tự.")
        try:
            request_id = str(uuid.UUID(request_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise LoiGoiTin("INVALID_REQUEST", "request_id phải là UUID hợp lệ.") from exc

        data = goi_tin.get("data", {})
        if data is None:
            data = {}
        if not isinstance(data, dict):
            raise LoiGoiTin("INVALID_REQUEST", "Trường data phải là JSON object.")

        token = goi_tin.get("session_token")
        if loai not in SU_KIEN_KHONG_CAN_PHIEN:
            if not isinstance(token, str) or not token.strip() or len(token) > 512:
                raise LoiGoiTin("UNAUTHORIZED", "Thiếu session_token hợp lệ.")
        elif token is not None and (not isinstance(token, str) or len(token) > 512):
            raise LoiGoiTin("INVALID_SESSION", "session_token không hợp lệ.")

        normalized = dict(goi_tin)
        normalized["type"] = loai
        normalized["request_id"] = request_id
        normalized["data"] = data
        cls._kiem_tra_data(loai, data)
        return normalized

    @staticmethod
    def _kiem_tra_data(loai: str, data: Mapping[str, Any]) -> None:
        if loai == LOAI_DANG_NHAP:
            if "ten_dang_nhap" in data or "mat_khau" in data:
                user = data.get("ten_dang_nhap")
                pw = data.get("mat_khau")
                if not isinstance(user, str) or not user.strip() or not isinstance(pw, str) or not pw:
                    raise LoiGoiTin("INVALID_CREDENTIALS", "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.")
            else:
                ten = data.get("ten_hien_thi")
                if not isinstance(ten, str) or not (1 <= len(ten.strip()) <= 20):
                    raise LoiGoiTin("INVALID_NAME", "Tên hiển thị phải từ 1 đến 20 ký tự.")

        elif loai == LOAI_DANG_KY:
            user = data.get("ten_dang_nhap")
            pw = data.get("mat_khau")
            if not isinstance(user, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", user.strip()):
                raise LoiGoiTin("INVALID_USERNAME", "Tên đăng nhập không hợp lệ.")
            if not isinstance(pw, str) or not (6 <= len(pw) <= 64):
                raise LoiGoiTin("INVALID_PASSWORD", "Mật khẩu phải từ 6 đến 64 ký tự.")
            ten = data.get("ten_hien_thi")
            if ten is not None and (not isinstance(ten, str) or not (1 <= len(ten.strip()) <= 20)):
                raise LoiGoiTin("INVALID_NAME", "Tên hiển thị phải từ 1 đến 20 ký tự.")

        elif loai == LOAI_KHOI_PHUC_PHIEN:
            token = data.get("khoa_phien")
            if token is not None and (
                not isinstance(token, str) or not token.strip() or len(token) > 512
            ):
                raise LoiGoiTin("INVALID_SESSION", "khoa_phien không hợp lệ.")

        elif loai == LOAI_DOI_TEN:
            ten = data.get("ten_hien_thi_moi", data.get("ten_hien_thi"))
            if not isinstance(ten, str) or not (1 <= len(ten.strip()) <= 20):
                raise LoiGoiTin("INVALID_NAME", "Tên hiển thị mới phải từ 1 đến 20 ký tự.")

        elif loai == LOAI_DANH_CO:
            ma_tran = data.get("ma_tran")
            if not isinstance(ma_tran, str) or not ma_tran.strip() or len(ma_tran) > 128:
                raise LoiGoiTin("INVALID_MOVE", "ma_tran phải là chuỗi hợp lệ, tối đa 128 ký tự.")

            dong, cot = data.get("dong"), data.get("cot")
            if type(dong) is not int or type(cot) is not int:
                raise LoiGoiTin("INVALID_MOVE", "Tọa độ dong/cot phải là số nguyên.")
            if not (0 <= dong < KICH_THUOC_BAN_CO and 0 <= cot < KICH_THUOC_BAN_CO):
                raise LoiGoiTin("OUT_OF_BOUNDS", "Tọa độ phải nằm trong bàn cờ 19×19 (0–18).")

            version = data.get("phien_ban_ky_vong")
            if type(version) is not int or version < 0:
                raise LoiGoiTin("INVALID_BOARD_VERSION", "Thiếu phien_ban_ky_vong hợp lệ.")

        elif loai == LOAI_TRO_CHUYEN:
            noi_dung = data.get("noi_dung")
            if not isinstance(noi_dung, str) or not noi_dung.strip():
                raise LoiGoiTin("INVALID_CHAT", "Nội dung chat không được để trống.")
            if len(noi_dung) > DO_DAI_TIN_NHAN_TOI_DA:
                raise LoiGoiTin(
                    "MESSAGE_TOO_LONG",
                    f"Tin nhắn tối đa {DO_DAI_TIN_NHAN_TOI_DA} ký tự.",
                )
            ma_tran = data.get("ma_tran")
            ma_phong = data.get("ma_phong")
            if ma_tran is not None and (not isinstance(ma_tran, str) or len(ma_tran) > 128):
                raise LoiGoiTin("INVALID_CHAT", "ma_tran không hợp lệ.")
            if ma_phong is not None and (not isinstance(ma_phong, str) or len(ma_phong) > 64):
                raise LoiGoiTin("INVALID_CHAT", "ma_phong không hợp lệ.")

    def kiem_tra_quyen_va_trang_thai(
        self,
        goi_tin: Any,
        *,
        ma_nguoi_choi: Optional[str],
        la_khan_gia: bool = False,
        phien_ban_hien_tai: Optional[int] = None,
        luot_hien_tai: Optional[str] = None,
        phe_nguoi_choi: Optional[str] = None,
        o_da_co_quan: Optional[bool] = None,
        la_thanh_vien_tran: Optional[bool] = None,
    ) -> KetQuaKiemTra:
        """Kiểm tra trạng thái thật, KHÔNG tiêu thụ Rate Limit.

        Với DANH_CO, Server bắt buộc truyền phiên bản, lượt, phe và trạng thái ô.
        Với TRO_CHUYEN, truyền la_thanh_vien_tran=True sau khi xác minh membership.
        """
        try:
            goi = self.kiem_tra_cau_truc(goi_tin)
        except LoiGoiTin as exc:
            return KetQuaKiemTra(False, exc.ma_loi, exc.thong_diep)

        loai = goi["type"]
        if loai not in (LOAI_DANH_CO, LOAI_TRO_CHUYEN):
            return KetQuaKiemTra(True)
        if not ma_nguoi_choi:
            return KetQuaKiemTra(False, "UNAUTHORIZED", "Không xác định được người chơi từ phiên đăng nhập.")
        if la_khan_gia:
            return KetQuaKiemTra(False, "SPECTATOR_READ_ONLY", "Khán giả chỉ được xem, không được thao tác.")

        if loai == LOAI_DANH_CO:
            if (
                phien_ban_hien_tai is None
                or luot_hien_tai not in {"X", "O"}
                or o_da_co_quan is None
            ):
                return KetQuaKiemTra(
                    False,
                    "SERVER_STATE_REQUIRED",
                    "Máy chủ chưa cung cấp đủ trạng thái trận đấu để xác thực nước đi.",
                )
            if phe_nguoi_choi not in {"X", "O"}:
                return KetQuaKiemTra(False, "NOT_A_PLAYER", "Bạn không thuộc trận đấu này.")
            version = goi["data"]["phien_ban_ky_vong"]
            if version != phien_ban_hien_tai:
                return KetQuaKiemTra(
                    False,
                    "STALE_BOARD",
                    "Bàn cờ đã thay đổi. Vui lòng cập nhật bàn cờ trước khi đánh.",
                )
            if luot_hien_tai != phe_nguoi_choi:
                return KetQuaKiemTra(False, "NOT_YOUR_TURN", "Chưa tới lượt đánh của bạn.")
            if o_da_co_quan:
                return KetQuaKiemTra(False, "CELL_OCCUPIED", "Ô này đã có quân cờ.")

        elif loai == LOAI_TRO_CHUYEN:
            if la_thanh_vien_tran is not True:
                return KetQuaKiemTra(
                    False,
                    "NOT_IN_MATCH",
                    "Bạn không phải người chơi của trận này hoặc không có quyền chat.",
                )

        return KetQuaKiemTra(True)

    def kiem_tra_rate_limit(self, ma_nguoi_choi: str, loai: str) -> KetQuaKiemTra:
        """Gọi sau khi request đã được nhận là mới và qua kiểm tra quyền/trạng thái."""
        return self.gioi_han.kiem_tra(ma_nguoi_choi, loai)

    def kiem_tra_hanh_dong(
        self,
        goi_tin: Any,
        *,
        ma_nguoi_choi: Optional[str] = None,
        la_khan_gia: bool = False,
        phien_ban_hien_tai: Optional[int] = None,
        luot_hien_tai: Optional[str] = None,
        phe_nguoi_choi: Optional[str] = None,
        o_da_co_quan: Optional[bool] = None,
        la_thanh_vien_tran: Optional[bool] = None,
        ap_dung_rate_limit: bool = True,
    ) -> KetQuaKiemTra:
        """API tiện dụng. Với request có retry, hãy dedup trước rồi gọi hàm này.

        ap_dung_rate_limit=False cho phép Server tách kiểm tra quyền khỏi rate
        limit, để request đã xử lý có thể replay cache dù bàn cờ đã đổi.
        """
        ket_qua = self.kiem_tra_quyen_va_trang_thai(
            goi_tin,
            ma_nguoi_choi=ma_nguoi_choi,
            la_khan_gia=la_khan_gia,
            phien_ban_hien_tai=phien_ban_hien_tai,
            luot_hien_tai=luot_hien_tai,
            phe_nguoi_choi=phe_nguoi_choi,
            o_da_co_quan=o_da_co_quan,
            la_thanh_vien_tran=la_thanh_vien_tran,
        )
        if not ket_qua.hop_le or not ap_dung_rate_limit:
            return ket_qua
        try:
            goi = self.kiem_tra_cau_truc(goi_tin)
        except LoiGoiTin as exc:
            return KetQuaKiemTra(False, exc.ma_loi, exc.thong_diep)
        if goi["type"] in (LOAI_DANH_CO, LOAI_TRO_CHUYEN):
            return self.kiem_tra_rate_limit(ma_nguoi_choi or "", goi["type"])
        return KetQuaKiemTra(True)

    def bat_dau_request(self, ma_nguoi_choi: str, goi_tin: Mapping[str, Any]) -> KetQuaRequest:
        return self.chong_trung.bat_dau(ma_nguoi_choi, goi_tin)

    def hoan_tat_request(self, ma_nguoi_choi: str, request_id: str, phan_hoi: Any) -> None:
        self.chong_trung.hoan_tat(ma_nguoi_choi, request_id, phan_hoi)

    def huy_request(self, ma_nguoi_choi: str, request_id: str) -> None:
        self.chong_trung.huy(ma_nguoi_choi, request_id)

    def xoa_nguoi_choi(self, ma_nguoi_choi: str) -> None:
        """Dọn rate-limit và cache của người chơi khi session bị thu hồi hẳn."""
        self.gioi_han.xoa_nguoi_choi(ma_nguoi_choi)
        self.chong_trung.xoa_nguoi_choi(ma_nguoi_choi)

    @staticmethod
    def dat_hen_khoi_phuc(
        quan_ly_phien: Any,
        ma_nguoi_choi: str,
        ham_het_han: Callable[[str], None],
    ) -> None:
        """Ủy quyền timer 60s cho QuanLyPhien sẵn có, không tạo timer thứ hai."""
        quan_ly_phien.dat_hen_gio_mat_ket_noi(
            ma_nguoi_choi, ham_het_han, THOI_GIAN_KHOI_PHUC_S
        )

    @staticmethod
    def xac_thuc_phien(quan_ly_phien: Any, session_token: Optional[str]) -> str:
        """Dùng xác thực phiên đang có (SHA-256 + MySQL/RAM) của nhóm."""
        return quan_ly_phien.xac_thuc_phien(session_token)


SecurityReconnect = BaoMatVaKetNoi
PacketValidationError = LoiGoiTin

__all__ = [
    "BaoMatVaKetNoi",
    "SecurityReconnect",
    "BoGioiHanTocDo",
    "BoChongTrungRequest",
    "KetQuaKiemTra",
    "KetQuaRequest",
    "LoiGoiTin",
    "PacketValidationError",
]
