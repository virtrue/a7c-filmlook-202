# -*- coding: utf-8 -*-
"""Host-side mirror of v3_loader.c validate() + a kernel-packet round-trip check."""
import io
import struct
import sys
import zlib
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


def validate(buf):
    """Exact mirror of v3_loader validate(); returns (code, count, fcrc, fp)."""
    HDR, REC, MAXS = 20, 2156, 18
    size = len(buf)
    if size < HDR + REC + 4:
        return (1, 0, 0, 0)
    if buf[:8] != b"ZVLOOK01":
        return (2, 0, 0, 0)
    version, count, stride = struct.unpack_from("<III", buf, 8)
    if version != 1:
        return (3, 0, 0, 0)
    if count < 1 or count > MAXS:
        return (4, 0, 0, 0)
    if stride != REC:
        return (5, 0, 0, 0)
    if size != HDR + count * stride + 4:
        return (6, 0, 0, 0)
    stored = struct.unpack_from("<I", buf, size - 4)[0]
    calc = zlib.crc32(buf[:size - 4]) & 0xFFFFFFFF
    if stored != calc:
        return (7, 0, 0, 0)
    for i in range(count):
        rec = buf[HDR + i * stride: HDR + (i + 1) * stride]
        rec_stored = struct.unpack_from("<I", rec, REC - 4)[0]
        if (zlib.crc32(rec[:REC - 4]) & 0xFFFFFFFF) != rec_stored:
            return (8, 0, 0, 0)
        flags = struct.unpack_from("<I", rec, 100)[0]
        if flags > 3 or rec[130] or rec[131]:
            return (9, 0, 0, 0)
        if not rec[0]:
            return (10, 0, 0, 0)
        for j in range(9):
            m = struct.unpack_from("<h", rec, 112 + 2 * j)[0]
            if m < -4096 or m > 4096:
                return (11, 0, 0, 0)
        for j in range(8):
            c = struct.unpack_from("<h", rec, 132 + 2 * j)[0]
            lo = -256 if j < 4 else 0
            if c < lo or c > 255:
                return (12, 0, 0, 0)
        prev = 0
        for j in range(96):
            g = struct.unpack_from("<I", rec, 148 + 4 * j)[0]
            if g > 1023 or (j and g < prev):
                return (13, 0, 0, 0)
            prev = g
        for j in range(405):
            if struct.unpack_from("<I", rec, 532 + 4 * j)[0] & ~0x007F7F7F:
                return (14, 0, 0, 0)
    fp_raw = 0xFFFFFFFF
    # fingerprint: crc32 chain over header + rec payloads
    fp = zlib.crc32(buf[:HDR])
    for i in range(count):
        fp = zlib.crc32(buf[HDR + i * stride: HDR + i * stride + REC - 4], fp)
    return (0, count, calc, fp & 0xFFFFFFFF)


def roundtrip(path, packets_path):
    """Rebuild kernel packets from the v1 pack and compare with the original extraction."""
    buf = open(path, "rb").read()
    orig = open(packets_path, "rb").read()
    HDR, REC = 20, 2156
    mism = 0
    for i in range(18):
        rec = buf[HDR + i * REC: HDR + (i + 1) * REC]
        pkt = bytearray(2048)
        struct.pack_into("<I", pkt, 0, i)
        pkt[4] = rec[100] & 1
        pkt[8:26] = rec[112:130]
        pkt[26:42] = rec[132:148]
        pkt[44:428] = rec[148:532]
        pkt[428:2048] = rec[532:2152]
        op = orig[i * 2048:(i + 1) * 2048]
        diffs = sum(1 for a, b in zip(pkt, op) if a != b)
        if diffs:
            # locate first diff for diagnosis
            for k, (a, b) in enumerate(zip(pkt, op)):
                if a != b:
                    print("  slot%d first diff at packet byte %d (built=%02x orig=%02x)" % (i, k, a, b))
                    break
            mism += 1
    return mism


ROOT = Path(__file__).resolve().parents[1]
target = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "data" / "options" / "upstream-original-18.bin")
buf = open(target, "rb").read()
code, count, fcrc, fp = validate(buf)
print("validate(%s): code=%d count=%d fcrc=%08x fingerprint=%08x" % (target, code, count, fcrc, fp))
if code:
    raise SystemExit(code)
