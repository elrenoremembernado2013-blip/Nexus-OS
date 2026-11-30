#!/usr/bin/env python3
"""Regression test for preserving the desktop D-Bus session in GUI launches."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import socket
import tempfile
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "linux" / "mint" / "nexus-system-bridge.py"
SPEC = importlib.util.spec_from_file_location("nexus_system_bridge", MODULE_PATH)
assert SPEC and SPEC.loader
bridge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bridge)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="nexus-polkit-env-") as tmp:
        runtime = Path(tmp)
        runtime.chmod(0o700)
        bus = runtime / "bus"
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.bind(str(bus))
            with mock.patch.dict(os.environ, {
                "DISPLAY": ":77",
                "XDG_RUNTIME_DIR": str(runtime),
                "DBUS_SESSION_BUS_ADDRESS": "",
                "WAYLAND_DISPLAY": "",
            }, clear=True):
                resolved = bridge._resolve_display_env()
        finally:
            sock.close()

        assert resolved is not None, "Existing DISPLAY should remain launchable"
        assert resolved.get("DISPLAY") == ":77", resolved
        assert resolved.get("XDG_RUNTIME_DIR") == str(runtime), resolved
        assert resolved.get("DBUS_SESSION_BUS_ADDRESS") == f"unix:path={bus}", resolved

    # The in-guest test agent runs as root. GUI probes must never inherit
    # that root bus when the desktop process does not export its own address.
    guest_path = ROOT / "linux" / "test" / "nexus-guest-test.py"
    guest_spec = importlib.util.spec_from_file_location("nexus_guest_test", guest_path)
    assert guest_spec and guest_spec.loader
    guest = importlib.util.module_from_spec(guest_spec)
    guest_spec.loader.exec_module(guest)
    session = {
        "uid": 1000,
        "user": "nexus",
        "home": "/home/nexus",
        "display": ":77",
        "xauthority": "/home/nexus/.Xauthority",
        "dbus": "",
        "session_env": {},
    }
    with mock.patch.dict(os.environ, {
        "DISPLAY": ":0",
        "XDG_RUNTIME_DIR": "/run/user/0",
        "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/0/bus",
    }, clear=True):
        gui_env = guest.x_env(session)
        assert gui_env["DISPLAY"] == ":77", gui_env
        assert gui_env["XDG_RUNTIME_DIR"] == "/run/user/1000", gui_env
        assert "DBUS_SESSION_BUS_ADDRESS" not in gui_env, gui_env
        user_env = guest.user_systemd_env(session)
        assert user_env["DBUS_SESSION_BUS_ADDRESS"] == "unix:path=/run/user/1000/bus", user_env
        assert user_env["XDG_RUNTIME_DIR"] == "/run/user/1000", user_env

    print("PASS graphical launch environment retains DISPLAY, resolves the per-user D-Bus socket, and never inherits root's bus")


if __name__ == "__main__":
    main()
