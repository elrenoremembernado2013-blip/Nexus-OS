#!/usr/bin/env bash
# Check host prerequisites for building a Linux Mint 22.3 based NEXUS OS ISO.
# Read-only; never installs packages or modifies host configuration.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
DOWNLOAD_DIR="${NEXUS_DOWNLOAD_DIR:-$REPO_ROOT/build/downloads}"
EDITION="${LINUX_MINT_EDITION:-xfce}"
BASE_ISO="${NEXUS_BASE_ISO:-}"
MIN_FREE_MB=12288

STRICT=false

usage() {
  cat <<'USAGE'
Usage: bash linux/build/check-build-prereqs.sh [OPTIONS]

Reports whether this host has the Linux ISO remastering tools, verified base
Linux Mint 22.3 ISO, and free disk space needed by build-nexus-iso.sh.

Options:
  --edition NAME  xfce | cinnamon | lite | lite-lxqt | lite-i386 | lite-arm64 (default: xfce)
  --strict        Exit non-zero if any ISO build prerequisite is missing
  --help, -h      Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --edition) [[ $# -ge 2 ]] || { echo '--edition requires a value' >&2; exit 2; }; EDITION="$2"; shift 2 ;;
    --strict) STRICT=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ -z "$BASE_ISO" ]]; then
  case "$EDITION" in
    cinnamon|standard) BASE_ISO="$DOWNLOAD_DIR/linuxmint-22.3-cinnamon-64bit.iso" ;;
    xfce|lite|lite-lxqt) BASE_ISO="$DOWNLOAD_DIR/linuxmint-22.3-xfce-64bit.iso" ;;
    lite-i386|lite-arm64) BASE_ISO="" ;;
    *) printf 'Unsupported --edition: %s\n' "$EDITION" >&2; exit 2 ;;
  esac
fi

missing=()
required_tools=(bash gpg sha256sum xorriso unsquashfs mksquashfs chroot mount umount)
check_qemu_aarch64=false
if [[ "$EDITION" == "lite-i386" || "$EDITION" == "lite-arm64" ]]; then
  required_tools=(bash gpg sha256sum xorriso mksquashfs chroot mount umount debootstrap mkfs.vfat mcopy)
  if [[ "$EDITION" == "lite-arm64" ]]; then
    host_m="$(uname -m)"
    if [[ "$host_m" != "aarch64" && "$host_m" != "arm64" ]]; then
      check_qemu_aarch64=true
    fi
  fi
fi

echo "NEXUS OS ISO Build Prerequisite Report (edition=$EDITION)"
echo "Host OS: $(uname -s) $(uname -m)"

for tool in "${required_tools[@]}"; do
  if command -v "$tool" >/dev/null 2>&1; then
    printf '  [OK]      tool: %s\n' "$tool"
  else
    printf '  [MISSING] tool: %s\n' "$tool"
    missing+=("tool:$tool")
  fi
done

if [[ "$check_qemu_aarch64" == true ]]; then
  if command -v qemu-aarch64-static >/dev/null 2>&1; then
    printf '  [OK]      tool: qemu-aarch64-static\n'
  elif command -v qemu-aarch64 >/dev/null 2>&1; then
    printf '  [OK]      tool: qemu-aarch64\n'
  else
    printf '  [MISSING] tool: qemu-aarch64-static (or qemu-aarch64)\n'
    missing+=("tool:qemu-aarch64-static")
  fi
fi

if [[ "$EDITION" == "lite-i386" ]]; then
  printf '  [OK]      base OS: Debian 12 bookworm i386 (debootstrap)\n'
elif [[ "$EDITION" == "lite-arm64" ]]; then
  printf '  [OK]      base OS: Debian 12 bookworm arm64 (debootstrap)\n'
elif [[ -r "$BASE_ISO" ]]; then
  printf '  [OK]      base ISO: %s\n' "$BASE_ISO"
else
  printf '  [MISSING] base ISO: %s (run bash scripts/download-linux-mint.sh)\n' "$BASE_ISO"
  missing+=("iso:$BASE_ISO")
fi

free_mb=0
if command -v df >/dev/null 2>&1; then
  free_kb="$(df -Pk "$REPO_ROOT" | awk 'NR==2 {print $4}')"
  free_mb=$(( free_kb / 1024 ))
fi
if (( free_mb >= MIN_FREE_MB )); then
  printf '  [OK]      free disk: %s MiB (>= %s MiB recommended)\n' "$free_mb" "$MIN_FREE_MB"
else
  printf '  [LOW]     free disk: %s MiB (< %s MiB recommended for ISO remastering)\n' "$free_mb" "$MIN_FREE_MB"
  missing+=("disk:${free_mb}MiB")
fi

if ((${#missing[@]} > 0)); then
  printf 'Result: NOT READY (%s missing/insufficient items).\n' "${#missing[@]}"
  if [[ "$STRICT" == true ]]; then
    exit 1
  fi
else
  echo 'Result: READY for Linux Mint ISO build.'
fi
