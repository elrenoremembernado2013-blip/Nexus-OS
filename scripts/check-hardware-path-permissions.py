#!/usr/bin/env python3
"""Regression test for permission-restricted EFI/system files in read-only probes."""

from __future__ import annotations

import re
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = (
    "linux/hardware/nexus-hw-inventory.sh",
    "linux/hardware/nexus-hw-diagnostics.sh",
    "linux/installer/nexus-install-preflight.sh",
    "linux/installer/nexus-recovery.sh",
)


def main() -> None:
    for relative in SCRIPTS:
        source = (ROOT / relative).read_text(encoding="utf-8")
        match = re.search(
            r"(?m)^def safe_is_file\(path\):\n(?P<body>(?:    .*\n)+)",
            source,
        )
        assert match, f"{relative}: safe_is_file helper missing"
        assert "return Path(path).is_file()" in match.group("body"), relative
        assert "except OSError:" in match.group("body"), relative
        namespace = {"Path": Path}
        exec("def safe_is_file(path):\n" + match.group("body"), namespace)
        safe_is_file = namespace["safe_is_file"]

        with mock.patch.object(Path, "is_file", side_effect=PermissionError("restricted EFI mount")):
            assert safe_is_file("/boot/efi/EFI/BOOT/BOOTX64.EFI") is False, relative
        with mock.patch.object(Path, "is_file", return_value=True):
            assert safe_is_file("/tmp/readable-file") is True, relative

    inventory = (ROOT / SCRIPTS[0]).read_text(encoding="utf-8")
    preflight = (ROOT / SCRIPTS[2]).read_text(encoding="utf-8")
    recovery = (ROOT / SCRIPTS[3]).read_text(encoding="utf-8")
    assert "safe_is_file(p)" in inventory and "safe_is_file(p)" in preflight
    assert "Path(p).is_file()" not in inventory + preflight + recovery
    print("PASS hardware inventory, diagnostics, and installer preflight tolerate inaccessible EFI files")


if __name__ == "__main__":
    main()
