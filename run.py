"""Entry point for Send2All Web Hub v2.0.0 (Windows PC / Cross-platform)."""

from __future__ import annotations

import argparse
import asyncio
import sys
import threading
import time
import webbrowser

from aiohttp import web

from send2all import __app_name__, __version__
from send2all.config import ConfigManager, get_lan_ips
from send2all.server import Send2AllServer


def _open_browser_delayed(url: str, delay: float = 1.0) -> None:
    def _worker() -> None:
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


async def _serve(server: Send2AllServer, host: str, port: int, open_browser: bool) -> None:
    runner = web.AppRunner(server.app)
    await runner.setup()
    site = web.TCPSite(runner, host=host, port=port)
    await site.start()

    cfg = server.config.get_all()
    ips = get_lan_ips()
    pc_url = f"http://127.0.0.1:{port}/pc"

    print("=" * 60)
    print(f"  {__app_name__} Hub v{__version__} - DANG CHAY")
    print("=" * 60)
    print(f"  Bang dieu khien PC : {pc_url}")
    if ips:
        for ip in ips:
            print(f"  Mo tren iPhone/Android: http://{ip}:{port}/mobile")
    else:
        print("  Canh bao: Khong tim thay IP mang LAN.")
    print(f"  Thu muc luu PC     : {cfg['save_dir']}")
    print(f"  Tu dong chia YYYY-MM: {'BAT' if cfg['organize_by_month'] else 'TAT'}")
    print(f"  Ma PIN hien tai    : {'BAT (' + cfg['pin_code'] + ')' if cfg['pin_enabled'] else 'TAT'}")
    print("=" * 60)
    print("  Nhan Ctrl+C de dung may chu.")

    if open_browser:
        _open_browser_delayed(pc_url, delay=0.9)

    try:
        while True:
            await asyncio.sleep(3600)
    except (asyncio.CancelledError, KeyboardInterrupt):
        pass
    finally:
        await runner.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser(description=f"{__app_name__} Hub v{__version__}")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=0, help="Override port (default from config: 53317)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open PC dashboard in browser")
    args = parser.parse_args()

    cfg = ConfigManager()
    port = args.port if args.port > 0 else int(cfg.get("port", 53317))
    server = Send2AllServer(cfg)

    try:
        asyncio.run(_serve(server, args.host, port, open_browser=not args.no_browser))
    except KeyboardInterrupt:
        print("\nDa dung Send2All Hub.")
        sys.exit(0)


if __name__ == "__main__":
    main()
