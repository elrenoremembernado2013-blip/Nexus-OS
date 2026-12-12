#!/usr/bin/env bash
# NEXUS OS Chromebook & 2-in-1 (x360) Hardware Readiness & Keymap Helper.
# Read-only diagnostics by default; keymap changes are reversible and require --confirm.
set -euo pipefail

MODE="status"
FORMAT="json"
DRY_RUN=false
CONFIRM=false

STATE_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/nexus-os"
STATE_FILE="$STATE_DIR/chromebook-keymap.state"

usage() {
  cat <<'USAGE'
Usage: nexus-chromebook-setup [MODE] [OPTIONS]

Inspects Chromebook / 2-in-1 (x360) hardware readiness (Intel SOF audio/UCM2,
iio-sensor-proxy rotation, onboard OSK, 32 GB eMMC / fstrim health, firmware)
and optionally toggles a reversible Chromebook top-row X11 keyboard layout.

Modes:
  --status           Inspect Chromebook/2-in-1 & eMMC readiness (default)
  --apply-keymap     Apply reversible Chromebook top-row keymap in X11 (requires --confirm)
  --restore-keymap   Restore standard PC105 X11 keyboard model

Options:
  --json             JSON output for --status (default)
  --markdown         Markdown output for --status
  --dry-run          Preview actions without modifying settings
  --confirm          Required for --apply-keymap
  --help, -h         Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --status) MODE="status"; shift ;;
    --apply-keymap) MODE="apply"; shift ;;
    --restore-keymap) MODE="restore"; shift ;;
    --json) FORMAT="json"; shift ;;
    --markdown) FORMAT="markdown"; shift ;;
    --dry-run) DRY_RUN=true; shift ;;
    --confirm) CONFIRM=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ "$MODE" == "apply" ]]; then
  if [[ "$DRY_RUN" == true ]]; then
    echo '[dry-run] Would apply X11 Chromebook keyboard model (`setxkbmap -model chromebook`) and record state in ~/.config/nexus-os/chromebook-keymap.state'
    exit 0
  fi
  if [[ "$CONFIRM" != true ]]; then
    echo 'Refusing keyboard layout change without --confirm (pass --dry-run to preview).' >&2
    exit 2
  fi
  mkdir -p "$STATE_DIR"
  if [[ -n "${DISPLAY:-}" ]] && command -v setxkbmap >/dev/null 2>&1; then
    setxkbmap -model chromebook
    printf 'applied=true\nmodel=chromebook\n' > "$STATE_FILE"
    echo 'Applied Chromebook top-row X11 keyboard model (`chromebook`).'
  else
    echo 'No active X11 DISPLAY or setxkbmap unavailable; run inside your desktop session.' >&2
    exit 1
  fi
  exit 0
fi

if [[ "$MODE" == "restore" ]]; then
  if [[ "$DRY_RUN" == true ]]; then
    echo '[dry-run] Would restore X11 PC105 keyboard model (`setxkbmap -model pc105`) and clear state file.'
    exit 0
  fi
  if [[ -n "${DISPLAY:-}" ]] && command -v setxkbmap >/dev/null 2>&1; then
    setxkbmap -model pc105 >/dev/null 2>&1 || true
  fi
  rm -f "$STATE_FILE"
  echo 'Restored standard PC105 keyboard model.'
  exit 0
fi

python3 - "$FORMAT" "$STATE_FILE" <<'PY'
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

fmt = sys.argv[1]
state_file = Path(sys.argv[2])

def read_txt(p: Path):
    try:
        return p.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""

dmi_strings = " ".join([
    read_txt(Path("/sys/class/dmi/id/sys_vendor")),
    read_txt(Path("/sys/class/dmi/id/product_name")),
    read_txt(Path("/sys/class/dmi/id/product_family")),
    read_txt(Path("/sys/class/dmi/id/bios_vendor")),
]).lower()

is_vm = any(k in dmi_strings for k in ("qemu", "kvm", "bochs", "virtualbox", "vmware", "xen", "innotek"))
is_chromebook = (not is_vm) and any(k in dmi_strings for k in ("chromebook", "chromebox", "google", "coreboot", "mrchromebox", "madoo"))
is_mrchromebox = "mrchromebox" in dmi_strings or "coreboot" in dmi_strings

# Intel SOF Audio check
sof_fw_files = 0
for sof_dir in (Path("/lib/firmware/intel/sof"), Path("/usr/lib/firmware/intel/sof")):
    if sof_dir.is_dir():
        try:
            sof_fw_files += sum(1 for _ in sof_dir.rglob("*"))
        except OSError:
            pass

sof_modules = []
proc_mods = read_txt(Path("/proc/modules"))
for ln in proc_mods.splitlines():
    tok = ln.split()[0] if ln.split() else ""
    if "sof" in tok.lower():
        sof_modules.append(tok)

dummy_output = False
if shutil.which("pactl"):
    try:
        res = subprocess.run(["pactl", "list", "short", "sinks"], capture_output=True, text=True, timeout=3)
        if res.returncode == 0 and ("auto_null" in res.stdout.lower() or "dummy" in res.stdout.lower()):
            dummy_output = True
    except Exception:
        pass

# 2-in-1 rotation + OSK + eMMC + fstrim
has_iio = shutil.which("monitor-sensor") is not None or Path("/lib/systemd/system/iio-sensor-proxy.service").is_file()
has_osk = any(shutil.which(cmd) is not None for cmd in ("onboard", "florence", "squeekboard"))
emmc_devs = [b.name for b in sorted(Path("/sys/block").iterdir())] if Path("/sys/block").is_dir() else []
emmc_devs = [d for d in emmc_devs if d.startswith("mmcblk")]

root_free_gib = None
low_disk_warning = False
try:
    st = os.statvfs("/")
    root_free_gib = round((st.f_bavail * st.f_frsize) / (1024 ** 3), 2)
    low_disk_warning = root_free_gib < 4.0
except OSError:
    pass

fstrim_timer = "unavailable"
if shutil.which("systemctl") and Path("/run/systemd/system").is_dir():
    try:
        tres = subprocess.run(["systemctl", "is-enabled", "fstrim.timer"], capture_output=True, text=True, timeout=3)
        fstrim_timer = tres.stdout.strip() or ("enabled" if tres.returncode == 0 else "disabled")
    except Exception:
        pass

keymap_active = state_file.is_file() and "applied=true" in read_txt(state_file)

recommendations = []
if is_chromebook and not is_mrchromebox:
    recommendations.append("Verify RW_LEGACY or MrChromebox UEFI Full ROM firmware prerequisites before installing to internal eMMC.")
if sof_modules and dummy_output:
    recommendations.append("Intel SOF audio loaded with Dummy Output — install `firmware-sof-signed` & `alsa-ucm-conf` and verify Chromebook UCM2 topology.")
if low_disk_warning:
    recommendations.append(f"Low root free space ({root_free_gib} GiB < 4.0 GiB) — run `nexus-performance-cli cleanup --target apt --confirm` or `--target journal --confirm`.")
if not has_iio:
    recommendations.append("Optional for 2-in-1 tablet mode: install `iio-sensor-proxy` for auto-rotation.")
if not has_osk:
    recommendations.append("Optional for folded tablet mode: install `onboard` for an on-screen keyboard.")

payload = {
    "schema_version": 1,
    "is_virtual_machine": is_vm,
    "is_chromebook_board": is_chromebook,
    "mrchromebox_or_coreboot_detected": is_mrchromebox,
    "sof_audio": {
        "sof_modules_loaded": sof_modules,
        "sof_firmware_files_count": sof_fw_files,
        "dummy_output_detected": dummy_output,
    },
    "convertible_2in1": {
        "iio_sensor_proxy_installed": has_iio,
        "onboard_osk_installed": has_osk,
        "chromebook_keymap_applied": keymap_active,
    },
    "emmc_and_storage": {
        "emmc_devices": emmc_devs,
        "root_free_gib": root_free_gib,
        "low_disk_warning": low_disk_warning,
        "fstrim_timer_state": fstrim_timer,
    },
    "recommendations": recommendations,
}

if fmt == "markdown":
    print("# NEXUS OS Chromebook & 2-in-1 Hardware Status")
    print(f"- **Chromebook Board:** `{is_chromebook}` (VM: `{is_vm}`, Coreboot/MrChromebox: `{is_mrchromebox}`)")
    print(f"- **SOF Audio:** modules={sof_modules or ['none']}, firmware_files={sof_fw_files}, dummy_output={dummy_output}")
    print(f"- **2-in-1 Features:** iio-sensor-proxy=`{has_iio}`, OSK=`{has_osk}`, chromebook_keymap=`{keymap_active}`")
    print(f"- **eMMC & Storage:** emmc={emmc_devs or ['none']}, `/` free=`{root_free_gib}` GiB (low_disk_warning=`{low_disk_warning}`), fstrim.timer=`{fstrim_timer}`")
    if recommendations:
        print("\n## Recommendations")
        for r in recommendations:
            print(f"- {r}")
else:
    print(json.dumps(payload, indent=2))
PY
