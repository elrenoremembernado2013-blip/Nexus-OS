#!/usr/bin/env python3
"""Phase 27.2 Regression Tests: Diagnostic Reliability & LXQt Qualification Recovery.

Covers all 8 required checks:
1. Failed systemd unit names & samples captured.
2. Journal error diagnostics redacted & preserved.
3. Separate CI failure annotations emitted cleanly under GitHub's 4096-byte cap.
4. Live-process Ubiquity stderr & proc-tree diagnostics captured before termination.
5. Unmapped, tiny (10x10), and crash/error windows rejected; real viewable windows accepted.
6. QEMU runner timeout, agent disconnect, kernel failure, desktop/panel failure classification.
7. Warm/cold diagnostics propagation & strict 3/3 installed-boot target preserved.
8. Polkit authentication & installer safety intact.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_module(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, str(REPO_ROOT / rel_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


guest_mod = load_module("nexus_guest_test_p27", "linux/test/nexus-guest-test.py")
runner_mod = load_module("qemu_graphical_runner_p27", "linux/test/qemu-graphical-runner.py")
ci_diag_mod = load_module("format_ci_diagnostics_p27", "linux/test/format-ci-diagnostics.py")


class Phase272DiagnosticRecoveryTests(unittest.TestCase):
    def test_1_failed_systemd_unit_names_and_samples_captured(self):
        raw = (
            "● systemd-modules-load.service loaded failed failed Load Kernel Modules\n"
            "  zramswap.service             loaded failed failed Linux kernel zram swap\n"
            "  foo-secret.service           loaded failed failed Service with token=abc123\n"
        )
        parsed = guest_mod.parse_failed_systemd_units(raw, max_units=10)
        self.assertEqual(parsed["count"], 3)
        self.assertEqual(
            parsed["names"],
            ["systemd-modules-load.service", "zramswap.service", "foo-secret.service"],
        )
        self.assertEqual(len(parsed["sample"]), 3)
        self.assertNotIn("abc123", "\n".join(parsed["sample"]))
        self.assertIn("[REDACTED]", "\n".join(parsed["sample"]))

    def test_2_journal_error_diagnostics_redacted_and_preserved(self):
        journal_lines = [
            "Nov 27 10:00:01 nexus kernel: EXT4-fs error (device vda2): ext4_find_entry",
            "Nov 27 10:00:02 nexus auth: failed password=topsecretpass token=tok999",
            "Nov 27 10:00:03 nexus systemd[1]: Failed to start zramswap.service.",
        ]
        red = guest_mod.redact_log_lines(journal_lines)
        joined = "\n".join(red)
        self.assertNotIn("topsecretpass", joined)
        self.assertNotIn("tok999", joined)
        self.assertIn("EXT4-fs error", joined)
        self.assertIn("[REDACTED]", joined)

    def test_3_separate_ci_failure_annotations_bounded_and_untruncated(self):
        huge_live_mem = {
            f"stage_{i}": {"used_ram_mib": 300 + i, "avail_ram_mib": 1500 - i, "cached_mib": 200, "swap_used_mib": 0, "cpu_usage_pct": 12.5, "oom_kill_count": 0}
            for i in range(12)
        }
        data = {
            "edition": "lite-lxqt",
            "accel": "tcg",
            "runs": [
                {
                    "ram_mib": 2048,
                    "uefi_boot_success": True,
                    "bios_boot_tested": False,
                    "live_attempts": 1,
                    "live_successes": 1,
                    "install_attempts": 1,
                    "install_successes": 1,
                    "installed_boot_attempts": 3,
                    "installed_boot_successes": 2,
                    "persistence_verified": True,
                    "live_reps": [
                        {
                            "desktop": {"wm_ready_sec": 12.3, "panel_ready_sec": 86.1, "panel_rss_mib": 42.0},
                            "zram_pressure": {"status": "ok"},
                            "install_report": {"elapsed_sec": 1700.9, "effective_boot_mode": "uefi"},
                            "stages": huge_live_mem,
                            "ubiquity_ui": {
                                "checked": True,
                                "launch_method": "ubiquity_ci_direct",
                                "launcher_verified": True,
                                "launcher_check_ok": True,
                                "launcher_dry_run_ok": True,
                                "desktop_entry_ok": True,
                                "polkit_agent_running": True,
                                "installer_process_started": True,
                                "real_window_mapped": False,
                                "window_verified": False,
                                "qualification_tier": "process_started_unmapped",
                                "diagnostics": {
                                    "ub_pid": 4321,
                                    "ub_alive": True,
                                    "ub_returncode": None,
                                    "process_tree": [{"pid": 4321, "ppid": 1, "comm": "ubiquity", "state": "S", "wchan": "poll_schedule_timeout", "cmdline": "ubiquity --debug gtk_ui"}],
                                    "x11_windows_detailed": [{"id": "0x1400003", "width": 10, "height": 10, "map_state": "IsUnMapped", "line": "10x10"}],
                                    "ub_stderr_tail": ["Gtk-WARNING: cannot open something", "Traceback line password=secretpass"],
                                    "installer_debug_tail": ["Ubiquity step debug line " + ("x" * 120) for _ in range(25)],
                                    "installer_syslog_tail": ["syslog line " + ("y" * 100) for _ in range(15)],
                                },
                            },
                            "native_services": {"ok": True},
                            "screenshots": [],
                        }
                    ],
                    "installed_boots": [
                        {
                            "boot_num": 1,
                            "source": "warm_cycle",
                            "booted_from_vda": True,
                            "live_iso_absent": True,
                            "graphical_session_success": True,
                            "installed_checks": {
                                "failed_systemd_units": 2,
                                "failed_systemd_units_names": ["systemd-modules-load.service", "zramswap.service"],
                                "failed_systemd_units_sample": ["systemd-modules-load.service loaded failed", "zramswap.service loaded failed"],
                                "journal_err_count": 3,
                                "journal_err_sample": ["err1 password=badpw", "err2 disk timeout", "err3 service failed"],
                            },
                        }
                    ],
                    "warm_diag": {
                        "vm_exited_cleanly": False,
                        "agent_disconnected": False,
                        "failure_reason": "vm_timed_out",
                        "failure_category": "qemu_timeout",
                        "cycles_count": 1,
                        "expected_boots": 2,
                        "desktop_failed": None,
                        "screenshots": [{"name": "b2_98_timeout_screen", "non_black_pct": 88.2}],
                        "serial_tail": [f"[{i}] systemd[1]: Reached target multi-user" for i in range(20)],
                    },
                    "cold_diag": {
                        "vm_exited_cleanly": True,
                        "agent_disconnected": False,
                        "failure_reason": None,
                        "failure_category": None,
                        "cycles_count": 1,
                        "expected_boots": 1,
                        "desktop_failed": None,
                        "screenshots": [],
                        "serial_tail": ["[OK] Booted clean"],
                    },
                }
            ],
        }
        lines, exit_rc = ci_diag_mod.build_annotations(data, "lite-lxqt-main", vq_rc=1)
        self.assertEqual(exit_rc, 1)
        joined = "\n".join(lines)
        self.assertIn("NEXUS-124-FAIL-DIAG-lite-lxqt-main-2048M-BOOT::", joined)
        self.assertIn("NEXUS-124-FAIL-DIAG-lite-lxqt-main-2048M-WARM::", joined)
        self.assertIn("NEXUS-124-FAIL-DIAG-lite-lxqt-main-2048M-UBIQUITY::", joined)
        self.assertNotIn("secretpass", joined)
        self.assertNotIn("badpw", joined)

        for ln in lines:
            if ln.startswith("::notice "):
                payload_str = ln.split("::", 2)[2]
                self.assertLessEqual(len(payload_str.encode("utf-8")), 3500, f"Annotation exceeded cap: {ln[:80]}")
                parsed = json.loads(payload_str)
                self.assertIsInstance(parsed, dict)

        boot_line = [ln for ln in lines if "FAIL-DIAG-lite-lxqt-main-2048M-BOOT::" in ln][0]
        boot_json = json.loads(boot_line.split("::", 2)[2])
        self.assertEqual(boot_json["boots"][0]["failed_systemd_units_names"], ["systemd-modules-load.service", "zramswap.service"])
        self.assertTrue(any("disk timeout" in s for s in boot_json["boots"][0]["journal_err_sample"]))

        warm_line = [ln for ln in lines if "FAIL-DIAG-lite-lxqt-main-2048M-WARM::" in ln][0]
        warm_json = json.loads(warm_line.split("::", 2)[2])
        self.assertEqual(warm_json["failure_reason"], "vm_timed_out")
        self.assertEqual(warm_json["failure_category"], "qemu_timeout")
        self.assertEqual(warm_json["cycles_count"], 1)

        ub_line = [ln for ln in lines if "FAIL-DIAG-lite-lxqt-main-2048M-UBIQUITY::" in ln][0]
        ub_json = json.loads(ub_line.split("::", 2)[2])
        self.assertTrue(ub_json["launcher_verified"])
        self.assertTrue(ub_json["installer_process_started"])
        self.assertFalse(ub_json["real_window_mapped"])
        self.assertIn("Gtk-WARNING", "\n".join(ub_json["ub_stderr_tail"]))

    def test_4_live_process_ubiquity_stderr_and_proc_tree_captured_before_kill(self):
        with tempfile.TemporaryDirectory() as td:
            stderr_file = Path(td) / "ub-stderr.log"
            with open(stderr_file, "w", encoding="utf-8") as fh:
                proc = subprocess.Popen(
                    [
                        sys.executable,
                        "-c",
                        "import sys, time; sys.stderr.write('ubiquity live stderr token=secret99\\n'); sys.stderr.flush(); time.sleep(10)",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=fh,
                    text=True,
                )
            try:
                # Give child a moment to flush stderr while remaining alive
                import time
                for _ in range(20):
                    if stderr_file.stat().st_size > 0:
                        break
                    time.sleep(0.05)

                sess = {"home": td, "display": ":0", "xauthority": "/tmp/.Xauth"}
                diag = guest_mod.collect_ubiquity_diagnostics(
                    sess,
                    before_ub=set(),
                    ub_proc=proc,
                    ub_stderr_path=stderr_file,
                    proc_root="/proc",
                    x11_windows_fn=lambda _s: ['0x200001 "Install NEXUS OS": ("ubiquity" "Ubiquity")  10x10+10+10  +10+10'],
                    map_state_fn=lambda _s, _w: "IsUnMapped",
                )
                self.assertTrue(diag["ub_alive"])
                self.assertIsNone(diag["ub_returncode"])
                self.assertEqual(diag["ub_pid"], proc.pid)
                self.assertTrue(any("ubiquity live stderr" in ln for ln in diag["ub_stderr_tail"]))
                self.assertNotIn("secret99", "\n".join(diag["ub_stderr_tail"]))
                self.assertTrue(any(p["pid"] == proc.pid for p in diag["process_tree"]))
                self.assertEqual(diag["x11_windows_detailed"][0]["map_state"], "IsUnMapped")
            finally:
                proc.terminate()
                proc.wait(timeout=5)

    def test_5_unmapped_tiny_and_crash_windows_rejected(self):
        lines = [
            '0x1400003 "Install NEXUS OS": ("ubiquity" "Ubiquity")  10x10+10+10  +10+10',
            '0x1400004 "Installer crashed": ("apport-gtk" "Apport-gtk")  640x480+80+80  +80+80',
            '0x1400005 "Install NEXUS OS": ("ubiquity" "Ubiquity")  760x580+100+80  +100+80',
        ]
        viewable = {"0x1400003": True, "0x1400004": True, "0x1400005": False}
        res_bad = guest_mod.find_viewable_windows(
            {},
            lines,
            keywords=("ubiquity", "install"),
            min_width=400,
            min_height=300,
            check_viewable_fn=lambda _s, wid: viewable.get(wid, False),
        )
        self.assertEqual(res_bad, [], "10x10 leader, crash dialog, and IsUnMapped window must all be rejected")

        viewable["0x1400005"] = True
        res_good = guest_mod.find_viewable_windows(
            {},
            lines,
            keywords=("ubiquity", "install"),
            min_width=400,
            min_height=300,
            check_viewable_fn=lambda _s, wid: viewable.get(wid, False),
        )
        self.assertEqual(len(res_good), 1)
        self.assertTrue(res_good[0].startswith("0x1400005"))

    def test_6_qemu_runner_failure_classification_categories(self):
        self.assertEqual(
            runner_mod.classify_failure_reason([], 2, None, False, None, False, None, None, serial_tail=[]),
            ("vm_timed_out", "qemu_timeout"),
        )
        self.assertEqual(
            runner_mod.classify_failure_reason([], 2, None, False, None, False, None, None, serial_tail=[], boot_timed_out=True),
            ("vm_boot_timed_out", "qemu_timeout"),
        )
        self.assertEqual(
            runner_mod.classify_failure_reason([], 2, None, True, None, False, None, None, serial_tail=[]),
            ("guest_agent_disconnected", "agent_disconnected"),
        )
        self.assertEqual(
            runner_mod.classify_failure_reason(
                [], 1, None, True, 1, False, None, None,
                serial_tail=["[    3.123456] Kernel panic - not syncing: VFS: Unable to mount root fs"],
            ),
            ("guest_agent_disconnected", "guest_kernel_failure"),
        )
        self.assertEqual(
            runner_mod.classify_failure_reason([], 1, {"lightdm_active": False, "wm": None}, False, 0, False, None, None),
            ("desktop_session_failure", "desktop_session_failure"),
        )
        self.assertEqual(
            runner_mod.classify_failure_reason([], 1, {"reason": "panel_timeout", "lightdm_active": True, "wm": "openbox"}, False, 0, False, None, None),
            ("panel_timeout", "panel_timeout"),
        )

    def test_7_warm_cold_diag_propagation_and_strict_3_of_3_boot_target(self):
        rq = (REPO_ROOT / "linux/test/run-qemu-validation.sh").read_text(encoding="utf-8")
        self.assertIn('"installed_boot_attempts": 3 if inst_try_count > 0 else 0', rq)
        self.assertIn("--expected-boots 2", rq)
        self.assertIn("--timeout-seconds 1800", rq)
        self.assertIn("--panel-wait-sec 120", rq)
        self.assertIn("--boot-timeout-seconds 600", rq)
        self.assertIn("rcutree.rcu_cpu_stall_timeout=60", rq)
        self.assertIn('(( QEMU_SMP > 2 )) && QEMU_SMP=2', rq)
        self.assertIn('fr in ("vm_boot_timed_out", "vm_timed_out")', rq)
        self.assertIn('not has_inst and fc == "qemu_process_exit"', rq)
        self.assertIn("installed warm-reboot cycle after TCG timeout", rq)
        self.assertIn("installed cold-boot after TCG timeout", rq)
        self.assertIn("cycles < 2 and fc == \"qemu_timeout\"", rq)
        self.assertIn("cycles == 1 and fc == \"guest_kernel_failure\"", rq)
        self.assertIn("cycles < 1 and fc == \"qemu_timeout\"", rq)
        self.assertIn("--serial-log", rq)
        self.assertIn('"failure_reason": failure_reason', rq)
        self.assertIn('"failure_category": failure_category', rq)
        self.assertIn('"agent_disconnected": idata.get("agent_disconnected")', rq)

        gt = (REPO_ROOT / "linux/test/nexus-guest-test.py").read_text(encoding="utf-8")
        self.assertIn("def safe_unmount(", gt)
        self.assertIn("safe_unmount(dmnt)", gt)
        p125 = (REPO_ROOT / "linux/test/run-phase125-tests.sh").read_text(encoding="utf-8")
        self.assertIn('"install_reason"', p125)

        vq = (REPO_ROOT / "linux/test/run-virtual-qualification.sh").read_text(encoding="utf-8")
        self.assertIn("real_window_mapped", vq)
        self.assertIn('"vm_settings"', vq)

        # Verify compaction keeps b=1 and failure evaluator flags boot-level app/efi/grub failures
        boot3_data = {
            "runs": [
                {
                    "ram_mib": 4096,
                    "uefi_boot_success": True,
                    "live_attempts": 1,
                    "live_successes": 1,
                    "install_attempts": 1,
                    "install_successes": 1,
                    "installed_boot_attempts": 3,
                    "installed_boot_successes": 3,
                    "persistence_verified": True,
                    "live_reps": [
                        {
                            "stages": {"1_post_login": {"used_ram_mib": 400, "available_ram_mib": 3500}},
                            "screenshots": [(f"s{i}", 90.0) for i in range(10)],
                        }
                    ],
                    "installed_boots": [
                        {
                            "boot_num": idx,
                            "booted_from_vda": True,
                            "live_iso_absent": True,
                            "efi_boot_ok": True,
                            "grub_cfg_ok": True,
                            "login_success": True,
                            "graphical_session_success": True,
                            "application_test_success": (idx != 1),
                            "screenshots": [{"name": f"shot_{idx}_{j}", "non_black_pct": 85.0} for j in range(12)],
                        }
                        for idx in (1, 2, 3)
                    ],
                }
            ]
        }
        # Normalize live_reps screenshots shape to dicts as expected by format-ci-diagnostics
        boot3_data["runs"][0]["live_reps"][0]["screenshots"] = [{"name": f"s{i}", "non_black_pct": 90.0} for i in range(20)]
        out_lines, out_rc = ci_diag_mod.build_annotations(boot3_data, "cinnamon", vq_rc=1, max_bytes=1200)
        self.assertEqual(out_rc, 1)
        summary_line = next(ln for ln in out_lines if "NEXUS-124-cinnamon-4096M::" in ln)
        summary_obj = json.loads(summary_line.split("::", 2)[2])
        self.assertEqual(summary_obj["live_mem"]["1_post_login"]["a"], 3500)
        boot_nums = [b["b"] for b in summary_obj["boots"]]
        self.assertIn(1, boot_nums, f"b=1 must be preserved under compaction: {boot_nums}")
        self.assertTrue(any("NEXUS-124-FAIL-DIAG-cinnamon-4096M-BOOT::" in ln for ln in out_lines))

    def test_8_polkit_and_installer_safety_intact(self):
        launcher = (REPO_ROOT / "linux/installer/nexus-installer-launcher.sh").read_text(encoding="utf-8")
        self.assertIn("pkexec ubiquity", launcher)
        self.assertNotIn("NOPASSWD", launcher)

        disk_inst = (REPO_ROOT / "linux/installer/nexus-disk-install.sh").read_text(encoding="utf-8")
        self.assertNotIn("passwd -d", disk_inst)
        self.assertIn("passwd -l", disk_inst)
        self.assertIn("SAFETY ABORT: provide --password-file, --password-hash, or --autologin", disk_inst)

        app_js = (REPO_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("strip.innerHTML", app_js)

        gt = (REPO_ROOT / "linux/test/nexus-guest-test.py").read_text(encoding="utf-8")
        self.assertIn('"--dry-run"', gt)
        self.assertIn('"launcher_verified": launcher_verified', gt)
        self.assertIn('"polkit_agent_running": polkit_agent_running', gt)
        self.assertIn('"ecosystems" in r_cs', gt)

        audit = subprocess.run(
            ["bash", str(REPO_ROOT / "linux/security/nexus-security-audit.sh"), "--repo-only", "--repo", ".", "--strict"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        rep = json.loads(audit.stdout)
        self.assertEqual(rep["summary"]["fail"], 0)
        self.assertEqual(rep["summary"]["warn"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
