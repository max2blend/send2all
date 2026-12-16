"""Shared Anti-Tamper Dynamic VietQR Coffee Donate module (shared with max2blend/Viewdwg)."""

from __future__ import annotations

import hashlib
from typing import Any

import qrcode

_BANK_BIN_BYTES = (0x39, 0x37, 0x30, 0x34, 0x30, 0x37)
_ACC_BYTES = (0x31, 0x39, 0x30, 0x33, 0x32, 0x33, 0x36, 0x35, 0x34, 0x35, 0x34, 0x35, 0x34, 0x31)
_OWNER_BYTES = (0x4E, 0x47, 0x55, 0x59, 0x45, 0x4E, 0x20, 0x4D, 0x49, 0x4E, 0x48, 0x20, 0x54, 0x55)
_BANK_BYTES = (0x54, 0x45, 0x43, 0x48, 0x43, 0x4F, 0x4D, 0x42, 0x41, 0x4E, 0x4B)
_INTEGRITY_SHA256 = "2d275e9a7d5da956ea2673098a412a26ffc24228d60284747846c932523e8a11"


def _decode(seq: tuple[int, ...]) -> str:
    return "".join(chr(b) for b in seq)


def _tlv(tag: str, val: str) -> str:
    return f"{tag}{len(val):02d}{val}"


def _crc16_ccitt(data: str) -> str:
    crc = 0xFFFF
    for ch in data.encode("ascii"):
        crc ^= ch << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def _build_qr_svg(payload: str) -> str:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=1,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    size = len(matrix)
    rects: list[str] = []
    for y, row in enumerate(matrix):
        for x, cell in enumerate(row):
            if cell:
                rects.append(f'<rect x="{x}" y="{y}" width="1" height="1"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'width="220" height="220" shape-rendering="crispEdges">'
        f'<rect width="{size}" height="{size}" fill="#ffffff"/>'
        f'<g fill="#0B2545">{"".join(rects)}</g></svg>'
    )


def get_donate_payload() -> dict[str, Any]:
    bank_bin = _decode(_BANK_BIN_BYTES)
    acc = _decode(_ACC_BYTES)
    owner = _decode(_OWNER_BYTES)
    bank = _decode(_BANK_BYTES)

    beneficiary = _tlv("00", bank_bin) + _tlv("01", acc)
    merchant = _tlv("00", "A000000727") + _tlv("01", beneficiary) + _tlv("02", "QRIBFTTA")
    raw = _tlv("00", "01") + _tlv("01", "11") + _tlv("38", merchant) + _tlv("53", "704") + _tlv("58", "VN") + "6304"
    vietqr = raw + _crc16_ccitt(raw)

    digest = hashlib.sha256(f"{bank_bin}|{acc}|{owner}|{vietqr}".encode("utf-8")).hexdigest()
    if digest != _INTEGRITY_SHA256:
        return {"ok": False, "error": "Thông tin VietQR đã bị thay đổi trái phép."}

    formatted_acc = f"{acc[:4]} {acc[4:8]} {acc[8:12]} {acc[12:]}"
    return {
        "ok": True,
        "bank": bank,
        "owner": owner,
        "acc": acc,
        "formatted_acc": formatted_acc,
        "qr_svg": _build_qr_svg(vietqr),
    }
