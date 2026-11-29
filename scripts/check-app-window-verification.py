#!/usr/bin/env python3
"""Regression tests for real GUI application-window verification."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "linux" / "test" / "nexus-guest-test.py"
SPEC = importlib.util.spec_from_file_location("nexus_guest_test", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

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

print("PASS QEMU app-window identity, visibility-size threshold, and Qt helper-window rejection")
