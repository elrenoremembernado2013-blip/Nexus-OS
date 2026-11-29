#!/usr/bin/env python3
"""Regression tests for NEXUS OS Release Recovery Phase 1 fixes.

Tests firmware/boot-mode handling, QEMU runner EOF disconnection handling,
guest-agent metadata-driven mount/error behavior, >15-char process cleanup,
viewable X11 window filtering, and CI workflow annotation preservation.
Zero host disk mutations.
"""
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_module(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, str(REPO_ROOT / rel_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


guest_mod = load_module("nexus_guest_test", "linux/test/nexus-guest-test.py")
runner_mod = load_module("qemu_graphical_runner", "linux/test/qemu-graphical-runner.py")


class Phase1ReleaseRecoveryTests(unittest.TestCase):
    def test_installer_bridge_never_bypasses_nexus_preflight(self):
        bridge = (REPO_ROOT / "linux/mint/nexus-system-bridge.py").read_text(encoding="utf-8")
        self.assertIn('"installer": [["nexus-installer-launcher", "--launch"]]', bridge)
        self.assertNotIn('"installer": [["nexus-installer-launcher", "--launch"], ["ubiquity"]]', bridge)
        self.assertIn('"installer": "install the NEXUS installer launcher; it performs preflight checks before starting Ubiquity"', bridge)
    def test_x11_window_filtering_ignores_hidden_10x10_leader(self):
        lines = [
            '0x1400003 "Install NEXUS OS": ("ubiquity" "Ubiquity")  10x10+10+10  +10+10',
            '0x1400099 "Install NEXUS OS": ("ubiquity" "Ubiquity")  760x580+100+80  +100+80',
            '0x1400105 "Display": ("xfce4-display-settings" "Xfce4-display-settings")  540x420+50+50  +50+50',
        ]
        # Hidden 10x10 even if IsViewable=True must be rejected; unmapped 760x580 must also be rejected
        viewable_map = {"0x1400003": True, "0x1400099": False, "0x1400105": True}
        res_unmapped = guest_mod.find_viewable_windows(
            {},
            lines,
            keywords=("ubiquity", "install"),
            min_width=400,
            min_height=300,
            check_viewable_fn=lambda _s, wid: viewable_map.get(wid, False),
        )
        self.assertEqual(res_unmapped, [])

        viewable_map["0x1400099"] = True
        res_mapped = guest_mod.find_viewable_windows(
            {},
            lines,
            keywords=("ubiquity", "install"),
            min_width=400,
            min_height=300,
            check_viewable_fn=lambda _s, wid: viewable_map.get(wid, False),
        )
        self.assertEqual(len(res_mapped), 1)
        self.assertTrue(res_mapped[0].startswith("0x1400099"))

    def test_terminate_user_cmd_handles_long_names_beyond_15_chars(self):
        with tempfile.TemporaryDirectory() as td:
            proc_root = Path(td)
            # PID 101: uid 1000, truncated comm "xfce4-display-s", full cmdline
            p101 = proc_root / "101"
            p101.mkdir()
            (p101 / "status").write_text("Name:\txfce4-display-s\nUid:\t1000\t1000\t1000\t1000\n", encoding="utf-8")
            (p101 / "comm").write_text("xfce4-display-s\n", encoding="utf-8")
            (p101 / "cmdline").write_bytes(b"/usr/bin/xfce4-display-settings\x00")

            # PID 102: uid 1000, lxqt-config-monitor (truncated comm "lxqt-config-mon")
            p102 = proc_root / "102"
            p102.mkdir()
            (p102 / "status").write_text("Name:\tlxqt-config-mon\nUid:\t1000\t1000\t1000\t1000\n", encoding="utf-8")
            (p102 / "comm").write_text("lxqt-config-mon\n", encoding="utf-8")
            (p102 / "cmdline").write_bytes(b"lxqt-config-monitor\x00")

            # PID 103: uid 0 (must NOT be killed when uid=1000)
            p103 = proc_root / "103"
            p103.mkdir()
            (p103 / "status").write_text("Name:\txfce4-display-s\nUid:\t0\t0\t0\t0\n", encoding="utf-8")
            (p103 / "comm").write_text("xfce4-display-s\n", encoding="utf-8")
            (p103 / "cmdline").write_bytes(b"/usr/bin/xfce4-display-settings\x00")

            killed = []

            def fake_kill(pid, sig):
                killed.append((pid, sig))
                if sig == 0:
                    raise ProcessLookupError()

            with mock.patch.object(guest_mod.os, "kill", side_effect=fake_kill):
                pids1 = guest_mod.terminate_user_cmd(1000, "xfce4-display-settings", proc_root=str(proc_root))
                pids2 = guest_mod.terminate_user_cmd(1000, "lxqt-config-monitor", proc_root=str(proc_root))

            self.assertEqual(pids1, [101])
            self.assertEqual(pids2, [102])
            self.assertIn((101, guest_mod.signal.SIGTERM), killed)
            self.assertIn((102, guest_mod.signal.SIGTERM), killed)
            self.assertNotIn((103, guest_mod.signal.SIGTERM), killed)

    def test_redact_log_lines_and_read_installed_metadata(self):
        lines = [
            "INFO: starting install",
            "CMD: --password=supersecret --luks-passphrase-file /tmp/pw",
            "passphrase: my-secret-pass",
            "token=abc123xyz",
        ]
        red = guest_mod.redact_log_lines(lines)
        joined = "\n".join(red)
        self.assertNotIn("supersecret", joined)
        self.assertNotIn("my-secret-pass", joined)
        self.assertNotIn("abc123xyz", joined)
        self.assertIn("[REDACTED]", joined)

        with tempfile.TemporaryDirectory() as td:
            mnt = Path(td)
            self.assertEqual(guest_mod.read_installed_metadata(mnt), {})
            (mnt / "etc").mkdir()
            (mnt / "etc/nexus-installed.json").write_text(json.dumps({"boot_mode": "bios", "edition": "lite-lxqt"}), encoding="utf-8")
            self.assertEqual(guest_mod.read_installed_metadata(mnt).get("boot_mode"), "bios")

    def test_disk_installer_has_one_terminal_success_block(self):
        src = (REPO_ROOT / "linux/installer/nexus-disk-install.sh").read_text(encoding="utf-8")
        success = 'log_msg "NEXUS OS installation completed successfully'
        self.assertEqual(src.count(success), 1, "installer success path must appear exactly once")
        self.assertEqual(src.count("# Determine live source"), 1, "installer preflight must not be duplicated")
        self.assertLess(src.index("# Determine live source"), src.index(success))
        self.assertNotIn("# Determine live source", src[src.index(success):])
        self.assertTrue(src.rstrip().endswith("fi"), "installer must end at its success guard")

    def test_disk_install_records_boot_mode_and_preserves_auto(self):
        src = (REPO_ROOT / "linux/installer/nexus-disk-install.sh").read_text(encoding="utf-8")
        self.assertIn('"boot_mode": bmode', src)
        self.assertIn('boot_mode=${EFFECTIVE_BOOT_MODE:-$BOOT_MODE}', src)
        self.assertIn('boot_mode=${EFFECTIVE_BOOT_MODE}', src)

        dry_uefi = subprocess.run(
            ["bash", str(REPO_ROOT / "linux/installer/nexus-disk-install.sh"), "--disk", "/dev/vda", "--edition", "lite-lxqt", "--boot-mode", "uefi", "--dry-run"],
            capture_output=True, text=True, check=True,
        ).stdout
        self.assertIn("boot_mode=uefi", dry_uefi)

        dry_bios = subprocess.run(
            ["bash", str(REPO_ROOT / "linux/installer/nexus-disk-install.sh"), "--disk", "/dev/vda", "--edition", "lite-lxqt", "--boot-mode", "bios", "--dry-run"],
            capture_output=True, text=True, check=True,
        ).stdout
        self.assertIn("boot_mode=bios", dry_bios)

        dry_auto = subprocess.run(
            ["bash", str(REPO_ROOT / "linux/installer/nexus-disk-install.sh"), "--disk", "/dev/vda", "--edition", "lite-lxqt", "--boot-mode", "auto", "--dry-run"],
            capture_output=True, text=True, check=True,
        ).stdout
        self.assertRegex(dry_auto, r"boot_mode=(uefi|bios)")

    def test_qemu_runner_eof_disconnect_exits_early_and_preserves_partial_report(self):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            qmp_sock = tdir / "qmp.sock"
            vs_sock = tdir / "vs.sock"
            out_dir = tdir / "out"
            out_dir.mkdir()

            # Mock QMP server + virtio-serial server thread? Wait: qemu-graphical-runner.py launches qemu_cmd
            # which connects to vs.sock (server created by QEMU in real life; runner connects as client!).
            # So our mock "qemu" subprocess creates qmp_sock and vs_sock, waits for runner to connect,
            # sends agent_started + live_done, and closes vs_sock immediately!
            mock_qemu = tdir / "mock_qemu.py"
            mock_qemu.write_text(
                """import json, socket, sys, time
qmp_path, vs_path = sys.argv[1], sys.argv[2]
qs = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
qs.bind(qmp_path)
qs.listen(2)
vs = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
vs.bind(vs_path)
vs.listen(2)

qc, _ = qs.accept()
qc.sendall(b'{"QMP":{"version":{}}}\\n')
qc.recv(4096)
qc.sendall(b'{"return":{}}\\n')

vc, _ = vs.accept()
vc.sendall((json.dumps({"event": "agent_started", "data": {"edition": "lite-lxqt", "mode": "live"}}) + "\\n").encode())
_cmd = vc.recv(4096)
vc.sendall((json.dumps({"event": "live_done", "data": {"edition": "lite-lxqt", "mode": "live", "desktop": {"wm": "openbox"}}}) + "\\n").encode())
time.sleep(0.1)
vc.close()
vs.close()
time.sleep(0.5)
qc.close()
qs.close()
""",
                encoding="utf-8",
            )
            cmd_json = json.dumps([sys.executable, str(mock_qemu), str(qmp_sock), str(vs_sock)])
            t0 = time.time()
            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "linux/test/qemu-graphical-runner.py"),
                    "--qemu-cmd-json", cmd_json,
                    "--qmp-sock", str(qmp_sock),
                    "--vserial-sock", str(vs_sock),
                    "--out-dir", str(out_dir),
                    "--do-install",
                    "--boot-mode", "uefi",
                    "--timeout-seconds", "30",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            elapsed = time.time() - t0
            self.assertNotEqual(proc.returncode, 0)
            self.assertLess(elapsed, 10.0, "Runner should exit immediately on EOF instead of waiting 30s timeout")
            res = json.loads(proc.stdout)
            self.assertTrue(res["agent_disconnected"])
            self.assertEqual(res["failure_reason"], "guest_agent_disconnected")
            self.assertIsNotNone(res["guest_report"])
            self.assertEqual(res["guest_report"]["desktop"]["wm"], "openbox")
            self.assertFalse(res["guest_report"]["install_report"]["install_success"])
            self.assertEqual(res["guest_report"]["install_report"]["reason"], "guest_agent_disconnected")

    def test_runners_and_workflow_wiring(self):
        for rel in (
            "linux/test/run-qemu-validation.sh",
            "linux/test/run-phase125-tests.sh",
            "linux/test/run-phase130-tests.sh",
        ):
            txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("--boot-mode uefi", txt, f"{rel} must pass --boot-mode uefi")

        rq = (REPO_ROOT / "linux/test/run-qemu-validation.sh").read_text(encoding="utf-8")
        self.assertIn("--bios-install-test", rq)
        self.assertIn("run_installed_bios_cmd_json", rq)
        self.assertIn("--boot-mode bios", rq)

        wf = (REPO_ROOT / ".github/workflows/iso-and-qemu-validation.yml").read_text(encoding="utf-8")
        fmt_diag = (REPO_ROOT / "linux/test/format-ci-diagnostics.py").read_text(encoding="utf-8")
        self.assertIn("vq_rc=$?", wf)
        self.assertIn("format-ci-diagnostics.py", wf)
        self.assertIn("NEXUS-124-", fmt_diag)
        self.assertIn("--bios-install-test", wf)

        gt = (REPO_ROOT / "linux/test/nexus-guest-test.py").read_text(encoding="utf-8")
        self.assertNotIn('subprocess.run(["pkill", "-u", str(uid), "-n", cmd_name]', gt)
        self.assertIn("terminate_user_cmd", gt)
        self.assertIn("find_viewable_windows", gt)
        self.assertIn("nexus-installer-launcher", gt)
        self.assertIn("bios_grub", gt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
