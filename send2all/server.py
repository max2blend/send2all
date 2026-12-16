"""Async aiohttp LAN Hub server for Send2All v2.0.0."""

from __future__ import annotations

import asyncio
import hmac
import json
import mimetypes
import os
import shutil
import socket
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from aiohttp import web

from . import __app_name__, __repo__, __version__
from .config import ConfigManager, get_lan_ips
from .discovery import DISCOVERY_PORT, LanDiscoveryService
from .donate import get_donate_payload
from .media_meta import (
    PCTimelineIndex,
    check_file_exists_in_pc,
    extract_capture_datetime,
    resolve_destination_path,
    sanitize_filename,
    year_month_str,
)
from .sessions import SessionManager


def get_web_root() -> Path:
    """Resolve static web directory both in normal Python and PyInstaller bundle."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "send2all" / "web"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent / "web"


def _is_localhost(request: web.Request) -> bool:
    peer = request.remote or ""
    return peer in ("127.0.0.1", "::1", "localhost")


def _extract_token(request: web.Request) -> str | None:
    tok = request.headers.get("X-Send2All-Token")
    if tok:
        return tok.strip()
    tok_q = request.query.get("token")
    if tok_q:
        return tok_q.strip()
    return None


def _pick_folder_windows(initial_dir: str) -> str | None:
    """Open native Windows folder browser dialog using tkinter."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass
        selected = filedialog.askdirectory(
            title="Chọn thư mục lưu dữ liệu Send2All trên PC",
            initialdir=initial_dir if os.path.isdir(initial_dir) else str(Path.home()),
        )
        root.destroy()
        return selected or None
    except Exception:
        return None


def _open_folder_os(path: str) -> bool:
    try:
        p = Path(path)
        p.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(p))  # type: ignore[attr-defined]
            return True
    except Exception:
        pass
    return False


class Send2AllServer:
    def __init__(
        self,
        config: ConfigManager | None = None,
        enable_discovery: bool = True,
        discovery_port: int = DISCOVERY_PORT,
        on_shutdown: Any = None,
    ) -> None:
        self.config = config or ConfigManager()
        self.sessions = SessionManager()
        self.timeline = PCTimelineIndex()
        self.web_root = get_web_root()
        self._on_shutdown = on_shutdown
        self.discovery: LanDiscoveryService | None = (
            LanDiscoveryService(self.config.get_all, discovery_port=discovery_port)
            if enable_discovery
            else None
        )
        self.app = self._build_app()

    def start_discovery(self) -> None:
        if self.discovery:
            self.discovery.start()

    def stop_discovery(self) -> None:
        if self.discovery:
            self.discovery.stop()

    def _build_app(self) -> web.Application:
        # Allow huge files (up to 20 GB) via streaming without loading into RAM
        app = web.Application(client_max_size=1024 * 1024 * 16)
        app.router.add_get("/", self.handle_root)
        app.router.add_get("/pc", self.handle_pc_page)
        app.router.add_get("/mobile", self.handle_mobile_page)
        app.router.add_get("/manifest.json", self.handle_manifest)
        app.router.add_get("/sw.js", self.handle_sw)
        app.router.add_get("/favicon.ico", self.handle_favicon)
        app.router.add_static("/assets", self.web_root / "assets", show_index=False)
        app.router.add_get("/shared.css", self.handle_shared_css)
        app.router.add_get("/exif-lite.js", self.handle_exif_js)
        app.router.add_get("/i18n.js", self.handle_i18n_js)

        # Public / Mobile API
        app.router.add_get("/api/info", self.api_info)
        app.router.add_get("/api/donate", self.api_donate)
        app.router.add_post("/api/auth/login", self.api_auth_login)
        app.router.add_get("/api/auth/status", self.api_auth_status)
        app.router.add_post("/api/auth/disconnect", self.api_auth_disconnect)

        # Upload Phone -> PC
        app.router.add_post("/api/upload/check", self.api_upload_check)
        app.router.add_post("/api/upload", self.api_upload)

        # Apple Shortcuts dedicated upload endpoint (PIN header/query auth)
        app.router.add_post("/api/shortcut/upload", self.api_shortcut_upload)

        # PC -> Phone Timeline & Downloads
        app.router.add_get("/api/pc/timeline", self.api_pc_timeline)
        app.router.add_get("/api/pc/thumb/{file_id}", self.api_pc_thumb)
        app.router.add_get("/api/pc/file/{file_id}", self.api_pc_file)
        app.router.add_post("/api/pc/download-zip", self.api_pc_download_zip)
        app.router.add_get("/api/pc/download-zip", self.api_pc_download_zip)

        # LAN Peer Discovery (same Wi-Fi)
        app.router.add_get("/api/peers", self.api_peers)
        app.router.add_post("/api/peers/scan", self.api_peers_scan)

        # PC Dashboard Localhost-Only Admin API
        app.router.add_get("/api/admin/state", self.api_admin_state)
        app.router.add_post("/api/admin/config", self.api_admin_config)
        app.router.add_post("/api/admin/pick-folder", self.api_admin_pick_folder)
        app.router.add_post("/api/admin/open-folder", self.api_admin_open_folder)
        app.router.add_post("/api/admin/kick", self.api_admin_kick)
        app.router.add_post("/api/admin/disconnect-all", self.api_admin_disconnect_all)
        app.router.add_get("/api/admin/check-update", self.api_admin_check_update)
        app.router.add_post("/api/admin/shutdown", self.api_admin_shutdown)
        return app

    # ---------- Static / Pages ----------

    async def handle_root(self, request: web.Request) -> web.StreamResponse:
        if _is_localhost(request):
            raise web.HTTPFound("/pc")
        raise web.HTTPFound("/mobile")

    async def handle_pc_page(self, request: web.Request) -> web.StreamResponse:
        if not _is_localhost(request):
            return web.Response(
                status=403,
                text="Bảng điều khiển PC chỉ có thể mở trực tiếp trên máy tính Windows.",
            )
        return web.FileResponse(self.web_root / "pc.html")

    async def handle_mobile_page(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(self.web_root / "mobile.html")

    async def handle_manifest(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(
            self.web_root / "manifest.json",
            headers={"Content-Type": "application/manifest+json; charset=utf-8"},
        )

    async def handle_sw(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(
            self.web_root / "sw.js",
            headers={
                "Content-Type": "application/javascript; charset=utf-8",
                "Cache-Control": "no-cache",
            },
        )

    async def handle_favicon(self, request: web.Request) -> web.StreamResponse:
        ico = self.web_root / "assets" / "icon.ico"
        if ico.exists():
            return web.FileResponse(ico)
        return web.FileResponse(self.web_root / "assets" / "favicon-32.png")

    async def handle_shared_css(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(
            self.web_root / "shared.css",
            headers={"Content-Type": "text/css; charset=utf-8", "Cache-Control": "no-cache"},
        )

    async def handle_exif_js(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(
            self.web_root / "exif-lite.js",
            headers={"Content-Type": "application/javascript; charset=utf-8", "Cache-Control": "no-cache"},
        )

    async def handle_i18n_js(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(
            self.web_root / "i18n.js",
            headers={"Content-Type": "application/javascript; charset=utf-8", "Cache-Control": "no-cache"},
        )

    # ---------- Auth Helpers ----------

    def _require_session(self, request: web.Request) -> Any:
        tok = _extract_token(request)
        sess = self.sessions.validate(tok, touch=True)
        if not sess:
            raise web.HTTPUnauthorized(
                text='{"ok":false,"error":"Phiên kết nối đã hết hạn hoặc bị ngắt. Vui lòng kết nối lại."}',
                content_type="application/json",
            )
        return sess

    def _check_pin(self, pin_input: str) -> bool:
        cfg = self.config.get_all()
        if not cfg.get("pin_enabled", True):
            return True
        expected = str(cfg.get("pin_code", ""))
        return hmac.compare_digest(str(pin_input or "").strip(), expected)

    # ---------- Public / Auth API ----------

    async def api_info(self, request: web.Request) -> web.Response:
        cfg = self.config.get_all()
        return web.json_response({
            "ok": True,
            "app": __app_name__,
            "version": __version__,
            "node_id": cfg["node_id"],
            "device_name": cfg["device_name"],
            "pin_enabled": cfg["pin_enabled"],
            "organize_by_month": cfg["organize_by_month"],
            "organize_by_device": cfg.get("organize_by_device", False),
            "save_folder_name": Path(cfg["save_dir"]).name,
        })

    async def api_donate(self, request: web.Request) -> web.Response:
        return web.json_response(get_donate_payload())

    async def api_auth_login(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}

        pin = str(body.get("pin", "")).strip()
        device_name = str(body.get("device_name", "")).strip()
        device_id = str(body.get("device_id", "")).strip()

        if not self._check_pin(pin):
            return web.json_response(
                {"ok": False, "error": "Mã PIN không đúng. Vui lòng kiểm tra mã PIN trên màn hình PC."},
                status=401,
            )

        sess = self.sessions.create_session(
            device_name=device_name,
            ip=request.remote or "unknown",
            user_agent=request.headers.get("User-Agent", ""),
            device_id=device_id,
        )
        cfg = self.config.get_all()
        return web.json_response({
            "ok": True,
            "token": sess.token,
            "device_id": sess.device_id,
            "device_name": sess.device_name,
            "pc_name": cfg["device_name"],
            "node_id": cfg["node_id"],
            "organize_by_month": cfg["organize_by_month"],
            "organize_by_device": cfg.get("organize_by_device", False),
            "save_folder_name": Path(cfg["save_dir"]).name,
        })

    async def api_auth_status(self, request: web.Request) -> web.Response:
        sess = self._require_session(request)
        cfg = self.config.get_all()
        return web.json_response({
            "ok": True,
            "online": True,
            "device_id": sess.device_id,
            "device_name": sess.device_name,
            "pc_name": cfg["device_name"],
            "node_id": cfg["node_id"],
            "organize_by_month": cfg["organize_by_month"],
            "organize_by_device": cfg.get("organize_by_device", False),
            "save_folder_name": Path(cfg["save_dir"]).name,
            "version": __version__,
        })

    async def api_auth_disconnect(self, request: web.Request) -> web.Response:
        tok = _extract_token(request)
        if tok:
            self.sessions.disconnect(tok, reason="ngắt kết nối trực tiếp từ điện thoại")
        return web.json_response({"ok": True})

    # ---------- Upload Phone -> PC ----------

    async def api_upload_check(self, request: web.Request) -> web.Response:
        sess = self._require_session(request)
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "Invalid JSON"}, status=400)

        files = body.get("files", [])
        if not isinstance(files, list):
            return web.json_response({"ok": False, "error": "files must be a list"}, status=400)

        cfg = self.config.get_all()
        save_dir = cfg["save_dir"]
        org = bool(cfg.get("organize_by_month", True))
        org_dev = bool(cfg.get("organize_by_device", False))
        dev_folder = sess.device_name if org_dev else None

        def _check_all() -> dict[str, str]:
            existing: dict[str, str] = {}
            for item in files:
                if not isinstance(item, dict):
                    continue
                key = str(item.get("key", ""))
                name = str(item.get("name", ""))
                size = int(item.get("size", -1))
                ym = item.get("year_month")
                if not key or not name or size < 0:
                    continue
                found = check_file_exists_in_pc(
                    save_dir,
                    name,
                    size,
                    ym,
                    organize_by_month=org,
                    device_folder=dev_folder,
                )
                if found:
                    existing[key] = found
            return existing

        existing = await asyncio.to_thread(_check_all)
        return web.json_response({"ok": True, "existing": existing})

    async def _finalize_temp_upload(
        self,
        tmp_path: Path,
        filename: str,
        client_taken_ms: float | None,
        skip_duplicate: bool,
        token: str | None,
        device_label: str = "",
    ) -> dict[str, Any]:
        cfg = self.config.get_all()
        save_dir = cfg["save_dir"]
        org = bool(cfg.get("organize_by_month", True))
        org_dev = bool(cfg.get("organize_by_device", False))
        dev_folder = (device_label or "Device") if org_dev else None
        actual_size = tmp_path.stat().st_size

        # Extract genuine capture date (EXIF -> MOV mvhd -> client taken_at -> filename -> mtime)
        taken_dt = await asyncio.to_thread(extract_capture_datetime, tmp_path, client_taken_ms)
        dest_path, is_dup, subfolder = resolve_destination_path(
            save_dir=save_dir,
            filename=filename,
            taken_dt=taken_dt,
            organize_by_month=org,
            incoming_size=actual_size,
            device_folder=dev_folder,
        )

        rel_dest = str(dest_path.relative_to(Path(save_dir).resolve())).replace("\\", "/")

        if is_dup and skip_duplicate:
            try:
                tmp_path.unlink(missing_ok=True)
            except Exception:
                pass
            return {
                "ok": True,
                "skipped": True,
                "saved_name": dest_path.name,
                "rel_path": rel_dest,
                "year_month": year_month_str(taken_dt),
                "size": actual_size,
            }

        # Move temp file to final YYYY-MM destination & preserve capture timestamp
        await asyncio.to_thread(shutil.move, str(tmp_path), str(dest_path))
        try:
            ts = taken_dt.timestamp()
            os.utime(dest_path, (ts, ts))
        except Exception:
            pass

        self.sessions.record_upload(
            token=token,
            filename=dest_path.name,
            rel_dest=rel_dest,
            size=actual_size,
            device_label=device_label,
        )
        return {
            "ok": True,
            "skipped": False,
            "saved_name": dest_path.name,
            "rel_path": rel_dest,
            "year_month": year_month_str(taken_dt),
            "size": actual_size,
            "taken_at": int(taken_dt.timestamp() * 1000),
        }

    async def api_upload(self, request: web.Request) -> web.Response:
        sess = self._require_session(request)
        return await self._handle_upload_stream(request, token=sess.token, device_label=sess.device_name)

    async def api_shortcut_upload(self, request: web.Request) -> web.Response:
        """Endpoint for Apple Shortcuts (authenticates via X-Send2All-Pin header or ?pin=)."""
        pin = request.headers.get("X-Send2All-Pin") or request.query.get("pin", "")
        if not self._check_pin(pin):
            return web.json_response(
                {"ok": False, "error": "Sai mã PIN Send2All. Kiểm tra lại mã PIN trên PC."},
                status=401,
            )
        device_label = request.headers.get("X-Device-Name") or "Apple Phím tắt (iOS)"
        return await self._handle_upload_stream(request, token=None, device_label=device_label)

    async def _handle_upload_stream(
        self,
        request: web.Request,
        token: str | None,
        device_label: str,
    ) -> web.Response:
        cfg = self.config.get_all()
        save_dir = Path(cfg["save_dir"]).resolve()
        save_dir.mkdir(parents=True, exist_ok=True)
        skip_dup = request.headers.get("X-Skip-Duplicate", "1") == "1"

        ctype = (request.content_type or "").lower()

        # Case 1: Multipart upload (supports 1 or multiple files, great for Apple Shortcuts / forms)
        if ctype.startswith("multipart/"):
            reader = await request.multipart()
            results: list[dict[str, Any]] = []
            client_taken_ms: float | None = None
            raw_taken = request.headers.get("X-Taken-At") or request.query.get("taken_at")
            if raw_taken:
                try:
                    client_taken_ms = float(raw_taken)
                except ValueError:
                    pass

            while True:
                part = await reader.next()
                if part is None:
                    break
                if part.name == "taken_at":
                    txt = (await part.text()).strip()
                    try:
                        client_taken_ms = float(txt)
                    except ValueError:
                        pass
                    continue
                if not part.filename:
                    continue

                fname = sanitize_filename(urllib.parse.unquote(part.filename))
                ext = Path(fname).suffix
                fd, tmp_name = tempfile.mkstemp(prefix=".s2a_", suffix=ext or ".tmp", dir=str(save_dir))
                os.close(fd)
                tmp_path = Path(tmp_name)
                try:
                    with open(tmp_path, "wb") as f:
                        while True:
                            chunk = await part.read_chunk(size=256 * 1024)
                            if not chunk:
                                break
                            f.write(chunk)
                    res = await self._finalize_temp_upload(
                        tmp_path=tmp_path,
                        filename=fname,
                        client_taken_ms=client_taken_ms,
                        skip_duplicate=skip_dup,
                        token=token,
                        device_label=device_label,
                    )
                    results.append(res)
                except Exception as exc:
                    tmp_path.unlink(missing_ok=True)
                    return web.json_response({"ok": False, "error": str(exc)}, status=500)

            if not results:
                return web.json_response({"ok": False, "error": "Không có tệp nào được gửi lên."}, status=400)
            if len(results) == 1:
                return web.json_response(results[0])
            return web.json_response({"ok": True, "count": len(results), "files": results})

        # Case 2: Raw binary streaming upload (used by PWA XHR for exact progress % & minimal RAM)
        raw_name = (
            request.headers.get("X-File-Name")
            or request.query.get("filename")
            or f"photo_{int(time.time())}.bin"
        )
        filename = sanitize_filename(urllib.parse.unquote(raw_name))

        client_taken_ms = None
        raw_taken = request.headers.get("X-Taken-At") or request.query.get("taken_at")
        if raw_taken:
            try:
                client_taken_ms = float(raw_taken)
            except ValueError:
                pass

        ext = Path(filename).suffix
        fd, tmp_name = tempfile.mkstemp(prefix=".s2a_", suffix=ext or ".tmp", dir=str(save_dir))
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            with open(tmp_path, "wb") as f:
                async for chunk in request.content.iter_chunked(256 * 1024):
                    f.write(chunk)
            res = await self._finalize_temp_upload(
                tmp_path=tmp_path,
                filename=filename,
                client_taken_ms=client_taken_ms,
                skip_duplicate=skip_dup,
                token=token,
                device_label=device_label,
            )
            return web.json_response(res)
        except Exception as exc:
            tmp_path.unlink(missing_ok=True)
            return web.json_response({"ok": False, "error": str(exc)}, status=500)

    # ---------- PC Timeline -> Phone ----------

    async def api_pc_timeline(self, request: web.Request) -> web.Response:
        self._require_session(request)
        save_dir = self.config.get("save_dir")
        data = await asyncio.to_thread(self.timeline.scan, save_dir)
        return web.json_response({"ok": True, **data})

    async def api_pc_thumb(self, request: web.Request) -> web.StreamResponse:
        self._require_session(request)
        file_id = request.match_info["file_id"]
        save_dir = self.config.get("save_dir")
        thumb_path = await asyncio.to_thread(self.timeline.get_or_create_thumbnail, file_id, save_dir)
        if not thumb_path or not thumb_path.is_file():
            return web.Response(status=404)
        return web.FileResponse(
            thumb_path,
            headers={"Cache-Control": "public, max-age=3600"},
        )

    async def api_pc_file(self, request: web.Request) -> web.StreamResponse:
        self._require_session(request)
        file_id = request.match_info["file_id"]
        save_dir = self.config.get("save_dir")
        target = await asyncio.to_thread(self.timeline.get_file_path, file_id, save_dir)
        if not target or not target.is_file():
            return web.Response(status=404, text="Không tìm thấy tệp.")

        headers: dict[str, str] = {}
        if request.query.get("download") == "1":
            encoded = urllib.parse.quote(target.name)
            headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{encoded}"

        mime, _ = mimetypes.guess_type(target.name)
        if mime:
            headers["Content-Type"] = mime
        return web.FileResponse(target, headers=headers)

    async def api_pc_download_zip(self, request: web.Request) -> web.StreamResponse:
        self._require_session(request)
        if request.method == "POST":
            try:
                body = await request.json()
            except Exception:
                body = {}
            ids = body.get("ids", [])
            label = str(body.get("label", "files"))
        else:
            raw_ids = request.query.get("ids", "")
            ids = [x.strip() for x in raw_ids.split(",") if x.strip()]
            label = request.query.get("label", "files")

        if not ids:
            return web.json_response({"ok": False, "error": "Chưa chọn tệp nào."}, status=400)

        save_dir = self.config.get("save_dir")
        root = Path(save_dir).resolve()

        def _build_zip() -> tuple[Path, int]:
            fd, zpath = tempfile.mkstemp(prefix="send2all_", suffix=".zip")
            os.close(fd)
            count = 0
            # ZIP_STORED is near-instant for photos & videos (already compressed)
            with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_STORED) as zf:
                for fid in ids:
                    p = self.timeline.get_file_path(fid, save_dir)
                    if p and p.is_file():
                        arcname = str(p.relative_to(root)).replace("\\", "/")
                        zf.write(p, arcname=arcname)
                        count += 1
            return Path(zpath), count

        zip_path, count = await asyncio.to_thread(_build_zip)
        if count == 0:
            zip_path.unlink(missing_ok=True)
            return web.json_response({"ok": False, "error": "Không tìm thấy tệp hợp lệ."}, status=404)

        safe_label = sanitize_filename(label).replace(" ", "_") or "files"
        zip_name = f"Send2All-{safe_label}.zip"
        resp = web.StreamResponse(
            status=200,
            headers={
                "Content-Type": "application/zip",
                "Content-Length": str(zip_path.stat().st_size),
                "Content-Disposition": f"attachment; filename*=UTF-8''{urllib.parse.quote(zip_name)}",
            },
        )
        await resp.prepare(request)
        try:
            with open(zip_path, "rb") as f:
                while True:
                    chunk = f.read(256 * 1024)
                    if not chunk:
                        break
                    await resp.write(chunk)
            await resp.write_eof()
        finally:
            zip_path.unlink(missing_ok=True)
        return resp

    # ---------- LAN Peer Discovery API ----------

    def _require_localhost_or_session(self, request: web.Request) -> None:
        if _is_localhost(request):
            return
        self._require_session(request)

    async def api_peers(self, request: web.Request) -> web.Response:
        self._require_localhost_or_session(request)
        peers = self.discovery.list_peers() if self.discovery else []
        return web.json_response({"ok": True, "peers": peers})

    async def api_peers_scan(self, request: web.Request) -> web.Response:
        self._require_localhost_or_session(request)
        if not self.discovery:
            return web.json_response({"ok": True, "peers": []})
        peers = await self.discovery.scan_now(wait_seconds=0.7)
        return web.json_response({"ok": True, "peers": peers})

    # ---------- PC Localhost Admin API ----------

    def _require_localhost(self, request: web.Request) -> None:
        if not _is_localhost(request):
            raise web.HTTPForbidden(
                text='{"ok":false,"error":"Admin API chỉ cho phép gọi từ máy tính PC."}',
                content_type="application/json",
            )

    async def api_admin_state(self, request: web.Request) -> web.Response:
        self._require_localhost(request)
        cfg = self.config.get_all()
        port = int(cfg["port"])
        ips = get_lan_ips()
        hostname = socket.gethostname()
        lan_urls = [f"http://{ip}:{port}/mobile" for ip in ips]
        local_hostname_url = f"http://{hostname}.local:{port}/mobile" if hostname else ""
        return web.json_response({
            "ok": True,
            "app": __app_name__,
            "version": __version__,
            "config": cfg,
            "lan_ips": ips,
            "lan_urls": lan_urls,
            "local_hostname_url": local_hostname_url,
            "sessions": self.sessions.list_sessions(),
            "peers": self.discovery.list_peers() if self.discovery else [],
            "logs": self.sessions.list_logs(),
        })

    async def api_admin_config(self, request: web.Request) -> web.Response:
        self._require_localhost(request)
        try:
            patch = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "Invalid JSON"}, status=400)

        old_cfg = self.config.get_all()
        try:
            new_cfg = self.config.update(patch)
        except ValueError as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:
            return web.json_response({"ok": False, "error": f"Không thể lưu cài đặt: {exc}"}, status=500)

        # If PIN changed or PIN was just enabled, disconnect existing sessions for security
        pin_changed = (
            new_cfg.get("pin_enabled")
            and (
                not old_cfg.get("pin_enabled")
                or new_cfg.get("pin_code") != old_cfg.get("pin_code")
            )
        )
        if pin_changed:
            self.sessions.disconnect_all("mã PIN vừa được thay đổi trên PC")

        if new_cfg.get("save_dir") != old_cfg.get("save_dir"):
            self.sessions.add_log("config", f"Đã đổi thư mục lưu sang: {new_cfg['save_dir']}")

        if self.discovery:
            self.discovery.broadcast_announce()

        return web.json_response({"ok": True, "config": new_cfg})

    async def api_admin_pick_folder(self, request: web.Request) -> web.Response:
        self._require_localhost(request)
        current = self.config.get("save_dir")
        selected = await asyncio.to_thread(_pick_folder_windows, current)
        if not selected:
            return web.json_response({"ok": True, "cancelled": True})
        new_cfg = self.config.update({"save_dir": selected})
        self.sessions.add_log("config", f"Đã chọn thư mục lưu: {new_cfg['save_dir']}")
        return web.json_response({"ok": True, "cancelled": False, "save_dir": new_cfg["save_dir"], "config": new_cfg})

    async def api_admin_open_folder(self, request: web.Request) -> web.Response:
        self._require_localhost(request)
        ok = await asyncio.to_thread(_open_folder_os, self.config.get("save_dir"))
        return web.json_response({"ok": ok})

    async def api_admin_kick(self, request: web.Request) -> web.Response:
        self._require_localhost(request)
        body = await request.json()
        short_id = str(body.get("id", ""))
        ok = self.sessions.disconnect_by_short_id(short_id)
        return web.json_response({"ok": ok})

    async def api_admin_disconnect_all(self, request: web.Request) -> web.Response:
        self._require_localhost(request)
        count = self.sessions.disconnect_all("ngắt toàn bộ từ PC")
        return web.json_response({"ok": True, "disconnected": count})

    async def api_admin_check_update(self, request: web.Request) -> web.Response:
        self._require_localhost(request)
        releases_page = f"https://github.com/{__repo__}/releases"

        def _parse_ver(v: str) -> tuple[int, ...]:
            clean = v.strip().lstrip("vV")
            nums = []
            for p in clean.split("."):
                try:
                    nums.append(int(p))
                except ValueError:
                    nums.append(0)
            return tuple(nums)

        def _fetch_latest() -> dict[str, Any]:
            api_url = f"https://api.github.com/repos/{__repo__}/releases/latest"
            req = urllib.request.Request(
                api_url,
                headers={"User-Agent": f"Send2All/{__version__}", "Accept": "application/vnd.github.v3+json"},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            tag = str(data.get("tag_name", "")).lstrip("vV")
            html_url = str(data.get("html_url", releases_page))
            has_update = bool(tag) and (_parse_ver(tag) > _parse_ver(__version__))
            return {
                "ok": True,
                "current_version": __version__,
                "latest_version": tag or __version__,
                "has_update": has_update,
                "release_url": html_url,
            }

        try:
            result = await asyncio.to_thread(_fetch_latest)
            return web.json_response(result)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return web.json_response({
                    "ok": True,
                    "current_version": __version__,
                    "latest_version": __version__,
                    "has_update": False,
                    "release_url": releases_page,
                })
            return web.json_response({"ok": False, "release_url": releases_page}, status=200)
        except Exception:
            return web.json_response({"ok": False, "release_url": releases_page}, status=200)

    async def api_admin_shutdown(self, request: web.Request) -> web.Response:
        self._require_localhost(request)
        if callable(self._on_shutdown):
            loop = asyncio.get_running_loop()
            loop.call_later(0.25, self._on_shutdown)
        return web.json_response({"ok": True})
