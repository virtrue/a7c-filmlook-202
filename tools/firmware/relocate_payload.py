#!/usr/bin/env python3
"""Relocate a Thumb payload and optionally rebuild its Thumb BL hook.

This tool intentionally handles only the pattern proven for the A7C FW2.02
port: absolute addresses embedded as movw/movt pairs, plus a 4-byte Thumb BL
hook. It is not a general-purpose ELF relocator.
"""
import argparse
import struct
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB


def encode_thumb_bl(from_va, target_va):
    pc = (from_va + 4) & ~3
    imm25 = target_va - pc
    if imm25 & 1:
        raise ValueError("odd displacement")
    if not (-(1 << 24) <= imm25 < (1 << 24)):
        raise ValueError("displacement out of range")
    v = imm25 & 0x1FFFFFF
    s = (v >> 24) & 1
    i1 = (v >> 23) & 1
    i2 = (v >> 22) & 1
    imm10 = (v >> 12) & 0x3FF
    imm11 = (v >> 1) & 0x7FF
    j1 = (~(i1 ^ s)) & 1
    j2 = (~(i2 ^ s)) & 1
    return struct.pack("<HH", 0xF000 | (s << 10) | imm10,
                       0xD000 | (j1 << 13) | (j2 << 11) | imm11)


def find_movwt(code, base_va):
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    insns = list(md.disasm(code, base_va))
    out = []
    for i, insn in enumerate(insns):
        if insn.mnemonic != "movt":
            continue
        parts = [p.strip() for p in insn.op_str.split(",")]
        try:
            reg = parts[0]
            hi = int(parts[1].lstrip("#"), 0)
        except Exception:
            continue
        for j in range(i - 1, max(0, i - 8), -1):
            prev = insns[j]
            if prev.mnemonic == "movw" and prev.op_str.split(",")[0].strip() == reg:
                lo = int(prev.op_str.split(",")[1].strip().lstrip("#"), 0)
                out.append((prev.address, insn.address, reg, (hi << 16) | lo))
                break
    return out


def patch_imm(buf, insn_addr, base_va, imm16):
    off = insn_addr - base_va
    hw1, hw2 = struct.unpack_from("<HH", buf, off)
    hw1 &= ~(0xF << 0) & ~(1 << 10)
    hw2 &= ~(0x7 << 12) & ~(0xFF << 0)
    hw1 |= ((imm16 >> 12) & 0xF) | (((imm16 >> 11) & 1) << 10)
    hw2 |= (((imm16 >> 8) & 7) << 12) | (imm16 & 0xFF)
    struct.pack_into("<HH", buf, off, hw1, hw2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--source-base", type=lambda x: int(x, 0), required=True)
    ap.add_argument("--target-base", type=lambda x: int(x, 0), required=True)
    ap.add_argument("--scan-bytes", type=lambda x: int(x, 0), default=0x200)
    ap.add_argument("--output", required=True)
    ap.add_argument("--hook-source")
    ap.add_argument("--hook-from", type=lambda x: int(x, 0))
    ap.add_argument("--hook-to", type=lambda x: int(x, 0))
    ap.add_argument("--hook-output")
    args = ap.parse_args()

    shift = args.target_base - args.source_base
    payload = bytearray(Path(args.source).read_bytes())
    pairs = find_movwt(bytes(payload[:args.scan_bytes]), args.source_base)
    changed = 0
    for lo_addr, hi_addr, reg, value in pairs:
        if not (0x06000000 <= value <= 0x08000000):
            continue
        new_value = value + shift
        patch_imm(payload, lo_addr, args.source_base, new_value & 0xFFFF)
        patch_imm(payload, hi_addr, args.source_base, (new_value >> 16) & 0xFFFF)
        print("%s 0x%08x -> 0x%08x" % (reg, value, new_value))
        changed += 1
    if not changed:
        raise SystemExit("no relocatable movw/movt constants found")
    Path(args.output).write_bytes(payload)
    print("wrote payload:", args.output, "changed constants:", changed)

    if args.hook_source:
        if args.hook_from is None or args.hook_to is None or not args.hook_output:
            raise SystemExit("hook mode requires --hook-from, --hook-to and --hook-output")
        original = Path(args.hook_source).read_bytes()
        if len(original) != 4:
            raise SystemExit("hook must be 4 bytes")
        rebuilt_source = encode_thumb_bl(args.hook_from, args.source_base)
        if rebuilt_source != original:
            raise SystemExit("source hook round-trip mismatch: %s != %s" %
                             (rebuilt_source.hex(), original.hex()))
        hook = encode_thumb_bl(args.hook_to, args.target_base)
        Path(args.hook_output).write_bytes(hook)
        print("wrote hook:", args.hook_output, hook.hex())


if __name__ == "__main__":
    main()
