"""Real EXIF/Video capture date extraction, YYYY-MM organizer, and PC timeline indexer."""

from __future__ import annotations

import hashlib
import os
import re
import struct
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import ExifTags, Image, ImageOps

try:
    import pillow_heif  # type: ignore

    pillow_heif.register_heif_opener()
    HAS_HEIF = True
except Exception:
    HAS_HEIF = False

IMAGE_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp",
    ".heic", ".heif", ".tif", ".tiff", ".avif", ".dng",
}
VIDEO_EXTS = {
    ".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".3gp", ".mts",
}

INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
EXIF_DATE_RE = re.compile(r"(\d{4})[:\-](\d{2})[:\-](\d{2})[ T](\d{2}):(\d{2}):(\d{2})")
FILENAME_DATE_PATTERNS = [
    # IMG_20261115_143022 / PXL_20261115_... / VID_20261115_...
    re.compile(r"(?:^|[^\d])(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])[_\-]?([01]\d|2[0-3])?([0-5]\d)?([0-5]\d)?"),
    # 2026-11-15 or 2026_11_15
    re.compile(r"(?:^|[^\d])(20\d{2})[\-_](0[1-9]|1[0-2])[\-_](0[1-9]|[12]\d|3[01])(?:[^\d]|$)"),
]

# Mac epoch offset (1904-01-01 to 1970-01-01) in seconds
MAC_EPOCH_OFFSET = 2082844800

THUMBS_DIR_NAME = ".send2all_thumbs"


def sanitize_filename(name: str) -> str:
    """Keep basename only and strip illegal filesystem characters."""
    clean = os.path.basename(name.replace("\\", "/")).strip()
    clean = INVALID_FILENAME_CHARS.sub("_", clean)
    clean = clean.strip(". ")
    if not clean:
        clean = f"file_{int(time.time())}"
    return clean


def classify_media_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext in IMAGE_EXTS:
        return "image"
    if ext in VIDEO_EXTS:
        return "video"
    return "file"


def _parse_exif_date_str(val: str) -> datetime | None:
    if not val:
        return None
    m = EXIF_DATE_RE.search(str(val))
    if not m:
        return None
    y, mo, d, hh, mm, ss = (int(x) for x in m.groups())
    if y < 1990 or y > 2100:
        return None
    try:
        return datetime(y, mo, d, hh, mm, ss)
    except ValueError:
        return None


def _extract_exif_from_pillow(path: Path) -> datetime | None:
    try:
        with Image.open(path) as img:
            exif = img.getexif()
            if not exif:
                return None
            # Check Exif SubIFD (0x8769) first for DateTimeOriginal (36867) / DateTimeDigitized (36868)
            try:
                exif_ifd = exif.get_ifd(0x8769)
                for tag_id in (36867, 36868):
                    val = exif_ifd.get(tag_id)
                    if val:
                        dt = _parse_exif_date_str(val)
                        if dt:
                            return dt
            except Exception:
                pass
            # Fallback to top-level IFD0 DateTime (306)
            for tag_id in (36867, 36868, 306):
                val = exif.get(tag_id)
                if val:
                    dt = _parse_exif_date_str(val)
                    if dt:
                        return dt
    except Exception:
        return None
    return None


def _extract_exif_from_raw_bytes(path: Path, max_bytes: int = 262144) -> datetime | None:
    """Lightweight scanner for EXIF ASCII timestamps inside HEIC/HEIF/JPEG headers."""
    try:
        with open(path, "rb") as f:
            head = f.read(max_bytes)
        idx = head.find(b"Exif\x00\x00")
        if idx == -1:
            return None
        tiff_start = idx + 6
        if tiff_start + 8 > len(head):
            return None
        endian = head[tiff_start : tiff_start + 2]
        if endian == b"II":
            bo = "<"
        elif endian == b"MM":
            bo = ">"
        else:
            return None

        def read_u16(pos: int) -> int:
            return struct.unpack(bo + "H", head[pos : pos + 2])[0]

        def read_u32(pos: int) -> int:
            return struct.unpack(bo + "I", head[pos : pos + 4])[0]

        ifd0_offset = read_u32(tiff_start + 4)

        def scan_ifd(offset: int) -> tuple[datetime | None, int | None]:
            pos = tiff_start + offset
            if pos + 2 > len(head):
                return None, None
            count = read_u16(pos)
            pos += 2
            found_dt: datetime | None = None
            exif_sub_offset: int | None = None
            for _ in range(min(count, 128)):
                if pos + 12 > len(head):
                    break
                tag = read_u16(pos)
                typ = read_u16(pos + 2)
                num = read_u32(pos + 4)
                val_off = read_u32(pos + 8)
                if tag == 0x8769:  # ExifIFD pointer
                    exif_sub_offset = val_off
                elif tag in (0x9003, 0x9004, 0x0132) and typ == 2 and 19 <= num <= 64:
                    str_pos = tiff_start + val_off
                    if str_pos + num <= len(head):
                        raw = head[str_pos : str_pos + num].decode("ascii", errors="ignore")
                        dt = _parse_exif_date_str(raw)
                        if dt:
                            if tag == 0x9003:  # DateTimeOriginal has highest priority
                                return dt, exif_sub_offset
                            found_dt = found_dt or dt
                pos += 12
            return found_dt, exif_sub_offset

        dt0, sub_off = scan_ifd(ifd0_offset)
        if sub_off is not None:
            dt_sub, _ = scan_ifd(sub_off)
            if dt_sub:
                return dt_sub
        return dt0
    except Exception:
        return None


def _extract_mp4_mov_date(path: Path) -> datetime | None:
    """Read creation_time from MP4/MOV moov -> mvhd atom (pure Python)."""
    try:
        file_size = path.stat().st_size
        with open(path, "rb") as f:
            pos = 0
            while pos + 8 <= file_size:
                f.seek(pos)
                header = f.read(8)
                if len(header) < 8:
                    break
                size, atom_type = struct.unpack(">I4s", header)
                header_len = 8
                if size == 1:
                    ext = f.read(8)
                    if len(ext) < 8:
                        break
                    size = struct.unpack(">Q", ext)[0]
                    header_len = 16
                elif size == 0:
                    size = file_size - pos

                if size < header_len:
                    break

                if atom_type == b"moov":
                    moov_end = min(pos + size, file_size)
                    inner = pos + header_len
                    while inner + 8 <= moov_end:
                        f.seek(inner)
                        ih = f.read(8)
                        if len(ih) < 8:
                            break
                        isize, itype = struct.unpack(">I4s", ih)
                        ih_len = 8
                        if isize == 1:
                            ext2 = f.read(8)
                            if len(ext2) < 8:
                                break
                            isize = struct.unpack(">Q", ext2)[0]
                            ih_len = 16
                        elif isize == 0:
                            isize = moov_end - inner
                        if isize < ih_len:
                            break
                        if itype == b"mvhd":
                            f.seek(inner + ih_len)
                            ver = struct.unpack(">B", f.read(1))[0]
                            f.read(3)  # flags
                            if ver == 1:
                                ctime = struct.unpack(">Q", f.read(8))[0]
                            else:
                                ctime = struct.unpack(">I", f.read(4))[0]
                            unix_ts = ctime - MAC_EPOCH_OFFSET
                            if 631152000 <= unix_ts <= 4102444800:  # 1990..2100
                                return datetime.fromtimestamp(unix_ts)
                            return None
                        inner += isize
                    return None
                pos += size
    except Exception:
        return None
    return None


def _extract_date_from_filename(filename: str) -> datetime | None:
    for pat in FILENAME_DATE_PATTERNS:
        m = pat.search(filename)
        if m:
            groups = m.groups()
            y, mo, d = int(groups[0]), int(groups[1]), int(groups[2])
            hh = int(groups[3]) if len(groups) > 3 and groups[3] else 12
            mm = int(groups[4]) if len(groups) > 4 and groups[4] else 0
            ss = int(groups[5]) if len(groups) > 5 and groups[5] else 0
            try:
                return datetime(y, mo, d, hh, mm, ss)
            except ValueError:
                continue
    return None


def extract_capture_datetime(
    path: Path,
    client_taken_ms: int | float | None = None,
) -> datetime:
    """
    Determine real capture datetime in priority order:
    1. Embedded EXIF DateTimeOriginal (JPEG/PNG/WebP/TIFF/HEIC)
    2. MP4/MOV container creation_time (mvhd)
    3. Client-provided taken_at timestamp (from JS EXIF or file.lastModified)
    4. Filename date pattern (e.g. IMG_20261115_143022.jpg)
    5. File modification time on disk / current time
    """
    ext = path.suffix.lower()

    if ext in IMAGE_EXTS:
        dt = _extract_exif_from_pillow(path)
        if dt:
            return dt
        dt = _extract_exif_from_raw_bytes(path)
        if dt:
            return dt
    elif ext in VIDEO_EXTS:
        dt = _extract_mp4_mov_date(path)
        if dt:
            return dt

    if client_taken_ms:
        try:
            ts = float(client_taken_ms)
            if ts > 1e11:  # milliseconds
                ts /= 1000.0
            if 631152000 <= ts <= 4102444800:
                return datetime.fromtimestamp(ts)
        except Exception:
            pass

    dt = _extract_date_from_filename(path.name)
    if dt:
        return dt

    try:
        return datetime.fromtimestamp(path.stat().st_mtime)
    except Exception:
        return datetime.now()


def year_month_str(dt: datetime) -> str:
    return f"{dt.year:04d}-{dt.month:02d}"


def sanitize_folder_name(name: str) -> str:
    """Sanitize a device display name for safe use as a subfolder."""
    clean = INVALID_FILENAME_CHARS.sub("_", (name or "").strip())
    clean = clean.strip(". ")
    return clean[:48] or "Device"


def resolve_destination_path(
    save_dir: str | Path,
    filename: str,
    taken_dt: datetime,
    organize_by_month: bool = True,
    incoming_size: int | None = None,
    device_folder: str | None = None,
) -> tuple[Path, bool, str]:
    """
    Compute destination path for an uploaded file.
    Supports optional per-device subfolder + YYYY-MM capture month subfolder:
      <save_dir>/[<device_folder>/][<YYYY-MM>/]<filename>
    Returns (dest_path, is_exact_duplicate, subfolder_name).
    """
    root = Path(save_dir).resolve()
    clean_name = sanitize_filename(filename)

    sub_parts: list[str] = []
    if device_folder:
        sub_parts.append(sanitize_folder_name(device_folder))
    if organize_by_month:
        sub_parts.append(year_month_str(taken_dt))

    if sub_parts:
        target_dir = root.joinpath(*sub_parts)
        sub_label = "/".join(sub_parts)
    else:
        target_dir = root
        sub_label = ""

    target_dir.mkdir(parents=True, exist_ok=True)
    candidate = target_dir / clean_name

    # If exact same name + exact same size already exists -> duplicate
    if candidate.exists() and incoming_size is not None:
        try:
            if candidate.stat().st_size == incoming_size:
                return candidate, True, sub_label
        except Exception:
            pass

    # Avoid silently overwriting a different file with the same name
    if candidate.exists():
        stem = candidate.stem
        suffix = candidate.suffix
        counter = 1
        while True:
            alt = target_dir / f"{stem} ({counter}){suffix}"
            if alt.exists() and incoming_size is not None:
                try:
                    if alt.stat().st_size == incoming_size:
                        return alt, True, sub_label
                except Exception:
                    pass
            if not alt.exists():
                candidate = alt
                break
            counter += 1

    return candidate, False, sub_label


def check_file_exists_in_pc(
    save_dir: str | Path,
    filename: str,
    size: int,
    year_month: str | None = None,
    organize_by_month: bool = True,
    device_folder: str | None = None,
) -> str | None:
    """
    Check if a file with the same sanitized name and byte size already exists in PC save_dir.
    Respects per-device isolation when device_folder is set so two users with IMG_0001.JPG don't collide!
    """
    root = Path(save_dir).resolve()
    clean_name = sanitize_filename(filename)
    base_dir = root / sanitize_folder_name(device_folder) if device_folder else root

    candidates: list[Path] = []
    if organize_by_month and year_month and re.fullmatch(r"\d{4}-\d{2}", year_month):
        candidates.append(base_dir / year_month / clean_name)
    candidates.append(base_dir / clean_name)

    for c in candidates:
        if c.is_file():
            try:
                if c.stat().st_size == size:
                    return str(c.relative_to(root)).replace("\\", "/")
            except Exception:
                pass

    # Also check one-level YYYY-MM subdirectories inside base_dir
    try:
        if base_dir.is_dir():
            for entry in base_dir.iterdir():
                if entry.is_dir() and not entry.name.startswith("."):
                    c = entry / clean_name
                    if c.is_file():
                        try:
                            if c.stat().st_size == size:
                                return str(c.relative_to(root)).replace("\\", "/")
                        except Exception:
                            pass
    except Exception:
        pass

    return None


def make_file_id(rel_path: str) -> str:
    return hashlib.sha256(rel_path.replace("\\", "/").encode("utf-8")).hexdigest()[:20]


class PCTimelineIndex:
    """Scans save_dir and serves real PC timeline metadata + cached lightweight thumbnails."""

    def __init__(self) -> None:
        self._id_to_path: dict[str, Path] = {}
        self._date_cache: dict[tuple[str, float, int], float] = {}

    def scan(self, save_dir: str | Path) -> dict[str, Any]:
        root = Path(save_dir).resolve()
        root.mkdir(parents=True, exist_ok=True)

        items: list[dict[str, Any]] = []
        new_map: dict[str, Path] = {}

        for dirpath, dirnames, filenames in os.walk(root):
            # Skip hidden folders such as .send2all_thumbs
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for fn in filenames:
                if fn.startswith("."):
                    continue
                full = Path(dirpath) / fn
                try:
                    st = full.stat()
                except OSError:
                    continue
                if st.st_size <= 0:
                    continue

                rel = str(full.relative_to(root)).replace("\\", "/")
                fid = make_file_id(rel)
                new_map[fid] = full

                cache_key = (rel, st.st_mtime, st.st_size)
                if cache_key in self._date_cache:
                    taken_ts = self._date_cache[cache_key]
                else:
                    # Fast path: if parent folder is already YYYY-MM and file isn't image, use mtime;
                    # for images without cached EXIF, read EXIF once and cache!
                    dt = extract_capture_datetime(full)
                    taken_ts = dt.timestamp()
                    self._date_cache[cache_key] = taken_ts

                dt_obj = datetime.fromtimestamp(taken_ts)
                ym = year_month_str(dt_obj)
                media_type = classify_media_type(fn)

                items.append({
                    "id": fid,
                    "name": fn,
                    "rel_path": rel,
                    "size": st.st_size,
                    "type": media_type,
                    "taken_ts": int(taken_ts * 1000),
                    "year_month": ym,
                    "date_str": dt_obj.strftime("%d/%m/%Y"),
                    "has_thumb": media_type == "image" and (full.suffix.lower() not in {".heic", ".heif"} or HAS_HEIF),
                })

        self._id_to_path = new_map

        # Sort newest first
        items.sort(key=lambda x: x["taken_ts"], reverse=True)

        # Group by YYYY-MM
        groups_map: dict[str, list[dict[str, Any]]] = {}
        for item in items:
            groups_map.setdefault(item["year_month"], []).append(item)

        months = sorted(groups_map.keys(), reverse=True)
        groups = [
            {
                "year_month": ym,
                "count": len(groups_map[ym]),
                "total_size": sum(x["size"] for x in groups_map[ym]),
                "items": groups_map[ym],
            }
            for ym in months
        ]

        return {
            "save_dir": str(root),
            "total_files": len(items),
            "total_size": sum(x["size"] for x in items),
            "months": months,
            "groups": groups,
        }

    def get_file_path(self, file_id: str, save_dir: str | Path) -> Path | None:
        target = self._id_to_path.get(file_id)
        if not target or not target.is_file():
            # Refresh index once in case server restarted
            self.scan(save_dir)
            target = self._id_to_path.get(file_id)
        if not target or not target.is_file():
            return None
        # Strict containment check
        root = Path(save_dir).resolve()
        try:
            target.resolve().relative_to(root)
        except ValueError:
            return None
        return target

    def get_or_create_thumbnail(self, file_id: str, save_dir: str | Path) -> Path | None:
        target = self.get_file_path(file_id, save_dir)
        if not target:
            return None
        if classify_media_type(target.name) != "image":
            return None

        root = Path(save_dir).resolve()
        thumbs_dir = root / THUMBS_DIR_NAME
        thumbs_dir.mkdir(parents=True, exist_ok=True)
        # Hide thumbnail cache folder on Windows
        if os.name == "nt":
            try:
                import ctypes
                ctypes.windll.kernel32.SetFileAttributesW(str(thumbs_dir), 0x02)
            except Exception:
                pass

        thumb_path = thumbs_dir / f"{file_id}.jpg"
        try:
            if thumb_path.is_file() and thumb_path.stat().st_mtime >= target.stat().st_mtime:
                return thumb_path
        except OSError:
            pass

        try:
            with Image.open(target) as img:
                img = ImageOps.exif_transpose(img)
                if img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")
                img.thumbnail((280, 280), Image.Resampling.LANCZOS)
                img.save(thumb_path, "JPEG", quality=78, optimize=True)
            return thumb_path
        except Exception:
            return None
