#!/usr/bin/env bash
# Apply non-invasive NEXUS OS branding to an extracted Linux Mint ISO tree and
# squashfs root while preserving Mint's /etc/os-release and legal notices.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"

ISO_ROOT=""
SQUASH_ROOT=""
EDITION="xfce"
DRY_RUN=false

usage() {
  cat <<'USAGE'
Usage: bash linux/build/apply-iso-branding.sh --iso-root PATH --squash-root PATH [OPTIONS]

Applies NEXUS OS boot menu labels, live desktop installer shortcut, edition-appropriate
theme assets, and legal/recovery documentation into an unpacked ISO staging tree.

Options:
  --iso-root PATH      Extracted ISO root directory
  --squash-root PATH   Unpacked squashfs root directory
  --edition NAME       cinnamon | standard | xfce | lite | lite-lxqt | lite-i386 | lite-arm64 (default: xfce)
  --dry-run            Print branding actions without modifying files
  --help, -h           Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --iso-root) [[ $# -ge 2 ]] || { echo '--iso-root requires a path' >&2; exit 2; }; ISO_ROOT="$2"; shift 2 ;;
    --squash-root) [[ $# -ge 2 ]] || { echo '--squash-root requires a path' >&2; exit 2; }; SQUASH_ROOT="$2"; shift 2 ;;
    --edition) [[ $# -ge 2 ]] || { echo '--edition requires a value' >&2; exit 2; }; EDITION="$2"; shift 2 ;;
    --dry-run) DRY_RUN=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ "$DRY_RUN" == true ]]; then
  echo "[dry-run] Update GRUB/ISOLINUX menu titles in ${ISO_ROOT:-<iso-root>} for edition=$EDITION"
  if [[ "$EDITION" == "lite" || "$EDITION" == "lite-lxqt" || "$EDITION" == "lite-i386" || "$EDITION" == "lite-arm64" ]]; then
    echo "[dry-run] Install NEXUS Lite ($EDITION) assets, LICENSE, and docs into ${SQUASH_ROOT:-<squash-root>}/usr/local/share/nexus-os/ (omitting Cinnamon)"
  else
    echo "[dry-run] Install Cinnamon/Xfce theme assets, LICENSE, and docs into ${SQUASH_ROOT:-<squash-root>}/usr/local/share/nexus-os/"
  fi
  echo "[dry-run] Stage Install NEXUS OS shortcut in ${SQUASH_ROOT:-<squash-root>}/etc/skel/Desktop/nexus-installer.desktop"
  echo "[dry-run] Stage offline NEXUS desktop UI bundle in ${SQUASH_ROOT:-<squash-root>}/usr/local/share/nexus-os/ui/"
  bash "$REPO_ROOT/linux/branding/plymouth/install-nexus-plymouth.sh" --edition "$EDITION" --root "${SQUASH_ROOT:-/tmp/dry-root}" --dry-run
  exit 0
fi

[[ -d "$ISO_ROOT" && -d "$SQUASH_ROOT" ]] || { echo 'Both --iso-root and --squash-root must be existing directories.' >&2; exit 2; }

boot_label="Start NEXUS OS (Linux Mint)"
if [[ "$EDITION" == "lite" ]]; then
  boot_label="Start NEXUS OS Lite (Openbox)"
elif [[ "$EDITION" == "lite-i386" ]]; then
  boot_label="Start NEXUS OS Lite 32-bit (Openbox)"
elif [[ "$EDITION" == "lite-arm64" ]]; then
  boot_label="Start NEXUS OS Lite ARM64 (Openbox)"
elif [[ "$EDITION" == "lite-lxqt" ]]; then
  boot_label="Start NEXUS OS Lite (LXQt Candidate)"
elif [[ "$EDITION" == "cinnamon" || "$EDITION" == "standard" ]]; then
  boot_label="Start NEXUS OS Standard (Cinnamon)"
fi

for cfg in "$ISO_ROOT/boot/grub/grub.cfg" "$ISO_ROOT/isolinux/txt.cfg" "$ISO_ROOT/isolinux/isolinux.cfg"; do
  if [[ -w "$cfg" ]]; then
    sed -i "s/Start Linux Mint/${boot_label}/g" "$cfg" || true
  fi
done

install -d -m 0755 "$SQUASH_ROOT/usr/local/share/nexus-os/docs" "$SQUASH_ROOT/usr/local/share/nexus-os/branding" "$SQUASH_ROOT/usr/local/share/nexus-os/ui"
install -m 0644 "$REPO_ROOT/linux/branding/nexus-logo.svg" "$SQUASH_ROOT/usr/local/share/nexus-os/branding/nexus-logo.svg"
install -m 0644 "$REPO_ROOT/linux/config/wallpapers.json" "$SQUASH_ROOT/usr/local/share/nexus-os/wallpapers.json"
install -m 0644 "$REPO_ROOT/LICENSE" "$SQUASH_ROOT/usr/local/share/nexus-os/LICENSE"
install -m 0644 "$REPO_ROOT/docs/RECOVERY_AND_BOOT.md" "$SQUASH_ROOT/usr/local/share/nexus-os/docs/RECOVERY_AND_BOOT.md"

# Stage offline NEXUS OS desktop shell bundle for Quantum / offline launcher use
install -m 0644 "$REPO_ROOT/index.html" "$SQUASH_ROOT/usr/local/share/nexus-os/ui/index.html"
install -m 0644 "$REPO_ROOT/app.js" "$SQUASH_ROOT/usr/local/share/nexus-os/ui/app.js"
install -m 0644 "$REPO_ROOT/styles.css" "$SQUASH_ROOT/usr/local/share/nexus-os/ui/styles.css"
cp -a "$REPO_ROOT/apps" "$SQUASH_ROOT/usr/local/share/nexus-os/ui/"
cp -a "$REPO_ROOT/assets" "$SQUASH_ROOT/usr/local/share/nexus-os/ui/"

if [[ "$EDITION" == "lite" || "$EDITION" == "lite-i386" || "$EDITION" == "lite-arm64" ]]; then
  install -d -m 0755 "$SQUASH_ROOT/usr/local/share/nexus-os/lite" "$SQUASH_ROOT/usr/share/themes/NEXUS-Dark/openbox-3"
  cp -a "$REPO_ROOT/linux/lite/openbox" "$SQUASH_ROOT/usr/local/share/nexus-os/lite/"
  cp -a "$REPO_ROOT/linux/lite/themes" "$SQUASH_ROOT/usr/local/share/nexus-os/lite/"
  install -m 0644 "$REPO_ROOT/linux/lite/themes/NEXUS-Dark/openbox-3/themerc" "$SQUASH_ROOT/usr/share/themes/NEXUS-Dark/openbox-3/themerc"
  install -m 0644 "$REPO_ROOT/linux/lite/openbox/wallpaper.png" "$SQUASH_ROOT/usr/local/share/nexus-os/lite/wallpaper.png"
  install -m 0644 "$REPO_ROOT/docs/NEXUS_LITE.md" "$SQUASH_ROOT/usr/local/share/nexus-os/docs/NEXUS_LITE.md"
elif [[ "$EDITION" == "lite-lxqt" ]]; then
  install -d -m 0755 "$SQUASH_ROOT/usr/local/share/nexus-os/lite" "$SQUASH_ROOT/usr/local/share/nexus-os/lite-lxqt" "$SQUASH_ROOT/usr/share/themes/NEXUS-Dark/openbox-3"
  cp -a "$REPO_ROOT/linux/lite/lxqt" "$SQUASH_ROOT/usr/local/share/nexus-os/lite-lxqt/"
  cp -a "$REPO_ROOT/linux/lite/themes" "$SQUASH_ROOT/usr/local/share/nexus-os/lite/"
  install -m 0644 "$REPO_ROOT/linux/lite/themes/NEXUS-Dark/openbox-3/themerc" "$SQUASH_ROOT/usr/share/themes/NEXUS-Dark/openbox-3/themerc"
  install -m 0644 "$REPO_ROOT/linux/lite/lxqt/wallpaper-nexus-obsidian.png" "$SQUASH_ROOT/usr/local/share/nexus-os/lite/wallpaper-nexus-obsidian.png"
  install -m 0644 "$REPO_ROOT/docs/NEXUS_LITE.md" "$SQUASH_ROOT/usr/local/share/nexus-os/docs/NEXUS_LITE.md"
else
  if [[ "$EDITION" == "xfce" ]]; then
    install -d -m 0755 "$SQUASH_ROOT/usr/local/share/nexus-os/xfce"
    install -m 0644 "$REPO_ROOT/linux/xfce/nexus-dark.css" "$SQUASH_ROOT/usr/local/share/nexus-os/xfce/nexus-dark.css"
  fi
  install -d -m 0755 "$SQUASH_ROOT/usr/local/share/nexus-os/cinnamon"
  cp -a "$REPO_ROOT/linux/cinnamon/." "$SQUASH_ROOT/usr/local/share/nexus-os/cinnamon/"
fi

install -d -m 0755 "$SQUASH_ROOT/etc/skel/Desktop"
install -m 0755 "$REPO_ROOT/linux/branding/applications/nexus-installer.desktop" "$SQUASH_ROOT/etc/skel/Desktop/nexus-installer.desktop"
bash "$REPO_ROOT/linux/branding/plymouth/install-nexus-plymouth.sh" --edition "$EDITION" --root "$SQUASH_ROOT" --no-initramfs

echo "Applied NEXUS ISO branding (edition=$EDITION) into $ISO_ROOT and $SQUASH_ROOT"
