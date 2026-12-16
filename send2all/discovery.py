"""Real UDP LAN Auto-Discovery (Broadcast + Multicast) for Send2All peers on the same Wi-Fi."""

from __future__ import annotations

import asyncio
import json
import platform
import socket
import struct
import threading
import time
import uuid
from typing import Any, Callable

from . import __version__
from .config import get_lan_ips

DISCOVERY_PORT = 53318
MULTICAST_GROUP = "239.255.53.18"
PEER_TTL_SECONDS = 45.0


def _broadcast_targets(port: int = DISCOVERY_PORT) -> list[tuple[str, int]]:
    """Return global broadcast, multicast group, and per-interface /24 directed broadcasts."""
    targets: list[tuple[str, int]] = [
        ("255.255.255.255", port),
        (MULTICAST_GROUP, port),
    ]
    seen = {t[0] for t in targets}
    for ip in get_lan_ips():
        parts = ip.split(".")
        if len(parts) == 4:
            sub_bcast = f"{parts[0]}.{parts[1]}.{parts[2]}.255"
            if sub_bcast not in seen:
                seen.add(sub_bcast)
                targets.append((sub_bcast, port))
    return targets


class LanDiscoveryService:
    """Discovers other Send2All PCs on the same Wi-Fi/LAN via UDP port 53318."""

    def __init__(
        self,
        get_announce_info: Callable[[], dict[str, Any]],
        discovery_port: int = DISCOVERY_PORT,
    ) -> None:
        self._get_info = get_announce_info
        self.discovery_port = discovery_port
        self.instance_id = uuid.uuid4().hex[:16]
        self._lock = threading.RLock()
        self._peers: dict[str, dict[str, Any]] = {}
        self._sock: socket.socket | None = None
        self._running = False
        self._rx_thread: threading.Thread | None = None
        self._beacon_thread: threading.Thread | None = None

    def _build_packet(self, msg_type: str) -> bytes:
        info = self._get_info()
        payload: dict[str, Any] = {
            "proto": "send2all-v2",
            "type": msg_type,
            "instance_id": self.instance_id,
            "node_id": str(info.get("node_id", ""))[:8],
            "device_name": info.get("device_name", "Send2All-PC"),
            "version": __version__,
            "port": int(info.get("port", 53317)),
            "pin_enabled": bool(info.get("pin_enabled", True)),
            "os": platform.system() or "PC",
        }
        return json.dumps(payload, ensure_ascii=False).encode("utf-8")

    def start(self) -> None:
        if self._running:
            return
        self._running = True

        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except OSError:
                pass
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(1.0)

        try:
            sock.bind(("", self.discovery_port))
        except OSError:
            # Fallback to ephemeral port if another process holds 53318 (still can send discover & receive unicast replies)
            sock.bind(("", 0))

        # Join multicast group on all interfaces (best effort)
        try:
            mreq = struct.pack("4s4s", socket.inet_aton(MULTICAST_GROUP), socket.inet_aton("0.0.0.0"))
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        except OSError:
            pass

        self._sock = sock
        self._rx_thread = threading.Thread(target=self._recv_loop, name="s2a-discovery-rx", daemon=True)
        self._beacon_thread = threading.Thread(target=self._beacon_loop, name="s2a-discovery-tx", daemon=True)
        self._rx_thread.start()
        self._beacon_thread.start()

        # Announce + discover right away
        self.broadcast_discover()

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        try:
            self._send_to_targets(self._build_packet("bye"))
        except Exception:
            pass
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None

    def _send_to_targets(self, data: bytes) -> None:
        sock = self._sock
        if not sock:
            return
        for host, port in _broadcast_targets(self.discovery_port):
            try:
                sock.sendto(data, (host, port))
            except OSError:
                pass

    def broadcast_announce(self) -> None:
        self._send_to_targets(self._build_packet("announce"))

    def broadcast_discover(self) -> None:
        self._send_to_targets(self._build_packet("discover"))
        self._send_to_targets(self._build_packet("announce"))

    async def scan_now(self, wait_seconds: float = 0.7) -> list[dict[str, Any]]:
        """Actively trigger LAN scan burst and return discovered peers."""
        for _ in range(2):
            self.broadcast_discover()
            await asyncio.sleep(wait_seconds / 2)
        return self.list_peers()

    def _beacon_loop(self) -> None:
        while self._running:
            try:
                self.broadcast_announce()
            except Exception:
                pass
            for _ in range(15):
                if not self._running:
                    return
                time.sleep(1.0)

    def _recv_loop(self) -> None:
        while self._running and self._sock:
            try:
                raw, addr = self._sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break

            sender_ip, sender_port = addr[0], addr[1]
            try:
                msg = json.loads(raw.decode("utf-8", errors="ignore"))
            except Exception:
                continue

            if not isinstance(msg, dict) or msg.get("proto") != "send2all-v2":
                continue
            peer_id = str(msg.get("instance_id", ""))
            if not peer_id or peer_id == self.instance_id:
                continue

            mtype = msg.get("type")
            if mtype == "bye":
                with self._lock:
                    self._peers.pop(peer_id, None)
                continue

            if mtype == "discover":
                # Reply immediately via unicast so requester sees us in < 50ms
                try:
                    if self._sock:
                        self._sock.sendto(self._build_packet("announce"), (sender_ip, sender_port))
                        if sender_port != self.discovery_port:
                            self._sock.sendto(self._build_packet("announce"), (sender_ip, self.discovery_port))
                except OSError:
                    pass
                self._record_peer(peer_id, sender_ip, msg)
            elif mtype == "announce":
                self._record_peer(peer_id, sender_ip, msg)

    def _record_peer(self, peer_id: str, ip: str, msg: dict[str, Any]) -> None:
        port = int(msg.get("port", 53317))
        if not (1 <= port <= 65535):
            return
        with self._lock:
            self._peers[peer_id] = {
                "instance_id": peer_id,
                "node_id": str(msg.get("node_id", peer_id[:4].upper()))[:8],
                "device_name": str(msg.get("device_name", ip))[:48],
                "ip": ip,
                "port": port,
                "version": str(msg.get("version", ""))[:16],
                "pin_enabled": bool(msg.get("pin_enabled", True)),
                "os": str(msg.get("os", "PC"))[:24],
                "url": f"http://{ip}:{port}/mobile",
                "last_seen": time.time(),
            }

    def list_peers(self) -> list[dict[str, Any]]:
        now = time.time()
        out: list[dict[str, Any]] = []
        with self._lock:
            for pid, p in list(self._peers.items()):
                age = now - float(p["last_seen"])
                if age > PEER_TTL_SECONDS:
                    del self._peers[pid]
                    continue
                out.append({
                    "instance_id": p["instance_id"],
                    "node_id": p.get("node_id", ""),
                    "device_name": p["device_name"],
                    "ip": p["ip"],
                    "port": p["port"],
                    "version": p["version"],
                    "pin_enabled": p["pin_enabled"],
                    "os": p["os"],
                    "url": p["url"],
                    "last_seen": int(p["last_seen"] * 1000),
                    "online": True,
                })
        out.sort(key=lambda x: x["device_name"].lower())
        return out
