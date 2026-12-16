"""Entry point & single-instance smart launcher for Send2All Web Hub v2.1.0."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import threading
import time
import urllib.request
import webbrowser

from aiohttp import web

from send2all import __app_name__, __version__
from send2all.config import ConfigManager, get_lan_ips
from send2all.server import Send2AllServer


def _safe_print(msg: str) -> None:
    try:
        if sys.stdout is not None:
            print(msg, flush=True)
    except Exception:
        pass


def _is_already_running(port: int) -> bool:
    """Check if another Send2All Hub instance is already listening on localhost:port."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/info", timeout=0.6) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                return data.get("app") == __app_name__
    except Exception:
        return False
    return False


def _open_browser_delayed(url: str, delay: float = 0.8) -> None:
    def _worker() -> None:
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


async def _serve(cfg: ConfigManager, host: str, port: int, open_browser: bool) -> None:
    stop_event = asyncio.Event()

    def request_shutdown() -> None:
        stop_event.set()

    server = Send2AllServer(cfg, enable_discovery=True, on_shutdown=request_shutdown)
    runner = web.AppRunner(server.app)
    await runner.setup()
    site = web.TCPSite(runner, host=host, port=port)
    await site.start()
    server.start_discovery()

    state_cfg = server.config.get_all()
    ips = get_lan_ips()
    pc_url = f"http://127.0.0.1:{port}/pc"

    _safe_print("=" * 60)
    _safe_print(f"  {__app_name__} Hub v{__version__} - DANG CHAY")
    _safe_print("=" * 60)
    _safe_print(f"  Bang dieu khien PC   : {pc_url}")
    if ips:
        for ip in ips:
            _safe_print(f"  Mo tren dien thoai   : http://{ip}:{port}/mobile")
    _safe_print(f"  Quet LAN tu dong UDP : 53318 (Broadcast + Multicast)")
    _safe_print(f"  Thu muc luu PC       : {state_cfg['save_dir']}")
    _safe_print(f"  Tu dong chia YYYY-MM : {'BAT' if state_cfg['organize_by_month'] else 'TAT'}")
    _safe_print("=" * 60)

    if open_browser:
        _open_browser_delayed(pc_url, delay=0.7)

    try:
        await stop_event.wait()
    except (asyncio.CancelledError, KeyboardInterrupt):
        pass
    finally:
        server.stop_discovery()
        await runner.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser(description=f"{__app_name__} Hub v{__version__}")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=0, help="Override port (default from config: 53317)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open PC dashboard in browser")
    args = parser.parse_args()

    cfg = ConfigManager()
    port = args.port if args.port > 0 else int(cfg.get("port", 53317))

    # Smart Single-Instance Shortcut behavior:
    # If already running, just open the PC Dashboard immediately instead of failing on port conflict!
    if _is_already_running(port):
        if not args.no_browser:
            webbrowser.open(f"http://127.0.0.1:{port}/pc")
        return

    try:
        asyncio.run(_serve(cfg, args.host, port, open_browser=not args.no_browser))
    except KeyboardInterrupt:
        _safe_print("\nDa dung Send2All Hub.")
        sys.exit(0)


if __name__ == "__main__":
    main()
