#!/usr/bin/env bash
# Lightweight Guided Installer Wizard for NEXUS OS (ideal for lite-i386 & < 850 MiB systems
# where Linux Mint's Ubiquity GTK wizard is unavailable or too heavy).
# Uses zenity GUI dialogs when DISPLAY is available, or interactive terminal prompts.
# Always validates arguments with nexus-disk-install --validate-only and requires explicit ERASE confirmation.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd)"
DISK_INSTALL="$SCRIPT_DIR/nexus-disk-install.sh"
[[ -x "$DISK_INSTALL" ]] || DISK_INSTALL="$(command -v nexus-disk-install || true)"

DRY_RUN=false
LAUNCH=false

usage() {
  cat <<'USAGE'
Usage: nexus-lite-wizard [OPTIONS]

Lightweight guided installer wizard wrapping `nexus-disk-install` for `lite-i386`
and low-RAM (< 850 MiB) editions.

Options:
  --launch       Run interactive guided installation wizard
  --dry-run      Preview wizard workflow and disk selection safety without erasing
  --help, -h     Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --launch) LAUNCH=true; shift ;;
    --dry-run) DRY_RUN=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -n "$DISK_INSTALL" && -x "$DISK_INSTALL" ]] || { echo 'nexus-disk-install not found.' >&2; exit 1; }

if [[ "$DRY_RUN" == true ]]; then
  echo '[dry-run] Guided wizard steps:'
  echo '  1. Enumerate whole-disk targets via lsblk (excluding loop/zram/live media)'
  echo '  2. Prompt for target disk, username, hostname, boot mode (auto/uefi/bios), and optional LUKS'
  echo '  3. Run `nexus-disk-install --validate-only` before prompting for explicit ERASE confirmation'
  echo '  4. Execute `pkexec nexus-disk-install ... --yes-erase-disk` (or sudo in terminal)'
  exit 0
fi

[[ "$LAUNCH" == true ]] || { echo 'Pass --launch to run the guided wizard, or --dry-run to inspect safely.' >&2; exit 2; }

use_zenity=false
if [[ -n "${DISPLAY:-}" ]] && command -v zenity >/dev/null 2>&1; then
  use_zenity=true
fi

disk_rows="$(lsblk -dn -o PATH,SIZE,MODEL,TRAN | awk '$1 !~ /loop|zram|ram|sr/ {print $1 " (" $2 ", " ($3 ? $3 : "disk") ")"}')"
[[ -n "$disk_rows" ]] || { echo 'No eligible install disks detected.' >&2; exit 1; }

edition="lite"
if [[ -r /etc/nexus-os-release ]]; then
  ed_line="$(grep -E '^NEXUS_EDITION=' /etc/nexus-os-release | head -n1 | cut -d= -f2- | tr -d '"' || true)"
  [[ -n "$ed_line" ]] && edition="$ed_line"
fi

if [[ "$use_zenity" == true ]]; then
  chosen_line="$(printf '%s\n' "$disk_rows" | zenity --list --title="NEXUS OS Guided Installer ($edition)" --text="Select the target disk to install NEXUS OS onto:" --column="Available Disks" --width=520 --height=260)" || exit 1
  target_disk="${chosen_line%% *}"
  user_name="$(zenity --entry --title="NEXUS Account" --text="Enter your new Linux username (lowercase letters/digits):" --entry-text="nexus")" || exit 1
  host_name="$(zenity --entry --title="NEXUS Hostname" --text="Enter your computer hostname:" --entry-text="nexus-pc")" || exit 1
  boot_mode="$(zenity --list --title="Boot Mode" --text="Select bootloader mode:" --column="Mode" auto uefi bios --width=360 --height=220)" || exit 1
  confirm_word="$(zenity --entry --title="CONFIRM DISK ERASE" --text="WARNING: All data on $target_disk will be erased.\nType ERASE to continue:")" || exit 1
else
  printf '=== NEXUS OS Lightweight Guided Installer (%s) ===\n' "$edition"
  printf 'Available disks:\n%s\n' "$disk_rows"
  read -r -p "Target disk path (e.g. /dev/sda): " target_disk
  read -r -p "Username [nexus]: " user_name
  user_name="${user_name:-nexus}"
  read -r -p "Hostname [nexus-pc]: " host_name
  host_name="${host_name:-nexus-pc}"
  read -r -p "Boot mode (auto/uefi/bios) [auto]: " boot_mode
  boot_mode="${boot_mode:-auto}"
  printf 'WARNING: All data on %s will be PERMANENTLY ERASED.\n' "$target_disk"
  read -r -p "Type ERASE to confirm installation: " confirm_word
fi

[[ "$confirm_word" == "ERASE" ]] || { echo 'Installation cancelled by user (ERASE confirmation not entered).' >&2; exit 1; }

bash "$DISK_INSTALL" \
  --disk "$target_disk" \
  --edition "$edition" \
  --user "$user_name" \
  --hostname "$host_name" \
  --boot-mode "$boot_mode" \
  --validate-only

if [[ "$(id -u)" -eq 0 ]]; then
  exec bash "$DISK_INSTALL" --disk "$target_disk" --edition "$edition" --user "$user_name" --hostname "$host_name" --boot-mode "$boot_mode" --yes-erase-disk
elif [[ "$use_zenity" == true ]] && command -v pkexec >/dev/null 2>&1; then
  exec pkexec "$DISK_INSTALL" --disk "$target_disk" --edition "$edition" --user "$user_name" --hostname "$host_name" --boot-mode "$boot_mode" --yes-erase-disk
else
  exec sudo bash "$DISK_INSTALL" --disk "$target_disk" --edition "$edition" --user "$user_name" --hostname "$host_name" --boot-mode "$boot_mode" --yes-erase-disk
fi
