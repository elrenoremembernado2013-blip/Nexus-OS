#!/usr/bin/env python3
"""Regression tests for real GUI application-window verification."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "linux" / "test" / "nexus-guest-test.py"
SPEC = importlib.util.spec_from_file_location("nexus_guest_test", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

DIAG_PATH = ROOT / "linux" / "test" / "format-ci-diagnostics.py"
DIAG_SPEC = importlib.util.spec_from_file_location("format_ci_diagnostics", DIAG_PATH)
assert DIAG_SPEC and DIAG_SPEC.loader
DIAG_MOD = importlib.util.module_from_spec(DIAG_SPEC)
DIAG_SPEC.loader.exec_module(DIAG_MOD)

candidate = MODULE.app_window_candidate

# Qt creates tiny helper/selection-owner windows named after the application.
assert not candidate(
    '0x2000004 "Qt Selection Owner for pcmanfm-qt": () 3x3+0+0 +0+0',
    'WM_CLASS(STRING) = "pcmanfm-qt", "Pcmanfm-qt"',
    ("pcmanfm-qt", "pcmanfm"),
)

# A matching WM_CLASS plus a substantial mapped-window geometry is real evidence.
assert candidate(
    '0x2200006 " / ": () 960x640+0+0 +0+0',
    'WM_CLASS(STRING) = "pcmanfm-qt", "Pcmanfm-qt"\\nWM_NAME(STRING) = "/"',
    ("pcmanfm-qt", "pcmanfm"),
)
assert candidate(
    '0x2400008 "QTerminal": () 800x500+20+40 +20+40',
    'WM_CLASS(STRING) = "qterminal", "QTerminal"',
    ("qterminal", "terminal"),
)
assert candidate(
    '0x2600006 "Configuration Center": () 696x404+0+0 +0+0',
    'WM_CLASS(STRING) = "lxqt-config", "Lxqt-config"',
    ("lxqt-config", "configuration center"),
)

# A large unrelated window must not be attributed to an application under test.
assert not candidate(
    '0x2600010 "System Settings": () 900x700+0+0 +0+0',
    'WM_CLASS(STRING) = "unrelated-settings", "Unrelated-settings"',
    ("lxqt-config", "configuration center"),
)

# Desktop app launch environment must carry user HOME/XDG_RUNTIME_DIR/D-Bus and session_env.
sess = {
    "uid": 1000,
    "user": "nexus",
    "home": "/home/nexus",
    "display": ":0",
    "xauthority": "/home/nexus/.Xauthority",
    "dbus": "",
    "session_env": {
        "LANG": "en_US.UTF-8",
        "XDG_CURRENT_DESKTOP": "LXQt",
        "QT_QPA_PLATFORMTHEME": "lxqt",
        "XDG_DATA_DIRS": "/usr/local/share:/usr/share",
        "PATH": "/home/nexus/.local/bin:/usr/bin",
    },
}
env = MODULE.user_systemd_env(sess)
assert env["HOME"] == "/home/nexus"
assert env["USER"] == "nexus"
assert env["LOGNAME"] == "nexus"
assert env["XDG_RUNTIME_DIR"] == "/run/user/1000"
assert env["DBUS_SESSION_BUS_ADDRESS"] == "unix:path=/run/user/1000/bus"
assert env["XDG_CURRENT_DESKTOP"] == "LXQt"
assert env["QT_QPA_PLATFORMTHEME"] == "lxqt"
assert env["LANG"] == "en_US.UTF-8"
assert "/usr/bin" in env["PATH"].split(":")

# run_as_user must use user_systemd_env (not bare x_env with HOME=/root) and support stderr capture.
guest_src = MODULE_PATH.read_text(encoding="utf-8")
assert "env = user_systemd_env(sess)" in guest_src
with tempfile.TemporaryDirectory() as td:
    err_log = Path(td) / "app.stderr.log"
    cur_sess = {
        "uid": os.getuid(),
        "user": os.environ.get("USER", "user"),
        "home": td,
        "display": ":0",
        "xauthority": str(Path(td) / ".Xauthority"),
        "dbus": "unix:path=/tmp/dbus-test",
        "session_env": {"XDG_CURRENT_DESKTOP": "X-Cinnamon", "LANG": "C.UTF-8"},
    }
    proc = MODULE.run_as_user(
        cur_sess,
        [
            sys.executable,
            "-c",
            "import os, sys; sys.stderr.write(os.environ['HOME'] + '|' + os.environ['XDG_RUNTIME_DIR'] + '|' + os.environ['XDG_CURRENT_DESKTOP'] + '\\n')",
        ],
        stderr_path=err_log,
    )
    assert proc.wait(timeout=10) == 0
    err_text = err_log.read_text(encoding="utf-8").strip()
    assert err_text == f"{td}|/run/user/{os.getuid()}|X-Cinnamon", f"Unexpected run_as_user env output: {err_text!r}"

# is_real_app_window must skip tiny/selection-owner windows before spawning xwininfo -id/xprop.
orig_viewable = MODULE.is_window_viewable
viewable_calls = []
try:
    MODULE.is_window_viewable = lambda _s, wid: viewable_calls.append(wid) or True
    assert not MODULE.is_real_app_window(
        sess,
        '0x2000004 "Qt Selection Owner for pcmanfm-qt": () 3x3+0+0 +0+0',
        ("pcmanfm-qt",),
    )
    assert not MODULE.is_real_app_window(
        sess,
        '0x2000005 "helper": ("pcmanfm-qt" "Pcmanfm-qt") 120x80+0+0 +0+0',
        ("pcmanfm-qt",),
    )
    assert viewable_calls == [], f"Expected no xwininfo -id calls on helper windows, got {viewable_calls}"
finally:
    MODULE.is_window_viewable = orig_viewable

# TCG app-map timeouts must allow realistic cold-start windows without weakening verification.
assert MODULE.compute_app_wait_seconds("live", 512) == 90
assert MODULE.compute_app_wait_seconds("live", 1024) == 60
assert MODULE.compute_app_wait_seconds("live", 4096) == 90
assert MODULE.compute_app_wait_seconds("installed", 2048) == 60
assert MODULE.compute_app_wait_seconds("installed", 2048, boot_num=1) == 90
assert MODULE.compute_app_wait_seconds("installed", 2048, boot_num=2) == 60
assert MODULE.compute_app_wait_seconds("installed", 4096) == 45
assert MODULE.compute_app_wait_seconds("installed", 4096, boot_num=1) == 90

# CI failure formatter must propagate compact per-app failure diagnostics under the 3500-byte cap.
diag_data = {
    "runs": [
        {
            "ram_mib": 2048,
            "uefi_boot_success": True,
            "live_attempts": 1,
            "live_successes": 0,
            "install_attempts": 1,
            "install_successes": 1,
            "installed_boot_attempts": 3,
            "installed_boot_successes": 3,
            "persistence_verified": True,
            "live_reps": [
                {
                    "rep": "rep-1",
                    "login_success": True,
                    "graphical_session_success": True,
                    "application_test_success": False,
                    "wm_ready_sec": 31.3,
                    "panel_ready_sec": 78.3,
                    "apps": {
                        "file_manager": {"cmd": "nemo", "window_verified": True, "elapsed_sec": 4.2, "returncode": None},
                        "terminal": {"cmd": "gnome-terminal", "window_verified": True, "elapsed_sec": 2.1, "returncode": 0},
                        "settings": {
                            "cmd": "cinnamon-settings",
                            "window_verified": False,
                            "elapsed_sec": 60.0,
                            "returncode": 1,
                            "reason": "process_exited_nonzero_1",
                            "stderr_tail": ["Gtk-WARNING: test password=topsecret"],
                        },
                    },
                }
            ],
            "installed_boots": [],
        }
    ]
}
lines, rc = DIAG_MOD.build_annotations(diag_data, "cinnamon-2048", vq_rc=1)
assert rc == 1
boot_diag_lines = [ln for ln in lines if "NEXUS-124-FAIL-DIAG-cinnamon-2048-2048M-BOOT::" in ln]
assert len(boot_diag_lines) == 1
boot_payload = json.loads(boot_diag_lines[0].split("::", 2)[2])
assert boot_payload["live_reps"][0]["apps_diag"]["settings"]["cmd"] == "cinnamon-settings"
assert "topsecret" not in boot_diag_lines[0]

# Transient D-Bus StartServiceByName errors must be recognized for a single bounded retry
assert MODULE.is_transient_dbus_activation_error(
    1,
    ["# Error constructing proxy for org.gnome.Terminal:/org/gnome/Terminal/Factory0: Error calling StartServiceByName for org.gnome.Terminal: Timeout was reached"],
)
assert not MODULE.is_transient_dbus_activation_error(0, ["StartServiceByName"])
assert not MODULE.is_transient_dbus_activation_error(1, ["Gtk-CRITICAL: something else"])

# Guest agent exception fallback must NEVER claim install_report.executed=True when do_install=False
rep_no_inst = MODULE.build_agent_exception_report("lite-lxqt", "live", 0, RuntimeError("xwininfo timed out"), do_install=False)
assert rep_no_inst["install_report"]["executed"] is False
assert rep_no_inst["install_report"]["reason"] == "guest_agent_exception"
assert "xwininfo timed out" in rep_no_inst["agent_error"]
rep_with_inst = MODULE.build_agent_exception_report("lite-lxqt", "live", 0, RuntimeError("disk err"), do_install=True)
assert rep_with_inst["install_report"]["executed"] is True

# Live-rep agent_error must surface in NEXUS-124-FAIL-DIAG-*-BOOT annotations
diag_data["runs"][0]["live_reps"][0]["agent_error"] = "xwininfo timed out password=secretvalue"
diag_data["runs"][0]["live_reps"][0]["login_success"] = False
diag_data["runs"][0]["live_reps"][0]["failure_category"] = "agent_disconnected"
diag_data["runs"][0]["live_reps"][0]["serial_tail"] = ["kernel: booting", "lightdm started token=tok123"]
lines2, _ = DIAG_MOD.build_annotations(diag_data, "lite-lxqt-512", vq_rc=1)
boot_diag_lines2 = [ln for ln in lines2 if "NEXUS-124-FAIL-DIAG-lite-lxqt-512-2048M-BOOT::" in ln]
boot_payload2 = json.loads(boot_diag_lines2[0].split("::", 2)[2])
assert "xwininfo timed out" in boot_payload2["live_reps"][0]["agent_error"]
assert boot_payload2["live_reps"][0]["failure_category"] == "agent_disconnected"
assert "tok123" not in boot_diag_lines2[0]
assert "secretvalue" not in boot_diag_lines2[0]

# Ephemeral QEMU test agent must stay protected from 512M OOM kills, and Cinnamon/XFCE repeat runs settle 60s
hook_src = (ROOT / "linux" / "test" / "casper-test-hook.sh").read_text(encoding="utf-8")
assert "OOMScoreAdjust=-500" in hook_src
rqv_src = (ROOT / "linux" / "test" / "run-qemu-validation.sh").read_text(encoding="utf-8")
assert "rep_idle=60" in rqv_src

# Cinnamon/XFCE provisioning must skip fwupd-refresh.service & fwupd.service in VMs and <1 GiB PCs cleanly
prov_src = (ROOT / "linux" / "mint" / "provision-nexus-guest.sh").read_text(encoding="utf-8")
assert "fwupd-refresh.service" in prov_src and "fwupd.service" in prov_src
assert "10-nexus-vm-skip.conf" in prov_src
assert "ConditionVirtualization=no" in prov_src
assert "ConditionMemory=>=1024M" in prov_src

# Full preinstalled app parity map covers all 4 editions & checks candidate binaries cleanly
assert set(MODULE.PREINSTALLED_EDITION_APPS.keys()) == {"cinnamon", "xfce", "lite-lxqt", "lite"}
for ed, spec in MODULE.PREINSTALLED_EDITION_APPS.items():
    assert len(spec["required_bins"]) >= 6, f"{ed} missing required_bins"
    assert len(spec["extra_gui"]) >= 2, f"{ed} missing extra_gui"

# Execute verify_preinstalled_apps_and_launchers end-to-end with mocked X11/process calls across cinnamon & xfce
import types as _types
with tempfile.TemporaryDirectory() as app_tmp:
    tmp_path = Path(app_tmp)
    orig_which = MODULE.shutil.which
    orig_x11 = MODULE.x11_windows
    orig_real = MODULE.is_real_app_window
    orig_run_u = MODULE.run_as_user
    orig_cap_u = MODULE.run_as_user_capture
    orig_path_cls = MODULE.Path
    seen_cmds = []

    class _FakeProc:
        def __init__(self, cmd):
            self.pid = 99999
            self.cmd = cmd
        def poll(self):
            return 0

    def _fake_which(name):
        return f"/usr/bin/{name}"

    _win_tick = {"n": 0}
    def _fake_x11(sess):
        _win_tick["n"] += 1
        return [f"0x{_win_tick['n']:x} \"FakeApp\": (\"fake\" \"Fake\") 800x600+0+0"]

    def _fake_real(sess, line, keywords):
        return True

    def _fake_run_u(sess, cmd, **kw):
        seen_cmds.append(cmd)
        return _FakeProc(cmd)

    def _fake_cap_u(sess, cmd, **kw):
        return _types.SimpleNamespace(returncode=0, stdout="Would exec: ok\n", stderr="")

    try:
        MODULE.shutil.which = _fake_which
        MODULE.x11_windows = _fake_x11
        MODULE.is_real_app_window = _fake_real
        MODULE.run_as_user = _fake_run_u
        MODULE.run_as_user_capture = _fake_cap_u
        res_cin = MODULE.verify_preinstalled_apps_and_launchers({"uid": 1000, "gid": 1000, "user": "linux", "home": str(tmp_path)}, "cinnamon", ram_mib=2048, boot_num=1, verify_windows=True)
        assert res_cin["preinstalled_apps_ok"] is True, res_cin
        assert res_cin["extra_gui"]["browser"]["ok"] is True and res_cin["extra_gui"]["browser"]["cmd"] == "firefox"
        assert any("--profile" in c for c in seen_cmds), seen_cmds
        assert not (tmp_path / ".nexus-test-firefox").exists()
        res_xfce = MODULE.verify_preinstalled_apps_and_launchers({"uid": 1000, "gid": 1000, "user": "linux", "home": str(tmp_path)}, "xfce", ram_mib=2048, boot_num=1, verify_windows=True)
        assert res_xfce["preinstalled_apps_ok"] is True, res_xfce
    finally:
        MODULE.shutil.which = orig_which
        MODULE.x11_windows = orig_x11
        MODULE.is_real_app_window = orig_real
        MODULE.run_as_user = orig_run_u
        MODULE.run_as_user_capture = orig_cap_u

print("PASS QEMU app-window identity, session env propagation, helper-window fast-reject, and diagnostics")
