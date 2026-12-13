#!/usr/bin/env bash
# Install and activate the edition-specific NEXUS OS Plymouth boot splash theme.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
EDITION=""
TARGET_ROOT="/"
DRY_RUN=false
UPDATE_INITRAMFS=true

usage() {
  cat <<'USAGE'
Usage: bash linux/branding/plymouth/install-nexus-plymouth.sh --edition NAME [OPTIONS]

Maps each of the 6 NEXUS OS editions to its dedicated Plymouth theme:
  cinnamon / standard -> nexus-horizon-dawn
  xfce                -> nexus-single-stroke
  lite-lxqt           -> nexus-obsidian-prism
  lite                -> nexus-lite-telemetry
  lite-i386           -> nexus-amber-phosphor
  lite-arm64          -> nexus-silicon-pulse

Options:
  --edition NAME    cinnamon | standard | xfce | lite-lxqt | lite | lite-i386 | lite-arm64
  --root PATH       Target rootfs directory (default: /)
  --no-initramfs    Skip update-initramfs after selecting theme
  --dry-run         Print planned Plymouth install actions without writing
  --help, -h        Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --edition) [[ $# -ge 2 ]] || { echo '--edition requires a value' >&2; exit 2; }; EDITION="$2"; shift 2 ;;
    --root) [[ $# -ge 2 ]] || { echo '--root requires a path' >&2; exit 2; }; TARGET_ROOT="$2"; shift 2 ;;
    --no-initramfs) UPDATE_INITRAMFS=false; shift ;;
    --dry-run) DRY_RUN=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

case "$EDITION" in
  cinnamon|standard) THEME="nexus-horizon-dawn" ;;
  xfce) THEME="nexus-single-stroke" ;;
  lite-lxqt) THEME="nexus-obsidian-prism" ;;
  lite) THEME="nexus-lite-telemetry" ;;
  lite-i386) THEME="nexus-amber-phosphor" ;;
  lite-arm64) THEME="nexus-silicon-pulse" ;;
  *)
    printf 'Unsupported --edition for Plymouth: %s\n' "${EDITION:-<empty>}" >&2
    exit 2
    ;;
esac

THEME_SRC="$SCRIPT_DIR/$THEME"
[[ -d "$THEME_SRC" && -r "$THEME_SRC/${THEME}.plymouth" && -r "$THEME_SRC/${THEME}.script" ]] || {
  printf 'Missing Plymouth theme directory: %s\n' "$THEME_SRC" >&2
  exit 1
}

TARGET_ROOT="${TARGET_ROOT%/}"
[[ -n "$TARGET_ROOT" ]] || TARGET_ROOT="/"
if [[ "$TARGET_ROOT" == "/" ]]; then
  themes_dst="/usr/share/plymouth/themes"
  ply_conf="/etc/plymouth/plymouthd.conf"
else
  themes_dst="$TARGET_ROOT/usr/share/plymouth/themes"
  ply_conf="$TARGET_ROOT/etc/plymouth/plymouthd.conf"
fi

if [[ "$DRY_RUN" == true ]]; then
  printf '[dry-run] Install Plymouth theme %s (edition=%s) into %s/%s\n' "$THEME" "$EDITION" "$themes_dst" "$THEME"
  printf '[dry-run] Configure %s (Theme=%s, ShowDelay=0)\n' "$ply_conf" "$THEME"
  if [[ "$TARGET_ROOT" == "/" && "$UPDATE_INITRAMFS" == true ]]; then
    echo '[dry-run] Run update-alternatives + plymouth-set-default-theme + update-initramfs -u -k all'
  fi
  exit 0
fi

install -d -m 0755 "$themes_dst/$THEME" "$(dirname "$ply_conf")"
cp -a "$THEME_SRC/." "$themes_dst/$THEME/"
chmod 0644 "$themes_dst/$THEME"/*

cat > "$ply_conf" <<CONF
[Daemon]
Theme=${THEME}
ShowDelay=0
DeviceTimeout=8
CONF
chmod 0644 "$ply_conf"

if [[ "$TARGET_ROOT" == "/" ]]; then
  plymouth_file="/usr/share/plymouth/themes/$THEME/${THEME}.plymouth"
  if command -v update-alternatives >/dev/null 2>&1; then
    update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth "$plymouth_file" 200 >/dev/null 2>&1 || true
    update-alternatives --set default.plymouth "$plymouth_file" >/dev/null 2>&1 || true
  fi
  if command -v plymouth-set-default-theme >/dev/null 2>&1; then
    plymouth-set-default-theme "$THEME" >/dev/null 2>&1 || true
  fi
  if [[ "$UPDATE_INITRAMFS" == true ]] && command -v update-initramfs >/dev/null 2>&1; then
    update-initramfs -u -k all || true
  fi
fi

printf 'Installed and configured NEXUS Plymouth theme %s (edition=%s)\n' "$THEME" "$EDITION"
