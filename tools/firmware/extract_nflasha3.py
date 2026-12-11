#!/usr/bin/env python3
"""Extract a file from a Sony nflasha3 FAT boot partition image.

The camera's FAT uses 512-byte sectors and a standard root directory, but the
audited images expose files as contiguous clusters. This tool follows that
layout and verifies the extracted size.
"""
import argparse
import hashlib
import struct
from pathlib import Path


def normalize_83(raw):
    base = raw[:8].decode("ascii", "replace").rstrip()
    ext = raw[8:11].decode("ascii", "replace").rstrip()
    return base + (("." + ext) if ext else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("name", help="8.3 filename, e.g. AV-CAM.BIN")
    ap.add_argument("--output")
    args = ap.parse_args()

    data = Path(args.image).read_bytes()
    if len(data) < 512:
        raise SystemExit("image too small")
    bps = struct.unpack_from("<H", data, 11)[0]
    spc = data[13]
    reserved = struct.unpack_from("<H", data, 14)[0]
    nfat = data[16]
    root_entries = struct.unpack_from("<H", data, 17)[0]
    fat_sectors = struct.unpack_from("<H", data, 22)[0]
    if not bps or not spc or not root_entries:
        raise SystemExit("not a supported FAT boot sector")

    root_off = (reserved + nfat * fat_sectors) * bps
    data_off = root_off + root_entries * 32
    cluster_size = bps * spc

    wanted = args.name.upper()
    found = None
    for i in range(root_entries):
        e = data[root_off + i * 32: root_off + i * 32 + 32]
        if e[0] == 0:
            break
        if e[0] == 0xE5 or e[11] == 0x0F:
            continue
        name = normalize_83(e[:11]).upper()
        if name == wanted:
            cluster = struct.unpack_from("<H", e, 26)[0]
            size = struct.unpack_from("<I", e, 28)[0]
            found = (cluster, size)
            break
    if not found:
        raise SystemExit("file not found: " + wanted)

    cluster, size = found
    off = data_off + (cluster - 2) * cluster_size
    out = data[off:off + size]
    if len(out) != size:
        raise SystemExit("truncated extraction: wanted %d, got %d" % (size, len(out)))

    target = Path(args.output) if args.output else Path(wanted)
    target.write_bytes(out)
    print("extracted:", target)
    print("size:", size)
    print("sha256:", hashlib.sha256(out).hexdigest())


if __name__ == "__main__":
    main()
