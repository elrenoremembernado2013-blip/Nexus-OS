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

    print("PASS graphical launch environment retains DISPLAY and resolves the per-user D-Bus socket")


if __name__ == "__main__":
    main()
