#!/usr/bin/env bash
# Lightweight Guided Installer Wizard for NEXUS OS (ideal for lite-i386, lite-arm64, & < 850 MiB systems
# where Linux Mint's Ubiquity GTK wizard is unavailable or too heavy).
# Uses zenity GUI dialogs when DISPLAY is available, or interactive terminal prompts.
# Always validates arguments with nexus-disk-install --validate-only and requires explicit ERASE confirmation.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd)"
DISK_INSTALL="$SCRIPT_DIR/nexus-disk-install.sh"
[[ -x "$DISK_INSTALL" ]] || DISK_INSTALL="$(command -v nexus-disk-install || true)"

DRY_RUN=false
LAUNCH=false
EDITION_OVERRIDE=""

usage() {
  cat <<'USAGE'
Usage: nexus-lite-wizard [OPTIONS]

Lightweight guided installer wizard wrapping `nexus-disk-install` for `lite-i386`,
`lite-arm64`, and low-RAM (< 850 MiB) editions.

Options:
  --launch         Run interactive guided installation wizard
  --edition NAME   Override detected edition (lite | lite-lxqt | lite-i386 | lite-arm64 | xfce | cinnamon)
  --dry-run        Preview wizard workflow and disk selection safety without erasing
  --help, -h       Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --launch) LAUNCH=true; shift ;;
    --edition) [[ $# -ge 2 ]] || { echo '--edition requires a value' >&2; exit 2; }; EDITION_OVERRIDE="$2"; shift 2 ;;
    --dry-run) DRY_RUN=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -n "$DISK_INSTALL" && -x "$DISK_INSTALL" ]] || { echo 'nexus-disk-install not found.' >&2; exit 1; }

edition="lite"
if [[ -n "$EDITION_OVERRIDE" ]]; then
  edition="$EDITION_OVERRIDE"
elif [[ -r /etc/nexus-os-release ]]; then
  ed_line="$(grep -E '^NEXUS_EDITION=' /etc/nexus-os-release | head -n1 | cut -d= -f2- | tr -d '"' || true)"
  [[ -n "$ed_line" ]] && edition="$ed_line"
fi

is_arm64=false
if [[ "$edition" == "lite-arm64" || "$(uname -m)" == "aarch64" || "$(uname -m)" == "arm64" ]]; then
  is_arm64=true
fi

if [[ "$DRY_RUN" == true ]]; then
  echo "[dry-run] Guided wizard steps (edition=${edition}, arm64_uefi_only=${is_arm64}):"
  echo '  1. Enumerate whole-disk targets via lsblk (excluding loop/zram/live media)'
  if [[ "$is_arm64" == true ]]; then
    echo '  2. Prompt for target disk, username, hostname, boot mode (auto/uefi; ARM64 UEFI only), and optional LUKS2 encryption'
  else
    echo '  2. Prompt for target disk, username, hostname, boot mode (auto/uefi/bios), and optional LUKS2 encryption'
  fi
  echo '  3. Write optional LUKS2 passphrase only to a 0600 temporary file (never logged or passed as CLI arg) cleaned on EXIT'
  echo '  4. Run nexus-disk-install --validate-only before prompting for explicit ERASE confirmation'
  echo '  5. Execute pkexec nexus-disk-install ... --yes-erase-disk (or sudo in terminal)'
  exit 0
fi

[[ "$LAUNCH" == true ]] || { echo 'Pass --launch to run the guided wizard, or --dry-run to inspect safely.' >&2; exit 2; }

luks_pass_file=""
cleanup_luks() {
  if [[ -n "$luks_pass_file" && -f "$luks_pass_file" ]]; then
    rm -f -- "$luks_pass_file"
  fi
}
trap cleanup_luks EXIT

use_zenity=false
if [[ -n "${DISPLAY:-}" ]] && command -v zenity >/dev/null 2>&1; then
  use_zenity=true
fi

disk_rows="$(lsblk -dn -o PATH,SIZE,MODEL,TRAN | awk '$1 !~ /loop|zram|ram|sr/ {print $1 " (" $2 ", " ($3 ? $3 : "disk") ")"}')"
[[ -n "$disk_rows" ]] || { echo 'No eligible install disks detected.' >&2; exit 1; }

use_luks=false

if [[ "$use_zenity" == true ]]; then
  chosen_line="$(printf '%s\n' "$disk_rows" | zenity --list --title="NEXUS OS Guided Installer ($edition)" --text="Select the target disk to install NEXUS OS onto:" --column="Available Disks" --width=520 --height=260)" || exit 1
  target_disk="${chosen_line%% *}"
  user_name="$(zenity --entry --title="NEXUS Account" --text="Enter your new Linux username (lowercase letters/digits):" --entry-text="nexus")" || exit 1
  host_name="$(zenity --entry --title="NEXUS Hostname" --text="Enter your computer hostname:" --entry-text="nexus-pc")" || exit 1
  if [[ "$is_arm64" == true ]]; then
    boot_mode="$(zenity --list --title="Boot Mode (ARM64 UEFI)" --text="Select bootloader mode (ARM64 uses UEFI BOOTAA64.EFI):" --column="Mode" auto uefi --width=360 --height=200)" || exit 1
  else
    boot_mode="$(zenity --list --title="Boot Mode" --text="Select bootloader mode:" --column="Mode" auto uefi bios --width=360 --height=220)" || exit 1
  fi
  if zenity --question --title="Optional LUKS2 Disk Encryption" --text="Enable LUKS2 full-disk encryption on ${target_disk}? (You will enter a passphrase at every boot.)" --default-cancel; then
    pass1="$(zenity --password --title="LUKS2 Passphrase" --text="Enter disk encryption passphrase (minimum 8 characters):")" || exit 1
    pass2="$(zenity --password --title="Confirm LUKS2 Passphrase" --text="Re-enter disk encryption passphrase:")" || exit 1
    [[ "$pass1" == "$pass2" && "${#pass1}" -ge 8 ]] || {
      zenity --error --title="Passphrase Error" --text="Passphrases did not match or were shorter than 8 characters." || true
      exit 1
    }
    luks_pass_file="$(mktemp /tmp/nexus-luks-XXXXXX)"
    chmod 0600 "$luks_pass_file"
    printf '%s' "$pass1" > "$luks_pass_file"
    unset pass1 pass2
    use_luks=true
  fi
  confirm_word="$(zenity --entry --title="CONFIRM DISK ERASE" --text="WARNING: All data on $target_disk will be erased.\nType ERASE to continue:")" || exit 1
else
  printf '=== NEXUS OS Lightweight Guided Installer (%s) ===\n' "$edition"
  printf 'Available disks:\n%s\n' "$disk_rows"
  read -r -p "Target disk path (e.g. /dev/sda): " target_disk
  read -r -p "Username [nexus]: " user_name
  user_name="${user_name:-nexus}"
  read -r -p "Hostname [nexus-pc]: " host_name
  host_name="${host_name:-nexus-pc}"
  if [[ "$is_arm64" == true ]]; then
    read -r -p "Boot mode (auto/uefi) [auto]: " boot_mode
  else
    read -r -p "Boot mode (auto/uefi/bios) [auto]: " boot_mode
  fi
  boot_mode="${boot_mode:-auto}"
  read -r -p "Enable optional LUKS2 full-disk encryption? (y/N): " luks_ans
  if [[ "${luks_ans,,}" == "y" || "${luks_ans,,}" == "yes" ]]; then
    read -r -s -p "Enter LUKS2 passphrase (min 8 chars): " pass1
    echo
    read -r -s -p "Confirm LUKS2 passphrase: " pass2
    echo
    [[ "$pass1" == "$pass2" && "${#pass1}" -ge 8 ]] || {
      echo 'Passphrases did not match or were shorter than 8 characters.' >&2
      exit 1
    }
    luks_pass_file="$(mktemp /tmp/nexus-luks-XXXXXX)"
    chmod 0600 "$luks_pass_file"
    printf '%s' "$pass1" > "$luks_pass_file"
    unset pass1 pass2
    use_luks=true
  fi
  printf 'WARNING: All data on %s will be PERMANENTLY ERASED.\n' "$target_disk"
  read -r -p "Type ERASE to confirm installation: " confirm_word
fi

[[ "$confirm_word" == "ERASE" ]] || { echo 'Installation cancelled by user (ERASE confirmation not entered).' >&2; exit 1; }

install_args=(
  --disk "$target_disk"
  --edition "$edition"
  --user "$user_name"
  --hostname "$host_name"
  --boot-mode "$boot_mode"
)
if [[ "$use_luks" == true ]]; then
  install_args+=(--luks --luks-passphrase-file "$luks_pass_file")
fi

bash "$DISK_INSTALL" "${install_args[@]}" --validate-only

if [[ "$(id -u)" -eq 0 ]]; then
  bash "$DISK_INSTALL" "${install_args[@]}" --yes-erase-disk
elif [[ "$use_zenity" == true ]] && command -v pkexec >/dev/null 2>&1; then
  pkexec "$DISK_INSTALL" "${install_args[@]}" --yes-erase-disk
else
  sudo bash "$DISK_INSTALL" "${install_args[@]}" --yes-erase-disk
fi
