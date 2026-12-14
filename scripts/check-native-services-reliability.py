#!/usr/bin/env python3
"""Phase 14 reliability tests for native Linux services, CLI helpers, and bridge error handling.

Uses temporary directories, synthetic /proc + /sys trees, and mocked command
stubs so host packages, disks, and system configuration are never modified.
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PATH = REPO_ROOT / "linux" / "mint" / "nexus-system-bridge.py"
STORE_CLI = REPO_ROOT / "linux" / "mint" / "nexus-store-cli.sh"
GAMING_CLI = REPO_ROOT / "linux" / "mint" / "nexus-gaming-cli.sh"
SECURITY_CLI = REPO_ROOT / "linux" / "mint" / "nexus-security-cli.sh"
AUDIT_CLI = REPO_ROOT / "linux" / "security" / "nexus-security-audit.sh"


def load_bridge_module():
    spec = importlib.util.spec_from_file_location("nexus_system_bridge", BRIDGE_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_stub(bin_dir: Path, name: str, script_body: str) -> Path:
    target = bin_dir / name
    target.write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + script_body + "\n", encoding="utf-8")
    target.chmod(0o755)
    return target


def test_telemetry_missing_and_restricted_permissions(bridge) -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        proc_dir = tmp / "proc"
        sys_dir = tmp / "sys"
        proc_dir.mkdir()
        sys_dir.mkdir()

        # 1. Completely missing /proc files & /sys thermal/battery sensors
        snap = bridge.collect_telemetry_snapshot(proc_root=proc_dir, sys_root=sys_dir, sample_seconds=0.0)
        assert snap["processor"]["summary"] == "Unavailable"
        assert snap["memory"]["summary"] == "Unavailable"
        assert snap["network"]["summary"] == "Unavailable"
        assert snap["battery"]["summary"] == "Unavailable"
        assert snap["temperature"]["summary"] == "Unavailable"
        assert snap["processes"]["summary"] == "Unavailable"

        # 2. Malformed /proc/stat & /proc/meminfo & unreadable thermal sensor
        (proc_dir / "stat").write_text("cpu bad data\n", encoding="utf-8")
        (proc_dir / "meminfo").write_text("MemTotal: invalid kB\n", encoding="utf-8")
        thermal = sys_dir / "class" / "thermal" / "thermal_zone0"
        thermal.mkdir(parents=True)
        temp_file = thermal / "temp"
        temp_file.write_text("45000\n", encoding="utf-8")
        temp_file.chmod(0o000)
        try:
            snap2 = bridge.collect_telemetry_snapshot(proc_root=proc_dir, sys_root=sys_dir, sample_seconds=0.0)
            assert snap2["processor"]["summary"] == "Unavailable"
            assert snap2["memory"]["summary"] == "Unavailable"
            if os.geteuid() != 0:
                assert snap2["temperature"]["summary"] == "Unavailable"
        finally:
            temp_file.chmod(0o644)

        # 3. Valid synthetic sensor & memory files
        (proc_dir / "meminfo").write_text("MemTotal: 4096000 kB\nMemAvailable: 2048000 kB\n", encoding="utf-8")
        (thermal / "temp").write_text("48500\n", encoding="utf-8")
        (thermal / "type").write_text("x86_pkg_temp\n", encoding="utf-8")
        snap3 = bridge.collect_telemetry_snapshot(proc_root=proc_dir, sys_root=sys_dir, sample_seconds=0.0)
        assert "4000 MiB" in snap3["memory"]["summary"]
        assert snap3["temperature"]["summary"] == "48.5 °C"
        assert snap3["temperature"]["detail"] == "x86_pkg_temp"
    print("PASS telemetry handles missing /proc, /sys sensors, malformed data, and permission restrictions")


def test_tool_launching_boundaries(bridge) -> None:
    # Unknown category must fail cleanly
    res_unknown = bridge.launch_allowlisted_tool("does-not-exist")
    assert res_unknown["ok"] is False

    # Headless (no DISPLAY/WAYLAND_DISPLAY) must refuse GUI launch rather than claiming success
    orig_display = os.environ.pop("DISPLAY", None)
    orig_wayland = os.environ.pop("WAYLAND_DISPLAY", None)
    try:
        with tempfile.TemporaryDirectory() as td:
            bin_dir = Path(td)
            make_stub(bin_dir, "nemo", "exit 0")
            orig_path = os.environ.get("PATH", "")
            os.environ["PATH"] = f"{bin_dir}:{orig_path}"
            try:
                res_headless = bridge.launch_allowlisted_tool("files")
                assert res_headless["ok"] is False
                assert "display session" in res_headless["message"].lower()
            finally:
                os.environ["PATH"] = orig_path
    finally:
        if orig_display is not None:
            os.environ["DISPLAY"] = orig_display
        if orig_wayland is not None:
            os.environ["WAYLAND_DISPLAY"] = orig_wayland
    print("PASS tool launcher refuses unknown categories and headless GUI claims")


def test_pty_disconnect_exit_and_http_error_handling(bridge) -> None:
    # 1. Manager unit tests: exited session reap + errors on closed session
    mgr = bridge.TerminalSessionManager(max_sessions=2)
    sid = mgr.open_session()
    mgr.write(sid, "exit 0\n")
    deadline = time.monotonic() + 3.0
    exited = False
    while time.monotonic() < deadline:
        _, code = mgr.read(sid, timeout=0.05)
        if code is not None:
            exited = True
            break
    assert exited, "Expected bash PTY session to exit"
    # Second read drains and reaps session from active map
    try:
        mgr.read(sid, timeout=0.01)
    except KeyError:
        pass
    assert sid not in mgr.active_session_ids()
    mgr.close_all()

    # 2. Live loopback HTTP API tests for malformed JSON, disconnected PTY, and helper timeout
    with tempfile.TemporaryDirectory() as td:
        fake_repo = Path(td)
        (fake_repo / "linux" / "mint").mkdir(parents=True)
        (fake_repo / "linux" / "installer").mkdir(parents=True)
        # Copy real bridge script into fake repo structure to test helper error/timeout cleanly
        shutil.copy2(BRIDGE_PATH, fake_repo / "linux" / "mint" / "nexus-system-bridge.py")
        # Slow security CLI (triggers timeout) & malformed gaming CLI (triggers 502)
        make_stub(fake_repo / "linux" / "mint", "nexus-security-cli.sh", "sleep 2")
        make_stub(fake_repo / "linux" / "mint", "nexus-gaming-cli.sh", "printf 'not-json'")
        make_stub(fake_repo / "linux" / "installer", "nexus-install-preflight.sh", "exit 1")

        # Run bridge subprocess with shortened timeout by invoking helper directly via python -c
        code = """
import sys
sys.path.insert(0, %r)
import importlib.util
spec = importlib.util.spec_from_file_location("b", %r)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
# Patch subprocess timeout via wrapper for fast test
orig_run = mod.subprocess.run
def fast_run(cmd, **kw):
    if "timeout" in kw and kw["timeout"] >= 5.0:
        kw["timeout"] = 0.25
    return orig_run(cmd, **kw)
mod.subprocess.run = fast_run
mod.serve_loopback(0)
""" % (str(fake_repo / "linux" / "mint"), str(fake_repo / "linux" / "mint" / "nexus-system-bridge.py"))

        proc = subprocess.Popen(
            [sys.executable, "-c", code],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            ready = json.loads(proc.stdout.readline())
            base_url = ready["url"]
            token = ready["token"]

            def raw_req(path: str, data: bytes | None = None, method: str = "GET") -> tuple[int, dict]:
                req = urllib.request.Request(
                    f"{base_url}{path}",
                    data=data,
                    headers={"X-Nexus-Token": token, "Content-Type": "application/json"},
                    method=method,
                )
                try:
                    with urllib.request.urlopen(req, timeout=4) as resp:
                        return resp.status, json.loads(resp.read().decode("utf-8"))
                except urllib.error.HTTPError as err:
                    return err.code, json.loads(err.read().decode("utf-8"))

            # Malformed JSON -> 400
            st, body = raw_req("/api/terminal/open", b"{bad-json", "POST")
            assert st == 400 and "error" in body

            # Invalid write on unknown session -> 404
            st, body = raw_req("/api/terminal/write", json.dumps({"sessionId": "missing", "data": "x\n"}).encode(), "POST")
            assert st == 404

            # Open + close -> write/resize/interrupt return 404 cleanly
            st, opened = raw_req("/api/terminal/open", b"{}", "POST")
            assert st == 200
            sid2 = opened["sessionId"]
            st, _ = raw_req("/api/terminal/close", json.dumps({"sessionId": sid2}).encode(), "POST")
            assert st == 200
            for ep, payload in (
                ("/api/terminal/write", {"sessionId": sid2, "data": "ls\n"}),
                ("/api/terminal/resize", {"sessionId": sid2, "cols": 80, "rows": 24}),
                ("/api/terminal/interrupt", {"sessionId": sid2}),
            ):
                st, _ = raw_req(ep, json.dumps(payload).encode(), "POST")
                assert st == 404, f"Expected 404 on closed session {ep}, got {st}"

            # Helper timeout -> 504
            st, body = raw_req("/api/security/status")
            assert st == 504, f"Expected 504 on timeout, got {st}: {body}"

            # Helper malformed JSON -> 502
            st, body = raw_req("/api/gaming/status")
            assert st == 502, f"Expected 502 on malformed JSON, got {st}: {body}"

            # Helper non-zero exit -> 502
            st, body = raw_req("/api/installer/preflight")
            assert st == 502, f"Expected 502 on helper failure, got {st}: {body}"
        finally:
            proc.terminate()
            proc.wait(timeout=5)
    print("PASS PTY disconnect/reap, malformed JSON, and helper timeout/error HTTP handling")


def test_store_cli_boundaries() -> None:
    with tempfile.TemporaryDirectory() as td:
        bin_dir = Path(td)
        # Stub minimal bash/core tools + apt-get WITHOUT pkexec
        for tool in ("bash", "cat", "grep", "head", "printf", "rm", "env"):
            found = shutil.which(tool)
            if found:
                os.symlink(found, bin_dir / tool)
        make_stub(bin_dir, "apt-get", "exit 0")
        make_stub(bin_dir, "apt-cache", "exit 0")

        env = {"PATH": str(bin_dir), "HOME": td}
        # sources must report pkexec=false when pkexec is absent
        res = subprocess.run(["bash", str(STORE_CLI), "sources"], env=env, capture_output=True, text=True, check=True)
        src = json.loads(res.stdout)
        assert src["apt"] is True and src["pkexec"] is False and src["flatpak"] is False

        # install without pkexec must refuse cleanly
        fail_install = subprocess.run(["bash", str(STORE_CLI), "install", "apt", "gimp"], env=env, capture_output=True, text=True)
        assert fail_install.returncode != 0 and "pkexec" in fail_install.stderr

        # Protected Lite / LXQt packages must be refused even with --dry-run
        for pkg in ("openbox", "lxqt-session", "network-manager", "lightdm", "pcmanfm-qt", "systemd", "ufw"):
            prot = subprocess.run(["bash", str(STORE_CLI), "--dry-run", "remove", "apt", pkg], capture_output=True, text=True)
            assert prot.returncode != 0 and "Refusing to remove protected" in prot.stderr, f"Expected protection for {pkg}"

        # Invalid package IDs & blank search must be rejected
        for bad_args in (
            ["--dry-run", "install", "apt", "-rf"],
            ["--dry-run", "install", "flatpak", "nodot"],
            ["search", "   "],
        ):
            bad = subprocess.run(["bash", str(STORE_CLI), *bad_args], capture_output=True, text=True)
            assert bad.returncode == 2, f"Expected exit 2 for {bad_args}, got {bad.returncode}"

        # Failed pkexec / apt-get operation surfaces failure
        make_stub(bin_dir, "pkexec", "echo 'Authorization failed' >&2; exit 126")
        fail_pk = subprocess.run(["bash", str(STORE_CLI), "install", "apt", "gimp"], env=env, capture_output=True, text=True)
        assert fail_pk.returncode == 126 and "Authorization failed" in fail_pk.stderr
    print("PASS NEXUS Store CLI authorization, protected packages, invalid IDs, and failed-op tests")


def test_gaming_and_security_cli_boundaries() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        home_dir = tmp / "home"
        steamapps = home_dir / ".local" / "share" / "Steam" / "steamapps"
        steamapps.mkdir(parents=True)
        (steamapps / "appmanifest_620.acf").write_text('"appid" "620"\n"name" "Portal 2"\n', encoding="utf-8")
        (steamapps / "appmanifest_1493710.acf").write_text('"appid" "1493710"\n"name" "Proton Experimental"\n', encoding="utf-8")
        lutris_fp = home_dir / ".local" / "share" / "flatpak" / "app" / "net.lutris.Lutris"
        lutris_fp.mkdir(parents=True)

        env = dict(os.environ, HOME=str(home_dir), XDG_CONFIG_HOME=str(home_dir / ".config"))
        res = subprocess.run(["bash", str(GAMING_CLI), "status"], env=env, capture_output=True, text=True, check=True)
        st = json.loads(res.stdout)
        assert st["steam"]["installed"] is True
        assert any(g["appid"] == "620" and g["name"] == "Portal 2" for g in st["steam"]["installed_games"])
        assert "Proton Experimental" in st["steam"]["proton_versions"]
        assert st["launchers"]["lutris"]["installed"] is True
        assert st["launchers"]["heroic"]["installed"] is False

        # Gaming mode state persistence in isolated XDG_CONFIG_HOME
        subprocess.run(["bash", str(GAMING_CLI), "gaming-mode", "enable"], env=env, capture_output=True, text=True, check=True)
        gm = subprocess.run(["bash", str(GAMING_CLI), "gaming-mode", "status"], env=env, capture_output=True, text=True, check=True)
        assert "gaming_mode=enabled" in gm.stdout
        subprocess.run(["bash", str(GAMING_CLI), "gaming-mode", "disable"], env=env, capture_output=True, text=True, check=True)
        gm2 = subprocess.run(["bash", str(GAMING_CLI), "gaming-mode", "status"], env=env, capture_output=True, text=True, check=True)
        assert "gaming_mode=disabled" in gm2.stdout

        # Missing steam binary refuses launch clearly
        minimal_env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(home_dir)}
        # Use restricted PATH without steam
        if not shutil.which("steam"):
            launch_fail = subprocess.run(["bash", str(GAMING_CLI), "steam", "launch"], env=env, capture_output=True, text=True)
            assert launch_fail.returncode != 0 and "Steam is not installed" in launch_fail.stderr

        # Security CLI refuses firewall enable cleanly when ufw/pkexec are absent
        for tool in ("bash", "python3", "grep", "id", "readlink", "dirname"):
            found = shutil.which(tool)
            if found:
                os.symlink(found, bin_dir / tool)
        sec_env = {"PATH": str(bin_dir), "HOME": str(home_dir)}
        sec_fail = subprocess.run(["bash", str(SECURITY_CLI), "firewall", "enable"], env=sec_env, capture_output=True, text=True)
        assert sec_fail.returncode != 0 and "ufw" in sec_fail.stderr.lower()

        # Security Audit flags test-agent contamination when present in a non-root dir
        bad_root = tmp / "contaminated-root"
        (bad_root / "etc" / "systemd" / "system").mkdir(parents=True)
        (bad_root / "etc" / "systemd" / "system" / "nexus-test-agent.service").write_text("[Unit]\n", encoding="utf-8")
        audit_fail = subprocess.run(["bash", str(AUDIT_CLI), "--root", str(bad_root), "--strict"], capture_output=True, text=True)
        assert audit_fail.returncode != 0
    print("PASS Gaming Hub (Steam/Proton/Lutris/Heroic) & Security CLI boundary tests")


def test_phase15_four_edition_service_parity(bridge) -> None:
    # 1. Systemd user service unit enforces non-root and uses shared bridge binary
    unit_path = REPO_ROOT / "linux" / "mint" / "nexus-system-bridge.service"
    unit_text = unit_path.read_text(encoding="utf-8")
    assert "ConditionUser=!root" in unit_text
    assert "ExecStart=/usr/local/bin/nexus-system-bridge --serve" in unit_text
    assert "0.0.0.0" not in unit_text

    # 2. All three provisioners (Cinnamon/Xfce, Lite Openbox, Lite LXQt) stage the complete native service stack
    provisioners = [
        REPO_ROOT / "linux" / "mint" / "provision-nexus-guest.sh",
        REPO_ROOT / "linux" / "lite" / "provision-nexus-lite.sh",
        REPO_ROOT / "linux" / "lite" / "scripts" / "provision-nexus-lite-lxqt.sh",
    ]
    required_binaries = (
        "/usr/local/bin/nexus-system-bridge",
        "/usr/local/bin/nexus-store-cli",
        "/usr/local/bin/nexus-security-cli",
        "/usr/local/bin/nexus-gaming-cli",
        "/usr/local/bin/nexus-control-centre",
        "/usr/local/bin/nexus-wallpaper",
        "/usr/local/bin/nexus-firstboot",
        "/usr/local/bin/nexus-launch-app",
        "/usr/local/share/nexus-os/wallpapers.json",
        "/etc/systemd/user/nexus-system-bridge.service",
        "/etc/systemd/user/default.target.wants/nexus-system-bridge.service",
    )
    for prov in provisioners:
        out = subprocess.run(["bash", str(prov), "--dry-run"], capture_output=True, text=True, check=True).stdout
        for target in required_binaries:
            assert target in out, f"{prov.name} dry-run missing {target}"
        for desktop in sorted((REPO_ROOT / "linux" / "branding" / "applications").glob("*.desktop")):
            assert desktop.name in out, f"{prov.name} dry-run missing desktop entry {desktop.name}"

    # Verify Lite manifests keep gaming & heavy browsers strictly optional (never auto-installed)
    for manifest in (
        REPO_ROOT / "linux" / "lite" / "lite-packages.list",
        REPO_ROOT / "linux" / "lite" / "manifests" / "lite-openbox-packages.list",
        REPO_ROOT / "linux" / "lite" / "manifests" / "lite-lxqt-packages.list",
    ):
        text = manifest.read_text(encoding="utf-8")
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("optional:"):
                continue
            pkg = line.split(":", 1)[1].strip()
            assert pkg not in ("steam", "steam-installer", "gamemode", "mangohud", "lutris", "firefox", "cinnamon"), (
                f"Lite manifest {manifest.name} must not auto-install {pkg}"
            )

    # 3. Runtime file mode (0600), loopback-only binding, Origin validation, & SIGTERM cleanup
    with tempfile.TemporaryDirectory() as td:
        rt_file = Path(td) / "nexus-os" / "bridge.json"
        proc = subprocess.Popen(
            [sys.executable, str(BRIDGE_PATH), "--serve", "--port", "0", "--runtime-file", str(rt_file)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            ready = json.loads(proc.stdout.readline())
            assert ready["url"].startswith("http://127.0.0.1:")
            assert rt_file.is_file()
            assert stat.S_IMODE(rt_file.stat().st_mode) == 0o600
            assert stat.S_IMODE(rt_file.parent.stat().st_mode) == 0o700
            rt_data = json.loads(rt_file.read_text(encoding="utf-8"))
            assert rt_data["url"] == ready["url"] and rt_data["token"] == ready["token"]

            # Same-origin loopback request with valid token succeeds
            req_ok = urllib.request.Request(
                f"{ready['url']}/api/tools",
                headers={"X-Nexus-Token": ready["token"], "Origin": ready["url"]},
            )
            with urllib.request.urlopen(req_ok, timeout=3) as resp:
                assert resp.status == 200

            # Cross-origin request is rejected even with valid token
            req_evil = urllib.request.Request(
                f"{ready['url']}/api/tools",
                headers={"X-Nexus-Token": ready["token"], "Origin": "http://evil.example"},
            )
            try:
                urllib.request.urlopen(req_evil, timeout=3)
                raise AssertionError("Expected cross-origin request to be rejected")
            except urllib.error.HTTPError as err:
                assert err.code == 401
        finally:
            proc.terminate()
            proc.wait(timeout=5)
        assert not rt_file.exists(), "Bridge must remove runtime token file on SIGTERM shutdown"

    # 4. Edition-aware personalisation helper selection (all 4 editions receive theme/accent/wallpaper/workspaces)
    for ed, expected_script in (
        ("cinnamon", "apply-nexus-cinnamon.sh"),
        ("xfce", "apply-nexus-xfce.sh"),
        ("lite", "apply-nexus-lite.sh"),
        ("lite-lxqt", "apply-nexus-lite-lxqt.sh"),
    ):
        cmd_str = " ".join(bridge.resolve_personalisation_cmd({
            "edition": ed,
            "dryRun": True,
            "theme": "midnight",
            "accent": "#66a3ff",
            "appearance": "dark",
            "wallpaperUrl": "https://images.unsplash.com/photo-1519681393784-d120267933ba",
            "workspaces": 4,
        }))
        assert expected_script in cmd_str, f"Expected {expected_script} in {cmd_str}"
        assert "--theme midnight" in cmd_str and "--accent #66a3ff" in cmd_str and "--workspaces 4" in cmd_str

    # 4b. Control Centre & Wallpaper CLI boundary checks
    cc_res = subprocess.run(
        ["bash", str(REPO_ROOT / "linux" / "mint" / "nexus-control-centre-cli.sh"), "status", "--json"],
        capture_output=True, text=True, check=True,
    )
    cc_json = json.loads(cc_res.stdout)
    assert "edition" in cc_json and "network" in cc_json and "bluetooth" in cc_json and "sound" in cc_json
    cc_bad = subprocess.run(
        ["bash", str(REPO_ROOT / "linux" / "mint" / "nexus-control-centre-cli.sh"), "action", "--type", "invalid"],
        capture_output=True, text=True,
    )
    assert cc_bad.returncode == 2
    wp_res = subprocess.run(
        ["bash", str(REPO_ROOT / "linux" / "mint" / "nexus-wallpaper-cli.sh"), "apply", "--dry-run", "--id", "alpine"],
        capture_output=True, text=True, check=True,
    )
    assert "images.unsplash.com" in wp_res.stdout
    wp_bad = subprocess.run(
        ["bash", str(REPO_ROOT / "linux" / "mint" / "nexus-wallpaper-cli.sh"), "apply", "--url", "http://insecure.example/a.jpg"],
        capture_output=True, text=True,
    )
    assert wp_bad.returncode == 2

    # 5. Mocked 4-edition desktop utility detection & Gaming Hub full tool detection
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        home_dir = tmp / "home"
        (home_dir / ".local" / "share" / "flatpak" / "app" / "com.valvesoftware.Steam").mkdir(parents=True)
        (home_dir / ".local" / "share" / "flatpak" / "app" / "net.lutris.Lutris").mkdir(parents=True)
        (home_dir / ".local" / "share" / "flatpak" / "app" / "com.heroicgameslauncher.hgl").mkdir(parents=True)

        # Full gaming mock: vulkaninfo, gamemoded, mangohud, apt-get, flatpak, pkexec
        gbin = tmp / "gaming-bin"
        gbin.mkdir()
        for tool in ("bash", "python3", "grep", "id", "readlink", "dirname"):
            found = shutil.which(tool)
            if found:
                os.symlink(found, gbin / tool)
        make_stub(gbin, "vulkaninfo", "echo 'Vulkan Instance Version: 1.3.275'")
        make_stub(gbin, "gamemoded", "exit 0")
        make_stub(gbin, "mangohud", "exit 0")
        make_stub(gbin, "apt-get", "exit 0")
        make_stub(gbin, "flatpak", "exit 0")
        make_stub(gbin, "pkexec", "exit 0")
        genv = {"PATH": str(gbin), "HOME": str(home_dir), "XDG_CONFIG_HOME": str(home_dir / ".config")}
        gres = subprocess.run(["bash", str(GAMING_CLI), "status"], env=genv, capture_output=True, text=True, check=True)
        gst = json.loads(gres.stdout)
        assert gst["steam"]["installed"] is True and gst["steam"]["flatpak"] is True
        assert gst["graphics"]["vulkan"] == "available"
        assert gst["performance"]["gamemode_installed"] is True
        assert gst["performance"]["mangohud_installed"] is True
        assert gst["launchers"]["lutris"]["installed"] is True
        assert gst["launchers"]["heroic"]["installed"] is True
        assert gst["capabilities"]["apt_available"] is True
        assert gst["capabilities"]["flatpak_available"] is True
        assert gst["capabilities"]["pkexec_available"] is True
        assert gst["guidance"] == []

        # Edition tool matrix across mocked Cinnamon / Xfce / Lite Openbox / Lite LXQt bins
        edition_bins = {
            "cinnamon": ["nemo", "gnome-terminal", "gnome-system-monitor", "cinnamon-settings", "mintinstall", "firefox"],
            "xfce": ["thunar", "xfce4-terminal", "xfce4-taskmanager", "xfce4-display-settings", "pavucontrol", "nm-connection-editor", "blueman-manager", "xfce4-power-manager-settings", "gufw"],
            "lite": ["pcmanfm", "lxterminal", "lxtask", "nm-connection-editor", "arandr"],
            "lite-lxqt": ["pcmanfm-qt", "qterminal", "qps", "lxqt-config-monitor", "pavucontrol-qt", "nm-connection-editor", "lxqt-config-power"],
        }
        orig_path = os.environ.get("PATH", "")
        try:
            for ed, tools_list in edition_bins.items():
                ed_dir = tmp / f"bin-{ed}"
                ed_dir.mkdir()
                for t in tools_list:
                    make_stub(ed_dir, t, "exit 0")
                os.environ["PATH"] = str(ed_dir)
                detected = bridge.list_available_tools()
                assert detected["files"]["available"] is True, f"{ed} missing files"
                assert detected["terminal"]["available"] is True, f"{ed} missing terminal"
                assert detected["monitor"]["available"] is True, f"{ed} missing monitor"
                assert detected["display"]["available"] is True, f"{ed} missing display"
                if ed != "lite":
                    assert detected["sound"]["available"] is True, f"{ed} missing sound"
                else:
                    assert detected["sound"]["available"] is False
                    miss = bridge.launch_allowlisted_tool("sound")
                    assert miss["ok"] is False and "pavucontrol" in miss["message"]
        finally:
            os.environ["PATH"] = orig_path

    # 6. First-boot dry-run works across Lite LXQt & Lite Openbox desktops
    for desktop_val in ("LXQt", "Openbox", "XFCE", "X-Cinnamon"):
        fb_env = dict(os.environ, XDG_CURRENT_DESKTOP=desktop_val)
        fb = subprocess.run(
            ["bash", str(REPO_ROOT / "linux" / "mint" / "nexus-firstboot.sh"), "--dry-run", "--non-interactive"],
            env=fb_env,
            capture_output=True,
            text=True,
            check=True,
        )
        assert "NEXUS First-Boot:" in fb.stdout

    # 7. _resolve_display_env recovers WAYLAND_DISPLAY from user runtime socket when systemd --user starts early
    import socket as _sock
    with tempfile.TemporaryDirectory() as rt_tmp:
        rt = Path(rt_tmp)
        wsock = rt / "wayland-0"
        srv = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            srv.bind(str(wsock))
            saved_env = {k: os.environ.get(k) for k in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "PATH")}
            try:
                os.environ.pop("DISPLAY", None)
                os.environ.pop("WAYLAND_DISPLAY", None)
                os.environ["XDG_RUNTIME_DIR"] = str(rt)
                os.environ["PATH"] = str(rt)  # hide systemctl so socket fallback is exercised cleanly
                resolved = bridge._resolve_display_env()
                assert resolved is not None and resolved.get("WAYLAND_DISPLAY") == "wayland-0", resolved
            finally:
                for k, v in saved_env.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
        finally:
            srv.close()

    # 8. Bridge compat status schema matches nexus-compat-cli output ("ecosystems") and TerminalSessionManager handles empty LANG
    compat_res = subprocess.run(
        ["bash", str(REPO_ROOT / "linux" / "mint" / "nexus-compat-cli.sh"), "status"],
        capture_output=True,
        text=True,
        check=True,
    )
    compat_payload = json.loads(compat_res.stdout)
    assert isinstance(compat_payload.get("ecosystems"), dict), compat_payload

    bridge_src = BRIDGE_PATH.read_text(encoding="utf-8")
    assert 'os.environ.get("LANG") or "C.UTF-8"' in bridge_src
    assert bridge_src.count("gui_env = _resolve_display_env() or dict(os.environ)") >= 4

    print("PASS Phase 15 4-edition bridge packaging, systemd unit, runtime token, Gaming Hub, and tool parity tests")



def test_root_disk_encryption_detection() -> None:
    security_source = SECURITY_CLI.read_text(encoding="utf-8")
    fn_start = security_source.index("detect_disk_encryption() {")
    fn_end = security_source.index("detect_unattended_upgrades()", fn_start)
    detector = security_source[fn_start:fn_end]
    script = detector + chr(10) + "detect_disk_encryption" + chr(10)

    with tempfile.TemporaryDirectory() as td:
        bin_dir = Path(td)
        make_stub(bin_dir, "findmnt", 'echo "${NEXUS_TEST_ROOT_SOURCE:-/dev/mapper/nexus_crypt}"')
        make_stub(bin_dir, "lsblk", 'echo "$NEXUS_TEST_LSBLK_TYPES"')
        env = dict(os.environ)
        env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

        def detect(source: str, types: str) -> str:
            env["NEXUS_TEST_ROOT_SOURCE"] = source
            env["NEXUS_TEST_LSBLK_TYPES"] = types
            res = subprocess.run(
                ["bash", "-c", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            )
            return res.stdout.strip()

        encrypted_chain = chr(10).join(("crypt", "part", "disk"))
        plain_chain = chr(10).join(("part", "disk"))
        assert detect("/dev/mapper/nexus_crypt", encrypted_chain) == "enabled"
        # A separate encrypted drive must not make an unencrypted root appear protected.
        assert detect("/dev/vda2", plain_chain) == "disabled"
        # Container/overlay roots cannot be qualified as encrypted or unencrypted.
        assert detect("overlay", encrypted_chain) == "unavailable"
    print("PASS disk-encryption status follows the active root device ancestry")

def test_phase28_2_bridge_hw_cc_and_wallpaper_fixes() -> None:
    # 1. Verify hardware inventory & diagnostics schemas match nexus-guest-test.py hw_ok predicate
    hw_inv = json.loads(
        subprocess.run(
            ["bash", str(REPO_ROOT / "linux" / "hardware" / "nexus-hw-inventory.sh"), "--json"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    hw_diag = json.loads(
        subprocess.run(
            ["bash", str(REPO_ROOT / "linux" / "hardware" / "nexus-hw-diagnostics.sh"), "--json"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert hw_inv.get("privacy_redacted") is True, "nexus-hw-inventory must emit privacy_redacted=True"
    assert (hw_diag.get("privacy_audit") or {}).get("passed") is True, "nexus-hw-diagnostics must emit privacy_audit.passed=True"
    guest_test_src = (REPO_ROOT / "linux" / "test" / "nexus-guest-test.py").read_text(encoding="utf-8")
    assert 'r_hw1.get("privacy_redacted") is True' in guest_test_src
    assert '(r_hw2.get("privacy_audit") or {}).get("passed") is True' in guest_test_src

    # 2. Verify control-centre-cli runs security_cli + gaming_cli concurrently and skips redundant apt-get fallback
    cc_src = (REPO_ROOT / "linux" / "mint" / "nexus-control-centre-cli.sh").read_text(encoding="utf-8")
    assert "ThreadPoolExecutor" in cc_src, "nexus-control-centre-cli.sh must parallelize slow status probes"
    assert "if upgradable_count is None and apt_avail and not sec_data:" in cc_src

    # 3. Verify bridge forwards resolved GUI/DBus environment to mutating/polkit/control-centre endpoints
    bridge_src = BRIDGE_PATH.read_text(encoding="utf-8")
    assert bridge_src.count("gui_env = _resolve_display_env() or dict(os.environ)") >= 10
    assert 'self._run_cli_json(cmd, timeout=25.0, env=gui_env)' in bridge_src

    # 4. Verify nexus-wallpaper-cli.sh safely JSON-encodes paths containing quotes or spaces
    with tempfile.TemporaryDirectory() as wp_tmp:
        img_path = Path(wp_tmp) / 'wall "test" & special.png'
        img_path.write_bytes(b"\x89PNG\r\n\x1a\n")
        wp_env = dict(os.environ)
        wp_env["XDG_CONFIG_HOME"] = wp_tmp
        wp_env.pop("DISPLAY", None)
        wp_res = subprocess.run(
            ["bash", str(REPO_ROOT / "linux" / "mint" / "nexus-wallpaper-cli.sh"), "apply", "--edition", "lite", "--file", str(img_path)],
            env=wp_env,
            capture_output=True,
            text=True,
            check=True,
        )
        wp_payload = json.loads(wp_res.stdout)
        assert wp_payload["ok"] is True
        assert wp_payload["path"] == str(img_path)

    print("PASS Phase 28.2 bridge GUI env, hardware privacy predicate, Control Centre concurrency, and wallpaper JSON tests")


def test_phase28_4_security_and_apt_resilience(bridge) -> None:
    # 1. Verify wallpaper CLI rejects non-image local files and remote SVG/oversized responses
    with tempfile.TemporaryDirectory() as wp_tmp:
        fake_img = Path(wp_tmp) / "not-an-image.png"
        fake_img.write_text("not really a png file\n", encoding="utf-8")
        wp_env = dict(os.environ)
        wp_env["XDG_CONFIG_HOME"] = wp_tmp
        wp_env.pop("DISPLAY", None)
        bad_res = subprocess.run(
            ["bash", str(REPO_ROOT / "linux" / "mint" / "nexus-wallpaper-cli.sh"), "apply", "--edition", "lite", "--file", str(fake_img)],
            env=wp_env,
            capture_output=True,
            text=True,
        )
        assert bad_res.returncode != 0, "nexus-wallpaper-cli.sh must reject non-image --file payloads"

    wp_cli_src = (REPO_ROOT / "linux" / "mint" / "nexus-wallpaper-cli.sh").read_text(encoding="utf-8")
    assert "--max-filesize 16777216" in wp_cli_src
    assert "--max-redirs 3" in wp_cli_src

    # 2. Verify SafeHomeFilesManager refuses removing ~/.config, ~/.local, and ~/.local/share
    with tempfile.TemporaryDirectory() as home_tmp:
        home_p = Path(home_tmp)
        (home_p / ".config" / "nexus-os").mkdir(parents=True)
        (home_p / ".local" / "share").mkdir(parents=True)
        mgr = bridge.SafeHomeFilesManager(home_root=home_p)
        for protected in (".config", ".config/nexus-os", ".local", ".local/share"):
            try:
                mgr.remove(protected)
            except PermissionError:
                pass
            else:
                raise AssertionError(f"SafeHomeFilesManager.remove must block deleting {protected}")

    # 3. Verify write_quantum_notes creates private 0o700 dir and 0o600 file
    with tempfile.TemporaryDirectory() as data_tmp:
        data_p = Path(data_tmp) / "data"
        res = bridge.write_quantum_notes([{"title": "test", "body": "secret"}], data_home=data_p)
        notes_file = Path(res["path"])
        assert (notes_file.parent.stat().st_mode & 0o777) == 0o700
        assert (notes_file.stat().st_mode & 0o777) == 0o600

    # 4. Verify BridgeHandler._authorized checks Host header against loopback port
    bridge_src = BRIDGE_PATH.read_text(encoding="utf-8")
    assert 'host = (self.headers.get("Host") or "").strip().lower()' in bridge_src

    # 5. Verify APT retry & IPv4 resilience across provisioners and CI workflow
    for rel in (
        "linux/mint/provision-nexus-guest.sh",
        "linux/lite/provision-nexus-lite.sh",
        "linux/lite/scripts/provision-nexus-lite-lxqt.sh",
    ):
        txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "apt_retry()" in txt, f"{rel} missing apt_retry helper"
        assert "Acquire::ForceIPv4=true" in txt, f"{rel} missing Acquire::ForceIPv4=true"
        assert "Acquire::Retries=5" in txt, f"{rel} missing Acquire::Retries=5"

    wf_txt = (REPO_ROOT / ".github" / "workflows" / "iso-and-qemu-validation.yml").read_text(encoding="utf-8")
    assert "Acquire::ForceIPv4=true" in wf_txt and "Acquire::Retries=5" in wf_txt
    print("PASS Phase 28.4 wallpaper validation, SafeHomeFilesManager, private notes perms, Host check, and APT resilience")


def test_phase28_5_compat_store_cc_and_zombie_reaping(bridge) -> None:
    # 1. Store CLI --json emits structured JSON when refusing protected packages
    res_store = subprocess.run(["bash", str(STORE_CLI), "--json", "remove", "apt", "systemd"], capture_output=True, text=True, check=False)
    assert res_store.returncode == 1, res_store
    store_json = json.loads(res_store.stdout)
    assert store_json["ok"] is False and store_json["errorKind"] == "protected_package", store_json

    # 2. Control Centre CLI emits valid JSON even when action type contains quotes
    cc_cli = REPO_ROOT / "linux" / "mint" / "nexus-control-centre-cli.sh"
    res_cc = subprocess.run(["bash", str(cc_cli), "action", "--type", 'bad"action'], capture_output=True, text=True, check=False)
    assert res_cc.returncode == 2, res_cc
    cc_json = json.loads(res_cc.stdout)
    assert cc_json["ok"] is False and 'bad"action' in cc_json["message"], cc_json

    # 3. Compat CLI --dry-run validates +x AppImage and safely JSON-encodes special filenames
    compat_cli = REPO_ROOT / "linux" / "mint" / "nexus-compat-cli.sh"
    with tempfile.TemporaryDirectory() as tmp:
        home_p = Path(tmp)
        appimg = home_p / 'my "app".appimage'
        appimg.write_bytes(b"\x7fELF" + b"\x00" * 60)
        os.chmod(appimg, 0o644)
        res_noexec = subprocess.run(["bash", str(compat_cli), "--confirm", "--dry-run", "launch", str(appimg)], capture_output=True, text=True, check=False)
        assert res_noexec.returncode == 2, res_noexec

        os.chmod(appimg, 0o755)
        res_exec = subprocess.run(["bash", str(compat_cli), "--confirm", "--dry-run", "launch", str(appimg)], capture_output=True, text=True, check=False)
        assert res_exec.returncode == 0, res_exec
        dry_json = json.loads(res_exec.stdout)
        assert dry_json["ok"] is True and dry_json["runtime"] == "appimage", dry_json

        # 4. _spawn_detached reaps completed child processes cleanly
        proc = bridge._spawn_detached([sys.executable, "-c", "pass"])
        assert proc.wait(timeout=3.0) == 0

        # 5. Live Bridge /api/compat/launch rejects non-executable AppImage & unsupported format with 400
        bad_img = home_p / "notexec.appimage"
        bad_img.write_bytes(b"\x7fELF" + b"\x00" * 60)
        os.chmod(bad_img, 0o644)
        txt_file = home_p / "readme.txt"
        txt_file.write_text("hello", encoding="utf-8")
        rt_file = home_p / "bridge.json"
        srv = subprocess.Popen(
            [sys.executable, str(BRIDGE_PATH), "--serve", "--port", "0", "--runtime-file", str(rt_file)],
            env={**os.environ, "HOME": str(home_p), "XDG_DATA_HOME": str(home_p / ".local" / "share")},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            info = None
            for _ in range(50):
                if rt_file.is_file():
                    info = json.loads(rt_file.read_text(encoding="utf-8"))
                    break
                time.sleep(0.1)
            assert info and info.get("url") and info.get("token")
            for p_arg in ("notexec.appimage", "readme.txt"):
                req = urllib.request.Request(
                    f"{info['url']}/api/compat/launch",
                    data=json.dumps({"path": p_arg, "confirm": True}).encode("utf-8"),
                    headers={"X-Nexus-Token": info["token"], "Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    urllib.request.urlopen(req, timeout=5.0)
                    raise AssertionError(f"Expected HTTP 400 for {p_arg}")
                except urllib.error.HTTPError as err:
                    assert err.code == 400, f"Unexpected status {err.code} for {p_arg}"

            # Verify USB scan endpoint and ISO checksum home-jail enforcement
            usb_req = urllib.request.Request(f"{info['url']}/api/installer/usb-devices", headers={"X-Nexus-Token": info["token"]})
            with urllib.request.urlopen(usb_req, timeout=5.0) as resp:
                usb_data = json.loads(resp.read().decode("utf-8"))
                assert "removable_devices" in usb_data, usb_data

            iso_req = urllib.request.Request(
                f"{info['url']}/api/installer/verify-iso?path=readme.txt",
                headers={"X-Nexus-Token": info["token"]},
            )
            with urllib.request.urlopen(iso_req, timeout=5.0) as resp:
                iso_data = json.loads(resp.read().decode("utf-8"))
                assert iso_data.get("verified") is True and len(iso_data.get("sha256", "")) == 64, iso_data

            esc_req = urllib.request.Request(
                f"{info['url']}/api/installer/verify-iso?path=/etc/passwd",
                headers={"X-Nexus-Token": info["token"]},
            )
            try:
                urllib.request.urlopen(esc_req, timeout=5.0)
                raise AssertionError("Expected HTTP 403 for /etc/passwd verify-iso escape")
            except urllib.error.HTTPError as err:
                assert err.code == 403, f"Expected 403, got {err.code}"

            # Verify Chromebook hardware readiness endpoint & flash-usb safety guards
            cb_req = urllib.request.Request(f"{info['url']}/api/hardware/chromebook", headers={"X-Nexus-Token": info["token"]})
            with urllib.request.urlopen(cb_req, timeout=5.0) as resp:
                cb_data = json.loads(resp.read().decode("utf-8"))
                assert "emmc_and_storage" in cb_data and "sof_audio" in cb_data, cb_data

            for bad_payload, exp_code in (
                ({"path": "readme.txt", "device": "/dev/sdb", "confirm": False}, 400),
                ({"path": "readme.txt", "device": "/dev/sda1", "confirm": True}, 400),
                ({"path": "/etc/passwd", "device": "/dev/sdb", "confirm": True}, 403),
            ):
                freq = urllib.request.Request(
                    f"{info['url']}/api/installer/flash-usb",
                    data=json.dumps(bad_payload).encode("utf-8"),
                    headers={"X-Nexus-Token": info["token"], "Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    urllib.request.urlopen(freq, timeout=5.0)
                    raise AssertionError(f"Expected HTTP {exp_code} for {bad_payload}")
                except urllib.error.HTTPError as err:
                    assert err.code == exp_code, f"Expected {exp_code}, got {err.code}"
        finally:
            srv.terminate()
            srv.wait(timeout=5.0)

    print("PASS Phase 28.5 Store/Control-Centre/Compat JSON safety, launch preflight, and zombie reaping")


def test_phase29_cross_edition_efficiency_and_app_parity() -> None:
    # 1. Standard Cinnamon & XFCE package manifests include zram-tools for 2 GiB+ RAM efficiency
    for pkg_file in ("cinnamon-packages.list", "mint-packages.list"):
        text = (REPO_ROOT / "linux" / "config" / pkg_file).read_text(encoding="utf-8")
        assert "core:zram-tools" in text, f"{pkg_file} missing core:zram-tools"

    # 2. All 4 edition provisioners configure zramswap (zstd) and fwupd 512M/VM protection
    for prov_rel in (
        "linux/mint/provision-nexus-guest.sh",
        "linux/lite/provision-nexus-lite.sh",
        "linux/lite/scripts/provision-nexus-lite-lxqt.sh",
    ):
        prov_txt = (REPO_ROOT / prov_rel).read_text(encoding="utf-8")
        assert "/etc/default/zramswap" in prov_txt and "ALGO=zstd" in prov_txt, prov_rel
        assert "fwupd-refresh.service" in prov_txt and "fwupd.service" in prov_txt, prov_rel
        assert "ConditionMemory=>=1024M" in prov_txt, prov_rel

    # 3. Lite Openbox menu exposes gpicview, Quantum, Performance, and Compatibility entries
    menu_xml = (REPO_ROOT / "linux" / "lite" / "openbox" / "menu.xml").read_text(encoding="utf-8")
    for expected in ("gpicview", "nexus-launch-app quantum", "nexus-launch-app performance", "nexus-launch-app compatibility"):
        assert expected in menu_xml, f"Openbox menu.xml missing {expected}"

    # 4. First-boot interactive script pauses on TTY so desktop menu launch does not flash & close
    fb_sh = (REPO_ROOT / "linux" / "mint" / "nexus-firstboot.sh").read_text(encoding="utf-8")
    assert "Press Enter to close" in fb_sh

    # 5. Launcher uses run_in_terminal_wait for store & handles missing Lite browser cleanly in graphical sessions
    launch_sh = (REPO_ROOT / "linux" / "branding" / "nexus-launch-app.sh").read_text(encoding="utf-8")
    assert 'run_in_terminal_wait "$STORE_CLI" --help' in launch_sh
    assert "notify_missing_browser" in launch_sh

    # 6. All 16 NEXUS .desktop entries have valid Exec= targets inside repo or system launcher
    desktops = sorted((REPO_ROOT / "linux" / "branding" / "applications").glob("nexus-*.desktop"))
    assert len(desktops) == 16, f"Expected 16 .desktop files, got {len(desktops)}"
    for df in desktops:
        txt = df.read_text(encoding="utf-8")
        assert "Exec=" in txt and "Name=" in txt, df.name

    print("PASS Phase 29 cross-edition zram efficiency, Openbox menu parity, and app launcher UX")


def main() -> None:
    bridge = load_bridge_module()
    test_telemetry_missing_and_restricted_permissions(bridge)
    test_tool_launching_boundaries(bridge)
    test_pty_disconnect_exit_and_http_error_handling(bridge)
    test_store_cli_boundaries()
    test_gaming_and_security_cli_boundaries()
    test_root_disk_encryption_detection()
    test_phase15_four_edition_service_parity(bridge)
    test_phase28_2_bridge_hw_cc_and_wallpaper_fixes()
    test_phase28_4_security_and_apt_resilience(bridge)
    test_phase28_5_compat_store_cc_and_zombie_reaping(bridge)
    test_phase29_cross_edition_efficiency_and_app_parity()


if __name__ == "__main__":
    main()
