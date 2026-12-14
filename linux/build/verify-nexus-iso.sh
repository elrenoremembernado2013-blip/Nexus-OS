#!/usr/bin/env bash
# Validate a built NEXUS OS ISO image, its SHA-256 checksum, boot catalog,
# Casper live filesystem layout, and edition-specific build-info.json metadata.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
OUT_DIR="${NEXUS_ISO_OUT_DIR:-$REPO_ROOT/build/iso/out}"
EDITION=""
ISO_PATH=""
DRY_RUN=false

usage() {
  cat <<'USAGE'
Usage: bash linux/build/verify-nexus-iso.sh [OPTIONS] [ISO_PATH]

Verifies an output NEXUS OS ISO file, SHA-256 manifest, build-info.json, and
boot/casper filesystem entries via xorriso.

Options:
  --edition NAME  cinnamon | standard | xfce | lite | lite-lxqt | lite-i386 | lite-arm64 (selects default ISO path)
  --dry-run       Validate script paths and print planned verification steps
  --help, -h      Show this help message
USAGE
}

args=()
while (($#)); do
  case "$1" in
    --edition) [[ $# -ge 2 ]] || { echo '--edition requires a value' >&2; exit 2; }; EDITION="$2"; shift 2 ;;
    --dry-run) DRY_RUN=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) args+=("$1"); shift ;;
  esac
done

if ((${#args[@]} > 0)); then
  ISO_PATH="${args[0]}"
else
  case "$EDITION" in
    cinnamon|standard) ISO_PATH="$OUT_DIR/nexus-os-22.3-cinnamon-amd64.iso" ;;
    lite) ISO_PATH="$OUT_DIR/nexus-os-22.3-lite-amd64.iso" ;;
    lite-lxqt) ISO_PATH="$OUT_DIR/nexus-os-22.3-lite-lxqt-amd64.iso" ;;
    lite-i386) ISO_PATH="$OUT_DIR/nexus-os-12-lite-i386.iso" ;;
    lite-arm64) ISO_PATH="$OUT_DIR/nexus-os-12-lite-arm64.iso" ;;
    ""|xfce) ISO_PATH="$OUT_DIR/nexus-os-22.3-xfce-amd64.iso" ;;
    *) printf 'Unsupported --edition: %s\n' "$EDITION" >&2; exit 2 ;;
  esac
fi

info_file="${ISO_PATH}.build-info.json"
if [[ ! -r "$info_file" ]]; then
  info_file="$(dirname "$ISO_PATH")/build-info.json"
fi

if [[ "$DRY_RUN" == true ]]; then
  echo "NEXUS ISO Verification Plan (dry-run)"
  echo "  Target ISO: $ISO_PATH"
  echo "  Check 1: Verify ISO exists and meets minimum size"
  echo "  Check 2: Verify SHA-256 checksum against ${ISO_PATH}.sha256"
  echo "  Check 3: Validate ${info_file} schema"
  echo "  Check 4: Inspect boot catalog and live filesystem entries via xorriso"
  exit 0
fi

[[ -r "$ISO_PATH" ]] || { printf 'ISO file not found: %s\n' "$ISO_PATH" >&2; exit 1; }
[[ -r "${ISO_PATH}.sha256" ]] || { printf 'Missing checksum file: %s.sha256\n' "$ISO_PATH" >&2; exit 1; }

min_size_bytes=524288000
if [[ "$EDITION" == "lite-i386" || "$EDITION" == "lite-arm64" || "${ISO_PATH##*/}" == *"-i386.iso" || "${ISO_PATH##*/}" == *"-arm64.iso" ]]; then
  min_size_bytes=314572800
fi
size_bytes="$(stat -c %s "$ISO_PATH")"
(( size_bytes >= min_size_bytes )) || { printf 'ISO unexpectedly small (%s bytes)\n' "$size_bytes" >&2; exit 1; }

(
  cd "$(dirname "$ISO_PATH")"
  sha256sum -c "$(basename "${ISO_PATH}.sha256")"
)

[[ -r "$info_file" ]] || { printf 'VERIFY STAGE FAILED (metadata): Missing build metadata: %s\n' "$info_file" >&2; exit 1; }
expected_edition="$EDITION"
if [[ "$expected_edition" == "standard" ]]; then
  expected_edition="cinnamon"
fi
python3 - "$info_file" "$expected_edition" "$ISO_PATH" <<'PY'
import json, os, sys
info_path, expected_edition, iso_path = sys.argv[1], sys.argv[2], sys.argv[3]
data = json.load(open(info_path, encoding="utf-8"))
for key in ("name", "base_distro", "base_version", "edition", "arch", "output_iso", "output_iso_sha256"):
    assert data.get(key), f"VERIFY STAGE FAILED (metadata): Missing {key} in {info_path}"
if expected_edition and data.get("edition") != expected_edition:
    raise SystemExit(
        f"VERIFY STAGE FAILED (metadata): Edition mismatch in {info_path}: expected={expected_edition!r}, got={data.get('edition')!r}"
    )
if data.get("output_iso") != os.path.basename(iso_path):
    raise SystemExit(
        f"VERIFY STAGE FAILED (metadata): output_iso mismatch in {info_path}: expected={os.path.basename(iso_path)!r}, got={data.get('output_iso')!r}"
    )
PY

if command -v xorriso >/dev/null 2>&1; then
  listing="$(xorriso -indev "$ISO_PATH" -find / -maxdepth 4 2>/dev/null || true)"
  is_live_boot=false
  is_arm64_live=false
  if [[ "$EDITION" == "lite-arm64" || "${ISO_PATH##*/}" == *"-arm64.iso" || "$listing" == *"/EFI/BOOT/BOOTAA64.EFI"* || "$listing" == *"/EFI/boot/bootaa64.efi"* ]]; then
    is_arm64_live=true
  fi
  if [[ "$EDITION" == "lite-i386" || "$EDITION" == "lite-arm64" || "$listing" == *"/live/filesystem.squashfs"* ]]; then
    is_live_boot=true
    req_squash="/live/filesystem.squashfs"
    req_vmlinuz="/live/vmlinuz"
  else
    req_squash="/casper/filesystem.squashfs"
    req_vmlinuz="/casper/vmlinuz"
  fi
  for required in "$req_squash" "$req_vmlinuz"; do
    [[ "$listing" == *"$required"* ]] || {
      printf 'Missing required live/boot entry in ISO: %s\n' "$required" >&2
      exit 1
    }
  done
  if [[ "$is_arm64_live" == true ]]; then
    if [[ ! "$listing" =~ /boot/grub/efi\.img|/EFI/BOOT/BOOTAA64\.EFI|/EFI/boot/bootaa64\.efi ]]; then
      echo 'Missing 64-bit ARM64 UEFI boot image (/boot/grub/efi.img or /EFI/BOOT/BOOTAA64.EFI) in ISO' >&2
      exit 1
    fi
  elif [[ "$is_live_boot" == true ]]; then
    if [[ ! "$listing" =~ /boot/grub/efi\.img|/EFI/BOOT/BOOTIA32\.EFI|/EFI/boot/bootia32\.efi ]]; then
      echo 'Missing 32-bit UEFI boot image (/boot/grub/efi.img or /EFI/BOOT/BOOTIA32.EFI) in ISO' >&2
      exit 1
    fi
  elif [[ ! "$listing" =~ /boot/grub/efi\.img|/efi\.img|/EFI/boot/bootx64\.efi ]]; then
    echo 'Missing UEFI boot image (/boot/grub/efi.img or /EFI/boot/bootx64.efi) in ISO' >&2
    exit 1
  fi
  if [[ "$is_arm64_live" == false ]]; then
    if [[ ! "$listing" =~ /isolinux/isolinux\.bin|/boot/grub/i386-pc/eltorito\.img ]]; then
      echo 'Missing BIOS El Torito boot image in ISO' >&2
      exit 1
    fi
  fi
  echo "PASS ISO structure and boot entries verified via xorriso."

  # Production/test separation verification: ensure zero test agents/hooks exist in released ISO
  sep_tmp="$(mktemp -d "${TMPDIR:-/tmp}/nexus-iso-sep.XXXXXX")"
  trap 'rm -rf -- "$sep_tmp"' EXIT
  if [[ "$is_live_boot" == true ]]; then
    initrd_entry="$(printf '%s\n' "$listing" | tr -d "'" | grep -E '/live/initrd(\.img|\.lz|\.gz|\.xz)?$' | head -n1 || true)"
  else
    initrd_entry="$(printf '%s\n' "$listing" | tr -d "'" | grep -E '/casper/initrd(\.lz|\.gz|\.xz)?$' | head -n1 || true)"
  fi
  if [[ -n "$initrd_entry" && -x "$(command -v unmkinitramfs || true)" ]]; then
    xorriso -osirrox on -indev "$ISO_PATH" -extract "$initrd_entry" "$sep_tmp/initrd" >/dev/null 2>&1
    mkdir -p -- "$sep_tmp/initrd-tree"
    unmkinitramfs "$sep_tmp/initrd" "$sep_tmp/initrd-tree"
    if find "$sep_tmp/initrd-tree" \( -name '*nexus-test*' -o -name '*casper-test*' -o -name '*99nexus_test_harness*' -o -name '*nexus-guest-test*' \) -print -quit | grep . >/dev/null; then
      echo 'SECURITY FAIL: Test harness artifact found inside released ISO initramfs!' >&2
      exit 1
    fi
    if grep -rnq 'org\.nexus\.test\.0' "$sep_tmp/initrd-tree" 2>/dev/null; then
      echo 'SECURITY FAIL: Test virtio-serial channel reference found inside released ISO initramfs!' >&2
      exit 1
    fi
    echo 'PASS production/test separation: zero test hooks in released ISO initramfs.'
    expected_ply_theme=""
    case "$EDITION" in
      cinnamon|standard) expected_ply_theme="nexus-horizon-dawn" ;;
      xfce) expected_ply_theme="nexus-single-stroke" ;;
      lite) expected_ply_theme="nexus-lite-telemetry" ;;
      lite-lxqt) expected_ply_theme="nexus-obsidian-prism" ;;
      lite-i386) expected_ply_theme="nexus-amber-phosphor" ;;
      lite-arm64) expected_ply_theme="nexus-silicon-pulse" ;;
    esac
    if [[ -n "$expected_ply_theme" ]]; then
      if ! find "$sep_tmp/initrd-tree" -path "*/usr/share/plymouth/themes/${expected_ply_theme}/${expected_ply_theme}.plymouth" -print -quit | grep . >/dev/null; then
        printf 'VERIFY STAGE FAILED (initramfs-plymouth): Missing %s Plymouth theme in released ISO initramfs\n' "$expected_ply_theme" >&2
        exit 1
      fi
      printf 'PASS Plymouth boot theme verified in ISO initramfs: %s\n' "$expected_ply_theme"
    fi
  fi
  if command -v unsquashfs >/dev/null 2>&1; then
    xorriso -osirrox on -indev "$ISO_PATH" -extract "$req_squash" "$sep_tmp/fs.squashfs" >/dev/null 2>&1
    sq_list="$(unsquashfs -l "$sep_tmp/fs.squashfs" 2>/dev/null || true)"
    if printf '%s\n' "$sq_list" | grep -E 'nexus-test-agent|nexus-guest-test|casper-test-hook|99nexus_test_harness|/libexec/nexus-test' >/dev/null; then
      echo 'SECURITY FAIL: Test agent/script found inside released ISO filesystem.squashfs!' >&2
      exit 1
    fi
    for req_sq in '/usr/local/bin/nexus-system-bridge' '/etc/systemd/user/nexus-system-bridge.service' '/usr/local/share/nexus-os/ui/index.html' '/usr/local/share/nexus-os/ui/app.js' '/usr/local/share/nexus-os/ui/styles.css' '/usr/local/share/nexus-os/ui/apps/terminal.js'; do
      if [[ "$sq_list" != *"$req_sq"* ]]; then
        printf 'VERIFY STAGE FAILED (squashfs-payload): Missing required NEXUS runtime file in released ISO squashfs: %s\n' "$req_sq" >&2
        exit 1
      fi
    done
    echo 'PASS production/test separation & NEXUS native/UI payload verified in released ISO squashfs.'
  fi
  rm -rf -- "$sep_tmp"
  trap - EXIT
else
  echo 'WARN xorriso not installed; skipped internal ISO tree inspection.' >&2
fi

printf 'PASS verified NEXUS OS ISO (%s bytes): %s\n' "$size_bytes" "$ISO_PATH"
