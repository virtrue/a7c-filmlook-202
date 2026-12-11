#!/usr/bin/env python3
"""Compare two binary files and print hashes, sizes and differing ranges."""
import argparse
import hashlib
from pathlib import Path


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--max-ranges", type=int, default=20)
    args = ap.parse_args()

    a = Path(args.a).read_bytes()
    b = Path(args.b).read_bytes()
    print("A:", args.a, len(a), sha256(args.a))
    print("B:", args.b, len(b), sha256(args.b))
    if a == b:
        print("IDENTICAL")
        return

    n = min(len(a), len(b))
    diffs = [i for i in range(n) if a[i] != b[i]]
    print("different bytes in overlap:", len(diffs), "/", n)
    if len(a) != len(b):
        print("size difference:", len(a) - len(b))

    ranges = []
    for i in diffs:
        if ranges and i == ranges[-1][1] + 1:
            ranges[-1][1] = i
        else:
            ranges.append([i, i])
    print("diff ranges:", len(ranges))
    for s, e in ranges[:args.max_ranges]:
        print("  0x%x..0x%x (%d bytes)" % (s, e, e - s + 1))


if __name__ == "__main__":
    main()
