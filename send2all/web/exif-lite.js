/**
 * Send2All EXIF-Lite v2.0.0
 * Ultra-fast, zero-dependency capture-date reader for JPEG / HEIC / filename / lastModified.
 * Reads only the first 128 KB slice so hundreds of photos on iPhone Safari use near-zero RAM.
 */
(function (global) {
  "use strict";

  const EXIF_DATE_RE = /^(\d{4})[:\-](\d{2})[:\-](\d{2})[ T](\d{2}):(\d{2}):(\d{2})/;
  const FNAME_RE_1 = /(?:^|[^\d])(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])[_\-]?([01]\d|2[0-3])?([0-5]\d)?([0-5]\d)?/;
  const FNAME_RE_2 = /(?:^|[^\d])(20\d{2})[\-_](0[1-9]|1[0-2])[\-_](0[1-9]|[12]\d|3[01])(?:[^\d]|$)/;

  function parseExifString(str) {
    if (!str) return null;
    const m = EXIF_DATE_RE.exec(str.trim());
    if (!m) return null;
    const y = +m[1], mo = +m[2], d = +m[3], hh = +m[4], mm = +m[5], ss = +m[6];
    if (y < 1990 || y > 2100) return null;
    const dt = new Date(y, mo - 1, d, hh, mm, ss);
    return Number.isNaN(dt.getTime()) ? null : dt;
  }

  function parseFilenameDate(name) {
    if (!name) return null;
    let m = FNAME_RE_1.exec(name);
    if (m) {
      const dt = new Date(+m[1], +m[2] - 1, +m[3], m[4] ? +m[4] : 12, m[5] ? +m[5] : 0, m[6] ? +m[6] : 0);
      if (!Number.isNaN(dt.getTime())) return dt;
    }
    m = FNAME_RE_2.exec(name);
    if (m) {
      const dt = new Date(+m[1], +m[2] - 1, +m[3], 12, 0, 0);
      if (!Number.isNaN(dt.getTime())) return dt;
    }
    return null;
  }

  function readAscii(view, start, len) {
    let out = "";
    const end = Math.min(view.byteLength, start + len);
    for (let i = start; i < end; i++) {
      const c = view.getUint8(i);
      if (c === 0) break;
      out += String.fromCharCode(c);
    }
    return out;
  }

  function parseTiffBlock(view, tiffStart) {
    if (tiffStart + 8 > view.byteLength) return null;
    const b0 = view.getUint8(tiffStart);
    const b1 = view.getUint8(tiffStart + 1);
    let little;
    if (b0 === 0x49 && b1 === 0x49) little = true;       // "II"
    else if (b0 === 0x4d && b1 === 0x4d) little = false; // "MM"
    else return null;

    const ifd0Offset = view.getUint32(tiffStart + 4, little);

    function scanIfd(relOffset) {
      const pos0 = tiffStart + relOffset;
      if (pos0 + 2 > view.byteLength) return { dt: null, subOff: null };
      const count = Math.min(view.getUint16(pos0, little), 128);
      let pos = pos0 + 2;
      let found = null;
      let subOff = null;

      for (let i = 0; i < count; i++) {
        if (pos + 12 > view.byteLength) break;
        const tag = view.getUint16(pos, little);
        const type = view.getUint16(pos + 2, little);
        const num = view.getUint32(pos + 4, little);
        const valOff = view.getUint32(pos + 8, little);

        if (tag === 0x8769) {
          subOff = valOff;
        } else if ((tag === 0x9003 || tag === 0x9004 || tag === 0x0132) && type === 2 && num >= 19 && num <= 64) {
          const dt = parseExifString(readAscii(view, tiffStart + valOff, num));
          if (dt) {
            if (tag === 0x9003) return { dt, subOff }; // DateTimeOriginal wins immediately
            if (!found) found = dt;
          }
        }
        pos += 12;
      }
      return { dt: found, subOff };
    }

    const r0 = scanIfd(ifd0Offset);
    if (r0.subOff !== null) {
      const rSub = scanIfd(r0.subOff);
      if (rSub.dt) return rSub.dt;
    }
    return r0.dt;
  }

  function findExifInBuffer(buffer) {
    const view = new DataView(buffer);
    const len = view.byteLength;
    // Search for ASCII "Exif\0\0" (works for both JPEG APP1 and HEIC/HEIF Exif boxes)
    for (let i = 0; i < len - 14; i++) {
      if (
        view.getUint8(i) === 0x45 &&     // E
        view.getUint8(i + 1) === 0x78 && // x
        view.getUint8(i + 2) === 0x69 && // i
        view.getUint8(i + 3) === 0x66 && // f
        view.getUint8(i + 4) === 0x00 &&
        view.getUint8(i + 5) === 0x00
      ) {
        const dt = parseTiffBlock(view, i + 6);
        if (dt) return dt;
      }
    }
    return null;
  }

  async function extractCaptureDate(file) {
    const name = file.name || "";
    const lower = name.toLowerCase();
    const isImage =
      (file.type && file.type.startsWith("image/")) ||
      /\.(jpe?g|heic|heif|tiff?|webp)$/i.test(lower);

    if (isImage) {
      try {
        const slice = file.slice(0, 131072); // 128 KB max
        const buf = await slice.arrayBuffer();
        const exifDt = findExifInBuffer(buf);
        if (exifDt) return { date: exifDt, source: "exif" };
      } catch (_) {}
    }

    const fnDt = parseFilenameDate(name);
    if (fnDt) return { date: fnDt, source: "filename" };

    if (file.lastModified && file.lastModified > 631152000000) {
      return { date: new Date(file.lastModified), source: "mtime" };
    }
    return { date: new Date(), source: "now" };
  }

  function formatYearMonth(dt) {
    const y = dt.getFullYear();
    const m = String(dt.getMonth() + 1).padStart(2, "0");
    return `${y}-${m}`;
  }

  function formatMonthLabel(ym) {
    const [y, m] = ym.split("-");
    const now = new Date();
    const curYm = formatYearMonth(now);
    if (ym === curYm) return `Tháng này (${m}/${y})`;
    return `Tháng ${m} / ${y}`;
  }

  function formatShortMonth(ym) {
    const [y, m] = ym.split("-");
    return `${m}/${y}`;
  }

  global.Send2AllExif = {
    extractCaptureDate,
    formatYearMonth,
    formatMonthLabel,
    formatShortMonth
  };
})(window);
