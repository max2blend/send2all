"""End-to-end automated verification for Send2All Web Hub v2.0.0."""

from __future__ import annotations

import asyncio
import io
import os
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from aiohttp import ClientSession, FormData, web
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from send2all.config import ConfigManager
from send2all.server import Send2AllServer


def _make_jpeg_with_exif(exif_datetime: str) -> bytes:
    img = Image.new("RGB", (120, 90), color=(11, 37, 69))
    exif = img.getexif()
    exif[36867] = exif_datetime  # DateTimeOriginal
    exif[306] = exif_datetime    # DateTime
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


async def run_tests() -> None:
    with tempfile.TemporaryDirectory(prefix="s2a_test_") as tmp:
        tmp_path = Path(tmp)
        save_dir = tmp_path / "MyPhotos"
        cfg_file = tmp_path / "config.json"

        cfg = ConfigManager(path=cfg_file)
        # Verify fresh install generates unique node_id and unique 6-digit PIN automatically
        assert len(cfg.get("node_id")) == 4
        assert len(cfg.get("pin_code")) == 6 and cfg.get("pin_code").isdigit()

        cfg.update({
            "save_dir": str(save_dir),
            "organize_by_month": True,
            "pin_enabled": True,
            "pin_code": "8899",
            "device_name": "Test-PC",
        })

        server = Send2AllServer(cfg, enable_discovery=True, discovery_port=53398)
        runner = web.AppRunner(server.app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        server.start_discovery()
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        base = f"http://127.0.0.1:{port}"

        # Spawn a second genuine Send2All peer on the same discovery UDP port to test auto-discovery!
        cfg_peer = ConfigManager(path=tmp_path / "config_peer.json")
        cfg_peer.update({
            "save_dir": str(tmp_path / "PeerPhotos"),
            "pin_enabled": False,
            "device_name": "Laptop-DongNghiep",
            "port": 53319,
        })
        peer_server = Send2AllServer(cfg_peer, enable_discovery=True, discovery_port=53398)
        peer_server.start_discovery()

        try:
            async with ClientSession() as client:
                # 1. Public /api/info
                async with client.get(f"{base}/api/info") as r:
                    assert r.status == 200
                    info = await r.json()
                    assert info["app"] == "Send2All"
                    assert info["version"] == "2.3.0"
                    assert len(info["node_id"]) == 4
                    assert info["pin_enabled"] is True
                    assert "pin_code" not in info  # Never leak PIN publicly!

                # 1b. Shared Anti-Tamper Coffee Donate VietQR endpoint
                async with client.get(f"{base}/api/donate") as r:
                    assert r.status == 200
                    don = await r.json()
                    assert don["ok"] is True
                    assert don["bank"] == "TECHCOMBANK"
                    assert don["owner"] == "NGUYEN MINH TU"
                    assert don["acc"] == "19032365454541"
                    assert "<svg" in don["qr_svg"]

                # 1c. Verify 6-language i18n dictionary asset is served cleanly
                async with client.get(f"{base}/i18n.js") as r:
                    assert r.status == 200
                    i18n_src = await r.text()
                    for lang_marker in ['code: "vi"', 'code: "en"', 'code: "zh"', 'code: "th"', 'code: "ja"', 'code: "ko"']:
                        assert lang_marker in i18n_src, f"Missing {lang_marker}"

                # 2. Wrong PIN rejected
                async with client.post(f"{base}/api/auth/login", json={"pin": "0000", "device_name": "iPhone Test"}) as r:
                    assert r.status == 401

                # 3. Correct user-defined PIN accepted
                async with client.post(f"{base}/api/auth/login", json={"pin": "8899", "device_name": "iPhone Test"}) as r:
                    assert r.status == 200
                    auth = await r.json()
                    token = auth["token"]
                    assert auth["pc_name"] == "Test-PC"

                headers = {"X-Send2All-Token": token}

                # 4. Upload JPEG with real EXIF date 2025:08:19 10:30:00 -> must save to 2025-08/
                jpg_bytes = _make_jpeg_with_exif("2025:08:19 10:30:00")
                up_headers = {
                    **headers,
                    "X-File-Name": "IMG_EXIF.jpg",
                    "X-Taken-At": str(int(datetime(2026, 12, 1).timestamp() * 1000)),
                }
                async with client.post(f"{base}/api/upload", data=jpg_bytes, headers=up_headers) as r:
                    assert r.status == 200
                    res = await r.json()
                    assert res["ok"] is True
                    assert res["skipped"] is False
                    assert res["year_month"] == "2025-08"
                    assert res["rel_path"] == "2025-08/IMG_EXIF.jpg"
                saved_exif = save_dir / "2025-08" / "IMG_EXIF.jpg"
                assert saved_exif.is_file()
                assert saved_exif.stat().st_size == len(jpg_bytes)
                assert datetime.fromtimestamp(saved_exif.stat().st_mtime).year == 2025

                # 5. Duplicate check detects existing file in 2025-08/
                async with client.post(
                    f"{base}/api/upload/check",
                    headers=headers,
                    json={"files": [{"key": "k1", "name": "IMG_EXIF.jpg", "size": len(jpg_bytes), "year_month": "2025-08"}]},
                ) as r:
                    assert r.status == 200
                    chk = await r.json()
                    assert chk["existing"].get("k1") == "2025-08/IMG_EXIF.jpg"

                # 6. Upload non-EXIF video using client taken_at -> saves to 2026-03/
                vid_ts = int(datetime(2026, 3, 12, 15, 0, 0).timestamp() * 1000)
                vid_bytes = b"\x00\x00\x00\x18ftypqt  dummy_live_video_payload"
                async with client.post(
                    f"{base}/api/upload",
                    data=vid_bytes,
                    headers={**headers, "X-File-Name": "IMG_LIVE.mov", "X-Taken-At": str(vid_ts)},
                ) as r:
                    assert r.status == 200
                    res = await r.json()
                    assert res["rel_path"] == "2026-03/IMG_LIVE.mov"
                assert (save_dir / "2026-03" / "IMG_LIVE.mov").is_file()

                # 7. Apple Shortcuts upload (wrong PIN -> 401; right PIN multipart -> saves to YYYY-MM)
                async with client.post(f"{base}/api/shortcut/upload", data=b"abc", headers={"X-Send2All-Pin": "wrong"}) as r:
                    assert r.status == 401

                jpg_shortcut = _make_jpeg_with_exif("2026:11:05 09:15:00")
                form = FormData()
                form.add_field("file", jpg_shortcut, filename="IMG_SHORTCUT.jpg", content_type="image/jpeg")
                async with client.post(f"{base}/api/shortcut/upload", data=form, headers={"X-Send2All-Pin": "8899"}) as r:
                    assert r.status == 200
                    sc = await r.json()
                    assert sc["rel_path"] == "2026-11/IMG_SHORTCUT.jpg"
                assert (save_dir / "2026-11" / "IMG_SHORTCUT.jpg").is_file()

                # 8. PC Timeline returns all 3 months sorted newest first + thumbnail + zip download
                async with client.get(f"{base}/api/pc/timeline", headers=headers) as r:
                    assert r.status == 200
                    tl = await r.json()
                    assert tl["total_files"] == 3
                    assert tl["months"] == ["2026-11", "2026-03", "2025-08"]
                    all_ids = [it["id"] for g in tl["groups"] for it in g["items"]]
                    img_id = tl["groups"][0]["items"][0]["id"]

                async with client.get(f"{base}/api/pc/thumb/{img_id}", headers=headers) as r:
                    assert r.status == 200
                    thumb_bytes = await r.read()
                    assert len(thumb_bytes) > 100

                async with client.post(f"{base}/api/pc/download-zip", headers=headers, json={"ids": all_ids, "label": "all"}) as r:
                    assert r.status == 200
                    zbytes = await r.read()
                    with zipfile.ZipFile(io.BytesIO(zbytes), "r") as zf:
                        names = sorted(zf.namelist())
                        assert names == [
                            "2025-08/IMG_EXIF.jpg",
                            "2026-03/IMG_LIVE.mov",
                            "2026-11/IMG_SHORTCUT.jpg",
                        ]

                # 9. Admin state on localhost shows real session & real logs
                async with client.get(f"{base}/api/admin/state") as r:
                    assert r.status == 200
                    adm = await r.json()
                    assert len(adm["sessions"]) == 1
                    assert adm["sessions"][0]["device_name"] == "iPhone Test"
                    assert adm["sessions"][0]["files_uploaded"] == 2

                # 10. Real UDP LAN Discovery finds the 2nd Send2All PC!
                async with client.post(f"{base}/api/peers/scan") as r:
                    assert r.status == 200
                    scan_data = await r.json()
                    peer_names = [p["device_name"] for p in scan_data["peers"]]
                    assert "Laptop-DongNghiep" in peer_names, f"Expected Laptop-DongNghiep in {peer_names}"

                # Stop 2nd peer cleanly -> BYE removes it from peer list
                peer_server.stop_discovery()
                await asyncio.sleep(0.2)
                async with client.get(f"{base}/api/peers") as r:
                    assert r.status == 200
                    after_bye = await r.json()
                    assert all(p["device_name"] != "Laptop-DongNghiep" for p in after_bye["peers"])

                # 11. Per-device isolation prevents filename collisions across two handheld devices!
                cfg.update({"organize_by_device": True})
                async with client.post(
                    f"{base}/api/auth/login",
                    json={"pin": "8899", "device_name": "iPhone-An", "device_id": "DEV_AN_01"},
                ) as r:
                    tok_an = (await r.json())["token"]
                async with client.post(
                    f"{base}/api/auth/login",
                    json={"pin": "8899", "device_name": "iPhone-Binh", "device_id": "DEV_BINH_02"},
                ) as r:
                    tok_binh = (await r.json())["token"]

                for tok, dev in [(tok_an, "iPhone-An"), (tok_binh, "iPhone-Binh")]:
                    async with client.post(
                        f"{base}/api/upload",
                        data=jpg_bytes,
                        headers={"X-Send2All-Token": tok, "X-File-Name": "IMG_0001.jpg"},
                    ) as r:
                        assert r.status == 200
                        up = await r.json()
                        assert up["rel_path"] == f"{dev}/2025-08/IMG_0001.jpg"
                assert (save_dir / "iPhone-An" / "2025-08" / "IMG_0001.jpg").is_file()
                assert (save_dir / "iPhone-Binh" / "2025-08" / "IMG_0001.jpg").is_file()

                # Reconnecting same device_id replaces old session without creating duplicates
                async with client.post(
                    f"{base}/api/auth/login",
                    json={"pin": "8899", "device_name": "iPhone-An", "device_id": "DEV_AN_01"},
                ) as r:
                    assert r.status == 200
                async with client.get(f"{base}/api/admin/state") as r:
                    sessions = (await r.json())["sessions"]
                    an_sessions = [s for s in sessions if s["device_id"] == "DEV_AN_01"]
                    assert len(an_sessions) == 1

                # 12. Instant disconnect from phone revokes session immediately
                async with client.post(f"{base}/api/auth/disconnect", headers=headers) as r:
                    assert r.status == 200
                async with client.get(f"{base}/api/auth/status", headers=headers) as r:
                    assert r.status == 401

                print("ALL 13 END-TO-END TESTS (6-LANG i18n + MULTI-DEVICE + LAN DISCOVERY + VIETQR DONATE) PASSED 100%!")
        finally:
            peer_server.stop_discovery()
            server.stop_discovery()
            await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(run_tests())
