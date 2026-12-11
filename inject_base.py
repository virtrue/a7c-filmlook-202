# -*- coding: utf-8 -*-
"""Manual, reversible injection tools for ILCE-7C FW 2.02.

Functional state is volatile:
  - ko / ISP patches live in RAM
  - payload + hook live in im.elf RAM
  - /tmp_bt files are RAM only AFTER preflight verifies that mount

Persistent side effects are limited to small diagnostic/config files:
  - payload: /tmp/u.log
  - v2 lookctl: /tmp/a7c-lookctl.log and /setting/zvc/look.conf
  - v2 overlay: /setting/zvc/att.log and /setting/zvc/look-touch.log

IMPORTANT: the camera's normal power-off is suspend-to-RAM, not a reset.
Only removing the battery (10 s minimum; ~30 s preferred) reliably clears
functional state. unhook restores only the 4-byte UI hook, not the ko.

Run modes:
  python inject_test.py preflight   - read-only checks only
  python inject_test.py ko          - preflight + stage + insmod ko test
  python inject_test.py ui          - requires ko already loaded; stage + UI
  python inject_test.py full        - preflight + ko + catalogue + UI
  python inject_test.py unhook      - restore original hook bytes only
"""
import hashlib
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BIN = ROOT / "vendor" / "bin"
DEPS = ROOT / "vendor" / "python"
sys.path.insert(0, str(DEPS / "zv-e10-toolkit" / "linux" / "host"))
sys.path.insert(0, str(DEPS / "zv-e10-toolkit" / "linux" / "vendor" / "Sony-PMCA-RE"))

import zve10_common as common  # noqa: E402

# ---------------- 2.02 layout constants ----------------
LIBOBJ_BASE_202 = "063da000"
HOOK_VA = 0x69F251C
HOOK_ORIG = "fff742ff"
HOOK4 = (BIN / "hook4_202.bin").read_bytes()
PAYLOAD = (BIN / "payload_ui14_202.bin").read_bytes()
CAVE_VA = 0x756B9D4
CAVE_SIZE = len(PAYLOAD)

KO_LOCAL = BIN / "zvc_fl4_203.ko"
UI_LOCAL = BIN / "ui_self24.so"
SEL_LOCAL = BIN / "zvc_all_sel1.elf"
LOOKCTL = BIN / "lookctl"
LOOKS = ROOT / "data" / "options" / "upstream-original-18.bin"
LOOKCONF = BIN / "look.conf"

R_KO = "/tmp_bt/zvc_fl4_203.ko"
R_UI = "/tmp_bt/a7c-look-ui12.so"
R_SEL = "/tmp_bt/zvc_all_sel1.elf"
R_CTL = "/tmp_bt/lookctl"
R_LOOK = "/tmp_bt/looks-v3-cn.bin"
R_CONF = "/tmp_bt/look.conf"

EXPECTED_SHA256 = {
    KO_LOCAL: "6993f59694a125146a48e84ff9646d1507bfe98ad76e13f9f0c20e401ea57ffd",
    BIN / "payload_ui14_202.bin":
        "e0a3fc99546d4f6351c8d66dd97d5e79535a7ea45d67fbf3a0d70f90805895a6",
    BIN / "hook4_202.bin":
        "78bf9c19c25ad56aeaa5dc8bc6b2a0e26a3113c2e52e81beb675cb3822c22601",
    BIN / "orig4_202.bin":
        "5ca00bf2c111d9b7c399084b8970c5764254f62cf98fba01529cd62a7d39b1a0",
}

assert len(HOOK4) == 4 and len(PAYLOAD) == 688


class Abort(Exception):
    pass


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def verify_local_artifacts(extra=None):
    expected = dict(EXPECTED_SHA256)
    if extra:
        expected.update(extra)
    for path, want in expected.items():
        path = Path(path)
        if not path.is_file():
            raise Abort("missing local artifact: %s" % path)
        got = sha256_bytes(path.read_bytes())
        if got != want:
            raise Abort("local SHA256 mismatch for %s\n  expected %s\n  got      %s" %
                        (path, want, got))
    print("[hash] %d local artifacts verified" % len(expected))


def drain(dev, seconds=1.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            dev.readTerminal()
        except Exception:
            pass


def run_cmd_ex(dev, cmd, timeout=8):
    """Run one shell command with an explicit end marker and exit status.

    Returns (output_without_marker, exit_code). Missing marker means the
    command channel timed out or USB dropped; that is a hard abort, never an
    empty-success result.
    """
    marker = "Z%04x" % (time.monotonic_ns() & 0xFFFF)
    wrapped = "%s; printf '\\n__%s__%%d\\n' $?" % (cmd, marker)
    dev.writeTerminal((wrapped + "\n").encode("ascii"))
    end = time.monotonic() + timeout
    buf = bytearray()
    while time.monotonic() < end:
        try:
            chunk = dev.readTerminal()
        except Exception:
            chunk = b""
        if chunk:
            buf.extend(chunk)
    text = bytes(buf).decode("ascii", "replace")
    # Most terminal sessions echo the input line. Remove it when present so
    # log/status parsers never mistake the command text for command output.
    echo_at = text.find(wrapped)
    if echo_at >= 0:
        text = text[echo_at + len(wrapped):]
    matches = list(re.finditer(r"__%s__(-?\d+)" % re.escape(marker), text))
    if not matches:
        raise Abort("command channel lost / timed out: %s" % cmd[:120])
    match = matches[-1]
    return text[:match.start()].strip("\r\n"), int(match.group(1))


def run_cmd(dev, cmd, timeout=8):
    """Compatibility wrapper: return output, ignore nonzero command status."""
    return run_cmd_ex(dev, cmd, timeout)[0]


def shell_hexdump_bytes(out):
    """Extract continuous hex byte pairs from busybox xxd -p output."""
    if isinstance(out, bytes):
        text = out.decode("ascii", "replace")
    else:
        text = out
    hexlines = []
    for line in text.replace("\r", "").split("\n"):
        line = line.strip()
        if line and len(line) % 2 == 0 and all(c in "0123456789abcdef" for c in line.lower()):
            hexlines.append(line)
    return "".join(hexlines)


def extract_sha256(text):
    match = re.search(r"(?<![0-9a-fA-F])([0-9a-fA-F]{64})(?![0-9a-fA-F])", text)
    return match.group(1).lower() if match else ""


def read_mem_hex(dev, pid, va, size, timeout=10):
    out, rc = run_cmd_ex(
        dev,
        "busybox dd if=/proc/%s/mem bs=1 skip=%d count=%d 2>/dev/null | busybox xxd -p" %
        (pid, va, size),
        timeout,
    )
    if rc != 0:
        raise Abort("memory read failed at 0x%x" % va)
    hexs = shell_hexdump_bytes(out)
    if len(hexs) < size * 2:
        raise Abort("short memory read at 0x%x: %d/%d bytes" % (va, len(hexs) // 2, size))
    return hexs[:size * 2]


def module_loaded(dev):
    out, rc = run_cmd_ex(dev, "busybox cat /proc/modules", 5)
    if rc != 0:
        raise Abort("cannot read /proc/modules")
    return any(line.startswith("zvc_fl4 ") for line in out.splitlines())


def verify_remote_file(dev, local, remote):
    local = Path(local)
    out, rc = run_cmd_ex(dev, "busybox sha256sum %s" % remote, 6)
    if rc != 0:
        raise Abort("remote sha256sum failed: %s" % remote)
    got = extract_sha256(out)
    want = sha256_bytes(local.read_bytes())
    if got != want:
        raise Abort("remote SHA256 mismatch for %s\n  expected %s\n  got      %s" %
                    (remote, want, got or "(missing)"))
    print("  remote hash OK: %s" % remote)


def check_version(cam):
    resp, ver = common.read_path(cam, "/version.txt")
    print("[preflight] version:", ver)
    if resp not in (0, 1):
        raise Abort("FileControl version read failed: %r" % (resp,))
    if ver != b"39119_07.2025061901":
        raise Abort("unexpected firmware version - aborting")
    return ver


def preflight(cam, dev, unhook_mode=False, allow_loaded_ko=False):
    """Read-only verification. Returns im.elf pid or raises Abort."""
    check_version(cam)

    # This camera's busybox lacks the `id` applet entirely, so parse the
    # kernel's own status data instead of relying on any userspace tool.
    out, rc = run_cmd_ex(dev, "busybox cat /proc/self/status", 4)
    match = re.search(r"^Uid:\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)", out, re.MULTILINE)
    if rc != 0 or not match:
        raise Abort("cannot determine shell uid - aborting")
    if match.group(1) != "0":
        raise Abort("shell is not root (uid=%s) - aborting" % match.group(1))
    print("  shell uid: 0 (root)")

    out, rc = run_cmd_ex(dev, "pidof im.elf", 4)
    if rc != 0:
        raise Abort("im.elf not running - aborting")
    pids = sorted(set(re.findall(r"(?<!\d)\d+(?!\d)", out)))
    if len(pids) != 1:
        raise Abort("expected exactly one im.elf pid, got %r" % pids)
    pid = pids[0]
    print("  im.elf pid:", pid)

    out, rc = run_cmd_ex(dev, "busybox grep libObj /proc/%s/maps" % pid, 5)
    if rc != 0:
        raise Abort("cannot read im.elf maps")
    mappings = []
    for line in out.splitlines():
        match = re.match(
            r"^([0-9a-fA-F]+)-([0-9a-fA-F]+)\s+([rwxps-]{4})\s+([0-9a-fA-F]+)\s+.*\s(/[^\s]*libObj[^\s]*)$",
            line.strip(),
        )
        if match:
            mappings.append((int(match.group(1), 16), int(match.group(2), 16), match.group(3)))
    if not any(start == 0x63DA000 for start, _end, _perms in mappings):
        raise Abort("libObj base 0x063da000 not found as an exact mapping start")
    if not any(start <= HOOK_VA < end and "x" in perms for start, end, perms in mappings):
        raise Abort("hook VA is not inside an executable libObj mapping")
    if not any(start <= CAVE_VA < end and "x" in perms for start, end, perms in mappings):
        raise Abort("cave VA is not inside an executable libObj mapping")
    print("  libObj exact base + executable hook/cave mappings OK")

    out, rc = run_cmd_ex(dev, "busybox cat /proc/mounts", 5)
    if rc != 0:
        raise Abort("cannot read /proc/mounts")
    tmp_bt_fs = None
    for line in out.splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[1] == "/tmp_bt":
            tmp_bt_fs = fields[2]
    if tmp_bt_fs != "tmpfs":
        raise Abort("/tmp_bt is not tmpfs (got %r) - refusing to stage files" % tmp_bt_fs)
    print("  /tmp_bt filesystem: tmpfs")

    out, rc = run_cmd_ex(dev, "busybox test ! -e /etc/ld.so.preload", 4)
    if rc != 0:
        raise Abort("/etc/ld.so.preload exists - unknown persistent injection baseline")

    loaded = module_loaded(dev)
    if loaded and not allow_loaded_ko:
        raise Abort("zvc_fl4 is already loaded - remove battery before a fresh run")
    print("  zvc_fl4 loaded:", loaded)

    print("[preflight] hook site bytes")
    hexs = read_mem_hex(dev, pid, HOOK_VA, 4)
    print("  bytes @0x%x: %s (original %s)" % (HOOK_VA, hexs, HOOK_ORIG))

    if unhook_mode:
        if hexs == HOOK_ORIG:
            raise Abort("hook is already original - nothing to restore")
        if hexs != HOOK4.hex():
            raise Abort("hook site holds unexpected bytes %s - refusing unhook" % hexs)
        print("[preflight] ALL CHECKS PASSED (unhook mode)")
        return pid

    if hexs == HOOK4.hex():
        raise Abort("hook ALREADY INJECTED - use logs, unhook, or remove battery")
    if hexs != HOOK_ORIG:
        raise Abort("hook bytes mismatch - layout mismatch, aborting")

    print("[preflight] cave must be zeros (full %d bytes)" % CAVE_SIZE)
    hexs = read_mem_hex(dev, pid, CAVE_VA, CAVE_SIZE, 12)
    first_nz = -1
    for i in range(0, len(hexs), 2):
        if hexs[i:i + 2] != "00":
            first_nz = i // 2
            break
    print("  cave read %d/%d bytes; first non-zero offset: %s" %
          (len(hexs) // 2, CAVE_SIZE, first_nz if first_nz >= 0 else "none"))
    if first_nz >= 0:
        raise Abort("cave is not all zeros (first non-zero @+%d) - refusing to overwrite" % first_nz)
    print("[preflight] ALL CHECKS PASSED")
    return pid


def push_file(cam, local, remote):
    data = Path(local).read_bytes()
    cam.writeFile(remote, data)
    print("  pushed %s -> %s (%d bytes)" % (Path(local).name, remote, len(data)))


def stage_files(cam, dev):
    print("[stage] pushing v2 files to /tmp_bt (verified tmpfs)")
    run_cmd_ex(dev, "mkdir -p /tmp_bt", 3)
    files = [
        (KO_LOCAL, R_KO), (UI_LOCAL, R_UI), (SEL_LOCAL, R_SEL),
        (LOOKCTL, R_CTL), (LOOKS, R_LOOK), (LOOKCONF, R_CONF),
    ]
    for local, remote in files:
        push_file(cam, local, remote)
    run_cmd_ex(dev, "chmod 755 %s %s" % (R_SEL, R_CTL), 4)
    run_cmd_ex(dev, "chmod 644 %s %s %s %s" % (R_KO, R_UI, R_LOOK, R_CONF), 4)
    for local, remote in files:
        verify_remote_file(dev, local, remote)


def ko_healthy(dev):
    loaded = module_loaded(dev)
    out, _rc = run_cmd_ex(
        dev, "busybox dmesg | busybox grep zvc_fl4 | busybox tail -20", 6)
    dm = out.strip()
    print("  zvc dmesg:", dm[-500:] if dm else "(none)")
    if "patch or rollback failed" in dm:
        print("  !! ko self-verification FAILED - remove battery before any retry")
        return False
    if not loaded:
        print("  ko NOT loaded")
        return False
    # init_module has no success printk. The "generation=" line belongs to
    # FD_STAT (0x7E59), not insmod, so it must not be an insmod gate.
    print("  ko present; no patch/rollback failure observed")
    return True


def ko_test(cam, dev):
    print("[ko] insmod test")
    was_loaded = module_loaded(dev)
    out, rc = run_cmd_ex(dev, "a=ins;b=mod;$a$b %s 2>&1" % R_KO, 6)
    print("  insmod rc=%d output: %s" % (rc, out.strip()[-200:]))
    if rc != 0 and not was_loaded:
        print("  insmod failed and no pre-existing module is present")
        return False
    return ko_healthy(dev)


def ui_inject(cam, dev, pid):
    print("[ui] writing payload to cave @0x%x (%d bytes)" % (CAVE_VA, CAVE_SIZE))
    payload_local = BIN / "payload_ui14_202.bin"
    hook_local = BIN / "hook4_202.bin"
    push_file(cam, payload_local, "/tmp_bt/payload.bin")
    push_file(cam, hook_local, "/tmp_bt/hook4.bin")
    verify_remote_file(dev, payload_local, "/tmp_bt/payload.bin")
    verify_remote_file(dev, hook_local, "/tmp_bt/hook4.bin")

    # Re-check immediately before mutation to shrink the preflight/write race.
    if read_mem_hex(dev, pid, HOOK_VA, 4) != HOOK_ORIG:
        raise Abort("hook changed after preflight - refusing to write")
    cave = read_mem_hex(dev, pid, CAVE_VA, CAVE_SIZE, 12)
    if cave != "00" * CAVE_SIZE:
        raise Abort("cave changed after preflight - refusing to write")

    out, rc = run_cmd_ex(
        dev,
        "busybox dd if=/tmp_bt/payload.bin of=/proc/%s/mem bs=1 seek=%d 2>&1" %
        (pid, CAVE_VA),
        10,
    )
    print("  dd payload rc=%d: %s" % (rc, out.strip()[-120:]))
    if rc != 0:
        raise Abort("payload dd failed")

    out, rc = run_cmd_ex(
        dev,
        "busybox dd if=/proc/%s/mem bs=1 skip=%d count=%d 2>/dev/null | busybox sha256sum" %
        (pid, CAVE_VA, CAVE_SIZE),
        12,
    )
    got = extract_sha256(out)
    want = sha256_bytes(PAYLOAD)
    print("  payload full-readback SHA256 match:", got == want)
    if rc != 0 or got != want:
        raise Abort("payload full readback mismatch - hook NOT written; remove battery before retry")

    out, rc = run_cmd_ex(
        dev,
        "busybox dd if=/tmp_bt/hook4.bin of=/proc/%s/mem bs=4 seek=%d 2>&1" %
        (pid, HOOK_VA // 4),
        6,
    )
    print("  dd hook rc=%d: %s" % (rc, out.strip()[-120:]))
    if rc != 0:
        raise Abort("hook dd failed - remove battery if state is uncertain")
    got = read_mem_hex(dev, pid, HOOK_VA, 4)
    if got != HOOK4.hex():
        raise Abort("hook readback mismatch (%s) - remove battery" % got)

    print("[ui] waiting 3s, checking im.elf alive")
    time.sleep(3)
    out, rc = run_cmd_ex(dev, "pidof im.elf", 4)
    alive = rc == 0 and pid in re.findall(r"(?<!\d)\d+(?!\d)", out)
    print("  im.elf pid %s still alive: %s" % (pid, alive))
    if not alive:
        print("  im.elf restarted or crashed - remove battery; do not retry blindly")
        return False
    return True


def apply_chain(cam, dev):
    print("[chain] running zvc_all_sel1 + lookctl")
    # lookctl hardcodes /setting/zvc/look.conf; preserve any prior file first.
    run_cmd_ex(
        dev,
        "if busybox test -e /setting/zvc/look.conf; then "
        "busybox cp /setting/zvc/look.conf /tmp_bt/look.conf.before; fi",
        4,
    )
    run_cmd_ex(dev, "mkdir -p /setting/zvc", 3)
    run_cmd_ex(dev, "cp -f /tmp_bt/look.conf /setting/zvc/look.conf", 4)
    out, rc = run_cmd_ex(dev, "%s 2>&1" % R_SEL, 8)
    print("  sel1 rc=%d: %s" % (rc, out.strip()[-200:]))
    if rc != 0:
        raise Abort("zvc_all_sel1 failed")
    out, rc = run_cmd_ex(dev, "%s 2>&1" % R_CTL, 8)
    print("  lookctl rc=%d: %s" % (rc, out.strip()[-200:]))
    if rc != 0:
        raise Abort("lookctl failed")


def unhook(cam, dev, pid):
    print("[unhook] restoring original hook bytes (partial restore only)")
    # Push the original 4 bytes as a host-side file instead of relying on
    # busybox printf "\xHH" escapes, whose behaviour is shell/applet dependent.
    orig_local = BIN / "orig4_202.bin"
    if not orig_local.is_file() or orig_local.read_bytes() != bytes.fromhex(HOOK_ORIG):
        raise Abort("missing or corrupt host-side orig4_202.bin - refusing unhook")
    if read_mem_hex(dev, pid, HOOK_VA, 4) != HOOK4.hex():
        raise Abort("hook is not our injected bytes - refusing to overwrite")
    push_file(cam, orig_local, "/tmp_bt/orig4.bin")
    verify_remote_file(dev, orig_local, "/tmp_bt/orig4.bin")
    out, rc = run_cmd_ex(
        dev,
        "busybox dd if=/tmp_bt/orig4.bin of=/proc/%s/mem bs=4 seek=%d 2>&1" %
        (pid, HOOK_VA // 4),
        6,
    )
    if rc != 0:
        raise Abort("unhook dd failed - remove battery if state is uncertain")
    got = read_mem_hex(dev, pid, HOOK_VA, 4)
    if got != HOOK_ORIG:
        raise Abort("unhook readback mismatch (%s) - remove battery" % got)
    print("  hook restored: %s" % got)
    print("  NOTE: ko / ISP patches / look effect / cave payload are NOT removed.")
    print("  Full functional reset requires removing the battery (~30 s).")


def main(mode):
    verify_local_artifacts()
    called = False
    failed = False

    def session(cam):
        nonlocal called, failed
        called = True
        dev = cam.dev
        try:
            common.set_terminal_timeout(cam)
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

            if mode == "unhook":
                pid = preflight(cam, dev, unhook_mode=True, allow_loaded_ko=True)
                unhook(cam, dev, pid)
                return

            pid = preflight(cam, dev, allow_loaded_ko=(mode == "ui"))
            if mode == "preflight":
                print("PREFLIGHT OK - nothing written")
                return

            if mode in ("ko", "full"):
                stage_files(cam, dev)
                if not ko_test(cam, dev):
                    raise Abort("ko load/self-check failed - remove battery before retry")
                if mode == "full":
                    apply_chain(cam, dev)

            if mode == "ui":
                if not ko_healthy(dev):
                    raise Abort("ui mode requires a healthy ko to be loaded already")
                stage_files(cam, dev)
                apply_chain(cam, dev)

            if mode in ("ui", "full"):
                if not ui_inject(cam, dev, pid):
                    failed = True
                    return
                print()
                print("=" * 60)
                print("UI INJECTION COMPLETE - functional state is in RAM")
                print("Persistent logs/config may remain under /tmp and /setting/zvc.")
                print("Unplug USB, then half-press -> tap -> hold MENU ~2s.")
                print("Full reset: remove battery ~30s (power-off is suspend).")
                print("=" * 60)
        except Abort as exc:
            failed = True
            print("ABORTED:", exc)
        finally:
            try:
                cam.setTerminalEnable(False)
            except Exception:
                pass

    print("connecting... mode:", mode)
    common.connect(session, driver="libusb")
    if not called:
        print("ERROR: no camera session was established")
        sys.exit(1)
    if failed:
        sys.exit(1)
    print("session closed")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "preflight"
    if mode not in ("preflight", "ko", "ui", "full", "unhook"):
        print("usage: inject_test.py [preflight|ko|ui|full|unhook]")
        sys.exit(2)
    main(mode)
