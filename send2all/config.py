"""Persistent user configuration for Send2All Hub (PC-side, multi-PC collision-safe)."""

from __future__ import annotations

import json
import os
import secrets
import socket
import threading
from pathlib import Path
from typing import Any


def _default_config_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path.home() / ".config"
    cfg_dir = base / "Send2All"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    return cfg_dir / "config.json"


def _default_save_dir() -> str:
    downloads = Path.home() / "Downloads" / "Send2All"
    downloads.mkdir(parents=True, exist_ok=True)
    return str(downloads)


def _generate_node_id() -> str:
    """Short unique 4-char hex node tag (e.g. A3F9) so PCs never collide on LAN."""
    return secrets.token_hex(2).upper()


def _generate_unique_pin() -> str:
    """Each installed PC gets its own random 6-digit PIN initially (user can change anytime)."""
    return f"{secrets.randbelow(900000) + 100000}"


DEFAULT_CONFIG: dict[str, Any] = {
    "node_id": "",                # Mã máy PC duy nhất bền vững (4 ký tự hex)
    "save_dir": "",
    "organize_by_month": True,    # Tự động chia thư mục YYYY-MM theo ngày chụp
    "organize_by_device": False,  # Tùy chọn tách thư mục riêng theo từng điện thoại gửi
    "pin_enabled": True,          # Bật/tắt yêu cầu mã PIN
    "pin_code": "",               # Mã PIN riêng từng PC (sinh ngẫu nhiên lần đầu, user đổi tùy ý)
    "port": 53317,
    "device_name": "",
}


class ConfigManager:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or _default_config_path()
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        with self._lock:
            data = dict(DEFAULT_CONFIG)
            if self.path.exists():
                try:
                    loaded = json.loads(self.path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        data.update(loaded)
                except Exception:
                    pass
            if not data.get("node_id"):
                data["node_id"] = _generate_node_id()
            if not data.get("pin_code"):
                data["pin_code"] = _generate_unique_pin()
            if not data.get("save_dir"):
                data["save_dir"] = _default_save_dir()
            if not data.get("device_name"):
                data["device_name"] = socket.gethostname() or f"Send2All-{data['node_id']}"
            try:
                Path(data["save_dir"]).mkdir(parents=True, exist_ok=True)
            except Exception:
                data["save_dir"] = _default_save_dir()
            self._data = data
            self._save_unlocked()

    def _save_unlocked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def get_all(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._data)

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.get(key, default)

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "save_dir" in patch:
                raw_dir = str(patch["save_dir"]).strip()
                if not raw_dir:
                    raise ValueError("Đường dẫn thư mục lưu không được để trống.")
                target = Path(raw_dir).expanduser()
                target.mkdir(parents=True, exist_ok=True)
                self._data["save_dir"] = str(target.resolve())

            if "organize_by_month" in patch:
                self._data["organize_by_month"] = bool(patch["organize_by_month"])

            if "organize_by_device" in patch:
                self._data["organize_by_device"] = bool(patch["organize_by_device"])

            if "pin_enabled" in patch:
                self._data["pin_enabled"] = bool(patch["pin_enabled"])

            if "pin_code" in patch:
                pin = str(patch["pin_code"]).strip()
                if self._data.get("pin_enabled") and len(pin) < 4:
                    raise ValueError("Mã PIN phải có ít nhất 4 ký tự.")
                if len(pin) > 16:
                    raise ValueError("Mã PIN tối đa 16 ký tự.")
                self._data["pin_code"] = pin

            if "device_name" in patch:
                name = str(patch["device_name"]).strip()
                if not name:
                    raise ValueError("Tên hiển thị của máy PC không được để trống.")
                self._data["device_name"] = name[:48]

            if "port" in patch:
                port = int(patch["port"])
                if not (1024 <= port <= 65535):
                    raise ValueError("Cổng phải nằm trong khoảng 1024 - 65535.")
                self._data["port"] = port

            self._save_unlocked()
            return dict(self._data)


def get_lan_ips() -> list[str]:
    """Return real non-loopback IPv4 addresses of this machine."""
    ips: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        primary = s.getsockname()[0]
        s.close()
        if primary and not primary.startswith("127."):
            ips.append(primary)
    except Exception:
        pass

    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and not ip.startswith("169.254.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass

    return ips
