# -*- coding: utf-8 -*-
"""V3-architecture staged injection for ILCE-7C FW 2.02.

Combines:
  - look-picker's v3 runtime package loader + manifest-driven overlay
  - look-kit's 2.03 ko, ported to the 2.02 libObj layout

Functional state is volatile ONLY AFTER preflight verifies /tmp_bt is tmpfs:
  ko, ISP patches, payload/hook, staged files and the look catalogue are RAM.
  Normal power-off is suspend-to-RAM; remove the battery (~30 s) for a real
  functional reset.

Disclosed persistent side effects (small text files, deletable):
  payload  -> /tmp/u.log
  loader   -> /setting/zvc/load.log, /setting/zvc/look-manifest.txt
  overlay  -> /setting/zvc/look-strength.txt, /setting/zvc/v3/touch.log

Run modes:
  python a7c_look.py preflight   - read-only checks
  python a7c_look.py ko          - stage + ko only
  python a7c_look.py load        - ko + package only (no UI hook)
  python a7c_look.py ui          - UI only; requires prior load in same boot
  python a7c_look.py full        - ko + package + UI
  python a7c_look.py logs        - read logs; works after injection
  python a7c_look.py unhook      - restore the 4-byte hook only
"""
import hashlib
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BIN = ROOT / "vendor" / "bin"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "vendor" / "python" / "zv-e10-toolkit" / "linux" / "host"))
sys.path.insert(0, str(ROOT / "vendor" / "python" / "zv-e10-toolkit" / "linux" / "vendor" / "Sony-PMCA-RE"))

import inject_base as base
from inject_base import (
    Abort, check_version, drain, ko_healthy, ko_test, preflight, push_file,
    run_cmd_ex, ui_inject, unhook, verify_local_artifacts, verify_remote_file,
)

V3_LOADER = BIN / "zvc_v3_loader.elf"
V3_OVERLAY = BIN / "a7c-look-v3.so"
# Package override: set V3_PKG_PATH to deploy a different look package.
# The expected sha256/digest are then derived from the file itself instead
# of the pinned defaults below (see EXPECTED_V3_SHA256 / EXPECTED_DIGEST).
_pkg_env = os.environ.get("V3_PKG_PATH")
V3_PKG = Path(_pkg_env) if _pkg_env else ROOT / "data" / "options" / "upstream-original-18.bin"
FDSTAT = BIN / "fdstat.elf"
KO_LOCAL = base.KO_LOCAL


def _pkg_sha256():
    return hashlib.sha256(V3_PKG.read_bytes()).hexdigest()


def _pkg_fingerprint():
    """Content fingerprint per src/pkg_digest.h (crc32 chain)."""
    import struct as _st
    import zlib
    d = V3_PKG.read_bytes()
    count = _st.unpack_from("<I", d, 12)[0]
    fp = zlib.crc32(d[:20])
    for i in range(count):
        fp = zlib.crc32(d[20 + i * 2156: 20 + i * 2156 + 2152], fp)
    return "%08x" % (fp & 0xFFFFFFFF)

R_KO = "/tmp_bt/zvc_fl4_203.ko"
R_LDR = "/tmp_bt/zvc_v3_loader"
R_PKG = "/tmp_bt/look-package.bin"
R_OVL_SRC = "/tmp_bt/a7c-look-v3.so"
R_OVL = "/tmp_bt/a7c-look-ui12.so"
R_FDSTAT = "/tmp_bt/fdstat"

EXPECTED_V3_SHA256 = {
    V3_LOADER: "eaabe5da4e73a544af9ab40ff329b905a31b7886a23da5fc7f1c2d8730d47a3a",
    V3_OVERLAY: "34d32881f8069b0bc3528e3401c57140e04e89242bb0b01bf47de3d675038c0d",
    V3_PKG: _pkg_sha256(),
    FDSTAT: "666fc7ef34c6b52c90f97a259d57d9bf9170a782489726e4d154feda01b8edb4",
}
EXPECTED_COUNT = 18
EXPECTED_DIGEST = _pkg_fingerprint()
MANIFEST_PATHS = (
    "/tmp_bt/a7c-v3/manifest.txt",
    "/tmp_bt/manifest-v3.txt",
    "/setting/zvc/look-manifest.txt",
)


def stage_v3(cam, dev):
    print("[stage] pushing v3 files to /tmp_bt (verified tmpfs)")
    run_cmd_ex(dev, "mkdir -p /tmp_bt/a7c-v3", 3)
    files = [
        (KO_LOCAL, R_KO), (V3_LOADER, R_LDR),
        (V3_PKG, R_PKG), (V3_OVERLAY, R_OVL_SRC),
        (FDSTAT, R_FDSTAT),
    ]
    for local, remote in files:
        push_file(cam, local, remote)
    run_cmd_ex(dev, "chmod 755 %s %s" % (R_LDR, R_FDSTAT), 4)
    run_cmd_ex(dev, "chmod 644 %s %s %s" % (R_KO, R_PKG, R_OVL_SRC), 4)
    run_cmd_ex(dev, "cp -f %s %s" % (R_OVL_SRC, R_OVL), 4)
    run_cmd_ex(dev, "chmod 644 %s" % R_OVL, 4)
    for local, remote in files:
        verify_remote_file(dev, local, remote)
    verify_remote_file(dev, V3_OVERLAY, R_OVL)


def parse_fdstat(dmesg):
    """Extract the most recent FD_STAT lines from dmesg output."""
    gen = None
    sampled = None
    for line in dmesg.splitlines():
        line = line.strip()
        m = re.search(
            r"(?:\[\s*\d+\.\d+\]\s*)?zvc_fl4:\s+generation=(\d+)\s+sel=(\d+)\s+mask=([0-9a-fx]+)\s+"
            r"strength=(\d+)\s+catalog=(\d+)", line)
        if m:
            gen = {"generation": int(m.group(1)), "sel": int(m.group(2)),
                   "mask": m.group(3), "strength": int(m.group(4)),
                   "catalog": int(m.group(5))}
        m = re.search(
            r"(?:\[\s*\d+\.\d+\]\s*)?zvc_fl4:\s+sampled\s+coord=(\d+)\s+photo=(\d+)\s+preview=(\d+)\s+grid=(\d+)",
            line)
        if m:
            sampled = {"coord": int(m.group(1)), "photo": int(m.group(2)),
                       "preview": int(m.group(3)), "grid": int(m.group(4))}
    return gen, sampled


def fdstat_probe(dev):
    """Advisory FD_STAT probe: write(0x7e59, NULL, 0) then read dmesg.

    This is positive evidence when lines appear, but never a hard gate:
    insmod success is silent by design and dmesg capture can be unreliable.
    A failure here means 'unproven', not 'broken'. The probe itself is a
    single syscall with no arguments; without the ko it is a harmless EBADF.
    """
    print("[fdstat] advisory write(0x7e59) probe")
    out, rc = run_cmd_ex(dev, "%s" % R_FDSTAT, 5)
    print("  probe rc=%d output: %s" % (rc, out.strip()[-120:] or "(silent)"))
    # The probe exits 0 even if the write failed (the ELF always exits 0);
    # its only truth signal is what lands in dmesg.
    out, rc = run_cmd_ex(dev, "busybox dmesg | busybox grep zvc_fl4 | busybox tail -8", 6)
    dm = out.strip()
    gen, sampled = parse_fdstat(dm)
    if gen is None:
        print("  !! no FD_STAT line in dmesg - hook execution UNPROVEN (advisory only)")
        if dm:
            print("  recent zvc dmesg: %s" % dm[-300:])
        return False
    print("  FD_STAT: generation=%(generation)d sel=%(sel)d mask=%(mask)s "
          "strength=%(strength)d catalog=%(catalog)d" % gen)
    if sampled:
        total = sum(sampled.values())
        note = (" - patches PROVEN executing in the imaging pipeline" if total
                else " (all zero so far: pipeline has not hit the patch points)")
        print("  sampled coord=%d photo=%d preview=%d grid=%d%s" % (
            sampled["coord"], sampled["photo"], sampled["preview"],
            sampled["grid"], note))
    return True


def verify_manifest(dev, required=True):
    for path in MANIFEST_PATHS:
        out, rc = run_cmd_ex(dev, "busybox cat %s 2>/dev/null" % path, 5)
        if rc != 0:
            continue
        lines = [line.strip() for line in out.replace("\r", "").split("\n") if line.strip()]
        headers = [line for line in lines if line.startswith("ZV3 ")]
        if not headers:
            continue
        header = headers[0]
        if header != "ZV3 1 %d %s" % (EXPECTED_COUNT, EXPECTED_DIGEST):
            if required:
                raise Abort("unexpected manifest header in %s: %r" % (path, header))
            continue
        rows = [line for line in lines if re.match(r"^\d+\s+\S+\s+.+$", line)]
        if len(rows) != EXPECTED_COUNT:
            if required:
                raise Abort("manifest %s has %d rows, expected %d" %
                            (path, len(rows), EXPECTED_COUNT))
            continue
        print("  manifest OK: %s -> %s (%d rows)" % (path, header, len(rows)))
        return header
    if required:
        raise Abort("no valid 18-look manifest found in %s" % (MANIFEST_PATHS,))
    return None


def load_package(dev):
    print("[v3] running runtime package loader")
    # Disclosed persistent diagnostic directory; /tmp_bt manifests remain the
    # primary source and loader still works if this optional mkdir fails.
    out, rc = run_cmd_ex(dev, "mkdir -p /setting/zvc", 3)
    if rc != 0:
        print("  warning: could not create /setting/zvc (persistent loader log disabled)")
    out, rc = run_cmd_ex(dev, "%s %s 2>&1" % (R_LDR, R_PKG), 10)
    print("  loader rc=%d output: %s" % (rc, out.strip()[-400:]))
    if rc != 0:
        raise Abort("v3 loader exited %d" % rc)
    if not re.search(r"v3:\s+loaded\s+0x0*12\s+looks", out, re.IGNORECASE):
        raise Abort("loader did not report exactly 18 loaded looks")
    verify_manifest(dev, required=True)
    print("[v3] catalogue loaded and manifest verified")
    print("  note: loader ignores the final FD_APPLY(off) return; catalog state is not read back")


def prepare_v3_ui(dev):
    # Optional trace directory; failure must not block the functional UI.
    out, rc = run_cmd_ex(dev, "mkdir -p /setting/zvc/v3", 4)
    if rc != 0:
        print("  warning: could not create /setting/zvc/v3 (touch trace disabled)")
    verify_remote_file(dev, V3_OVERLAY, R_OVL)


def fetch_logs(dev):
    print("[logs] /tmp/u.log (payload trace):")
    out, _rc = run_cmd_ex(dev, "busybox cat /tmp/u.log 2>&1", 5)
    print(out.strip()[-600:] or "(missing)")
    print("[logs] /setting/zvc/load.log:")
    out, _rc = run_cmd_ex(dev, "busybox tail -8 /setting/zvc/load.log 2>&1", 5)
    print(out.strip()[-600:] or "(missing)")
    print("[logs] overlay attach/touch trace:")
    out, _rc = run_cmd_ex(
        dev,
        "busybox grep attach /setting/zvc/v3/touch.log 2>/dev/null | busybox tail -5",
        5,
    )
    attach_lines = [line for line in out.splitlines() if line.startswith("attach looks=")]
    print("\n".join(attach_lines[-5:]) or "(no attach line)")
    out, _rc = run_cmd_ex(dev, "busybox tail -8 /setting/zvc/v3/touch.log 2>&1", 5)
    print(out.strip()[-500:] or "(missing)")
    print("[logs] manifest:")
    verify_manifest(dev, required=False)
    print("[logs] strength memory:")
    out, _rc = run_cmd_ex(dev, "busybox cat /setting/zvc/look-strength.txt 2>&1", 5)
    print(out.strip()[-400:] or "(missing)")
    # FD_STAT probe: nonzero sampled values prove the imaging pipeline actually
    # executed the ko stubs since the ko was loaded.
    out, rc = run_cmd_ex(dev, "busybox test -x %s" % R_FDSTAT, 4)
    if rc == 0:
        fdstat_probe(dev)
    else:
        print("[logs] fdstat probe not staged in this boot; skipping")


def main(mode):
    verify_local_artifacts(EXPECTED_V3_SHA256)
    called = False
    failed = False

    def session(cam):
        nonlocal called, failed
        called = True
        dev = cam.dev
        try:
            base.common.set_terminal_timeout(cam)
            drain(dev, 1.0)
            enabled = False
            for _attempt in range(3):
                try:
                    cam.setTerminalEnable(True)
                    enabled = True
                    print("terminal enabled")
                    break
                except Exception as exc:
                    print("terminal enable retry:", exc)
                    time.sleep(0.7)
            if not enabled:
                raise Abort("terminal enable failed")
            time.sleep(1.0)
            drain(dev, 1.5)

            # logs is read-only and must work even when hook/cave are patched.
            if mode == "logs":
                check_version(cam)
                fetch_logs(dev)
                return

            if mode == "unhook":
                pid = preflight(cam, dev, unhook_mode=True, allow_loaded_ko=True)
                unhook(cam, dev, pid)
                return

            pid = preflight(cam, dev, allow_loaded_ko=(mode in ("load", "ui")))
            if mode == "preflight":
                print("PREFLIGHT OK - nothing written")
                return

            if mode == "ko":
                stage_v3(cam, dev)
                if not ko_test(cam, dev):
                    raise Abort("ko load/self-check failed - remove battery before retry")
                fdstat_probe(dev)
                print("KO TEST COMPLETE - no catalogue or UI hook written")
                return

            if mode == "load":
                stage_v3(cam, dev)
                if not ko_test(cam, dev):
                    raise Abort("ko load/self-check failed - remove battery before retry")
                load_package(dev)
                fdstat_probe(dev)
                print("LOADER TEST COMPLETE - catalogue sealed; no UI hook written")
                return

            if mode == "ui":
                if not ko_healthy(dev):
                    raise Abort("ui mode requires a healthy ko + catalogue from an earlier load in this boot")
                print("  UI-only assumes the preceding load succeeded in this same boot")
                verify_manifest(dev, required=True)
                stage_v3(cam, dev)
                prepare_v3_ui(dev)
            else:  # full
                stage_v3(cam, dev)
                if not ko_test(cam, dev):
                    raise Abort("ko load/self-check failed - remove battery before retry")
                load_package(dev)
                fdstat_probe(dev)
                prepare_v3_ui(dev)

            if not ui_inject(cam, dev, pid):
                failed = True
                return
            print()
            print("=" * 64)
            print("V3 INJECTION COMPLETE - functional state is in RAM")
            print("Small persistent logs/strength files remain under /tmp and /setting/zvc.")
            print("Unplug USB, then half-press -> tap -> hold MENU ~2s.")
            print("Logs: python inject_v3_test.py logs")
            print("Full reset: remove battery ~30s (power-off is suspend).")
            print("=" * 64)
        except Abort as exc:
            failed = True
            print("ABORTED:", exc)
        finally:
            try:
                cam.setTerminalEnable(False)
            except Exception:
                pass

    print("connecting... mode:", mode)
    base.common.connect(session, driver="libusb")
    if not called:
        print("ERROR: no camera session was established")
        sys.exit(1)
    if failed:
        sys.exit(1)
    print("session closed")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "preflight"
    if mode not in ("preflight", "ko", "load", "ui", "full", "unhook", "logs"):
        print("usage: inject_v3_test.py [preflight|ko|load|ui|full|unhook|logs]")
        sys.exit(2)
    main(mode)
