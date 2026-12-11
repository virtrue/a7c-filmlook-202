#!/usr/bin/env python3
"""Scan a firmware binary for hook signatures and report file offsets/VAs."""
import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("binary")
    ap.add_argument("signatures", help="JSON file with base_va and signatures map")
    args = ap.parse_args()

    spec = json.loads(Path(args.signatures).read_text(encoding="utf-8"))
    base = int(str(spec["base_va"]), 0)
    data = Path(args.binary).read_bytes()

    for name, hex_sig in spec["signatures"].items():
        sig = bytes.fromhex(hex_sig)
        positions = []
        start = 0
        while True:
            pos = data.find(sig, start)
            if pos < 0:
                break
            positions.append(pos)
            start = pos + 1
        if not positions:
            print("%-28s NOT FOUND" % name)
            continue
        for pos in positions:
            print("%-28s file=0x%x va=0x%x" % (name, pos, base + pos))


if __name__ == "__main__":
    main()
