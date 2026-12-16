"""Real session & transfer log management (zero mock devices)."""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any


SESSION_STALE_SECONDS = 45.0  # Heartbeat every 5s; stale if silent > 45s


@dataclass
class DeviceSession:
    token: str
    device_id: str
    device_name: str
    user_agent: str
    ip: str
    connected_at: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    files_uploaded: int = 0
    bytes_uploaded: int = 0

    def is_online(self, now: float | None = None) -> bool:
        t = now if now is not None else time.time()
        return (t - self.last_seen) <= SESSION_STALE_SECONDS

    def to_dict(self) -> dict[str, Any]:
        now = time.time()
        return {
            "id": self.token[:12],
            "device_id": self.device_id,
            "device_name": self.device_name,
            "ip": self.ip,
            "connected_at": int(self.connected_at * 1000),
            "last_seen": int(self.last_seen * 1000),
            "online": self.is_online(now),
            "files_uploaded": self.files_uploaded,
            "bytes_uploaded": self.bytes_uploaded,
        }


class SessionManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sessions: dict[str, DeviceSession] = {}
        self._logs: list[dict[str, Any]] = []
        self._max_logs = 200

    def create_session(
        self,
        device_name: str,
        ip: str,
        user_agent: str,
        device_id: str = "",
    ) -> DeviceSession:
        with self._lock:
            clean_dev_id = (device_id or "").strip()[:32] or secrets.token_hex(3).upper()
            # Replace any stale previous session from the exact same handheld device_id
            for tok, existing in list(self._sessions.items()):
                if existing.device_id == clean_dev_id:
                    del self._sessions[tok]

            token = secrets.token_urlsafe(24)
            clean_name = (device_name or "").strip()[:48] or f"{self._guess_device_name(user_agent)}-{clean_dev_id[:4]}"
            sess = DeviceSession(
                token=token,
                device_id=clean_dev_id,
                device_name=clean_name,
                user_agent=user_agent,
                ip=ip,
            )
            self._sessions[token] = sess
            self.add_log("connect", f"{clean_name} [{clean_dev_id[:4]}] ({ip}) đã kết nối")
            return sess

    @staticmethod
    def _guess_device_name(ua: str) -> str:
        low = (ua or "").lower()
        if "iphone" in low:
            return "iPhone"
        if "ipad" in low:
            return "iPad"
        if "android" in low:
            return "Android"
        if "macintosh" in low:
            return "Mac"
        if "windows" in low:
            return "Windows"
        return "Thiết bị di động"

    def validate(self, token: str | None, touch: bool = True) -> DeviceSession | None:
        if not token:
            return None
        with self._lock:
            sess = self._sessions.get(token)
            if not sess:
                return None
            if touch:
                sess.last_seen = time.time()
            return sess

    def disconnect(self, token: str, reason: str = "người dùng ngắt từ điện thoại") -> bool:
        with self._lock:
            sess = self._sessions.pop(token, None)
            if sess:
                self.add_log("disconnect", f"{sess.device_name} ({sess.ip}) đã ngắt kết nối ({reason})")
                return True
            return False

    def disconnect_by_short_id(self, short_id: str) -> bool:
        with self._lock:
            for tok in list(self._sessions.keys()):
                if tok.startswith(short_id):
                    return self.disconnect(tok, reason="ngắt từ PC")
            return False

    def disconnect_all(self, reason: str = "đổi mã PIN trên PC") -> int:
        with self._lock:
            count = len(self._sessions)
            self._sessions.clear()
            if count > 0:
                self.add_log("disconnect", f"Đã ngắt {count} thiết bị ({reason})")
            return count

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            now = time.time()
            # Prune very old dead sessions (> 10 minutes silent)
            for tok, sess in list(self._sessions.items()):
                if (now - sess.last_seen) > 600:
                    del self._sessions[tok]
            return [s.to_dict() for s in self._sessions.values()]

    def record_upload(self, token: str | None, filename: str, rel_dest: str, size: int, device_label: str = "") -> None:
        with self._lock:
            who = device_label or "Thiết bị"
            if token and token in self._sessions:
                sess = self._sessions[token]
                sess.last_seen = time.time()
                sess.files_uploaded += 1
                sess.bytes_uploaded += size
                who = sess.device_name
            self.add_log(
                "upload",
                f"{who} -> {rel_dest}",
                extra={"filename": filename, "rel_dest": rel_dest, "size": size},
            )

    def add_log(self, kind: str, message: str, extra: dict[str, Any] | None = None) -> None:
        with self._lock:
            entry: dict[str, Any] = {
                "ts": int(time.time() * 1000),
                "kind": kind,
                "message": message,
            }
            if extra:
                entry.update(extra)
            self._logs.insert(0, entry)
            if len(self._logs) > self._max_logs:
                self._logs = self._logs[: self._max_logs]

    def list_logs(self, limit: int = 80) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._logs[:limit])
