#!/usr/bin/env bash
# Select the native application available in the current NEXUS desktop edition.
# Desktop entries call this script directly so they do not depend on shell
# quoting rules inside .desktop Exec values.
set -euo pipefail

STORE_CLI="${NEXUS_STORE_CLI:-/usr/local/bin/nexus-store-cli}"
FIRSTBOOT_CLI="${NEXUS_FIRSTBOOT_CLI:-/usr/local/bin/nexus-firstboot}"
GAMING_CLI="${NEXUS_GAMING_CLI:-/usr/local/bin/nexus-gaming-cli}"
PERF_CLI="${NEXUS_PERF_CLI:-/usr/local/bin/nexus-performance-cli}"
COMPAT_CLI="${NEXUS_COMPAT_CLI:-/usr/local/bin/nexus-compat-cli}"
SECURITY_CLI="${NEXUS_SECURITY_CLI:-/usr/local/bin/nexus-security-cli}"
WALLPAPER_CLI="${NEXUS_WALLPAPER_CLI:-/usr/local/bin/nexus-wallpaper}"
INSTALLER_CLI="${NEXUS_INSTALLER_CLI:-/usr/local/bin/nexus-installer-launcher}"
USB_FLASH_CLI="${NEXUS_USB_FLASH_CLI:-/usr/local/bin/nexus-usb-flash}"

DRY_RUN=false
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN=true
  shift
fi

fail() {
  printf 'NEXUS launcher: %s\n' "$1" >&2
  exit 127
}

has() {
  command -v "$1" >/dev/null 2>&1
}

launch_app() {
  if [[ "$DRY_RUN" == true ]]; then
    printf 'Would exec:'
    printf ' %q' "$@"
    printf '\n'
    exit 0
  fi
  exec "$@"
}

run_in_terminal() {
  local target="$1"
  shift
  for app in qterminal lxterminal; do
    if has "$app"; then launch_app "$app" -e "$target" "$@"; fi
  done
  if has gnome-terminal; then launch_app gnome-terminal -- "$target" "$@"; fi
  if has xfce4-terminal; then launch_app xfce4-terminal -x "$target" "$@"; fi
  if has x-terminal-emulator; then launch_app x-terminal-emulator -e "$target" "$@"; fi
  return 1
}

run_in_terminal_wait() {
  local target="$1"
  shift
  local cmd_str shell_cmd
  printf -v cmd_str '%q ' "$target" "$@"
  shell_cmd="${cmd_str}; printf '\\nPress Enter to close...'; read -r _"
  for app in qterminal lxterminal; do
    if has "$app"; then launch_app "$app" -e sh -c "$shell_cmd"; fi
  done
  if has gnome-terminal; then launch_app gnome-terminal -- sh -c "$shell_cmd"; fi
  if has xfce4-terminal; then launch_app xfce4-terminal -x sh -c "$shell_cmd"; fi
  if has x-terminal-emulator; then launch_app x-terminal-emulator -e sh -c "$shell_cmd"; fi
  return 1
}

notify_missing_browser() {
  local context="$1"
  local detail="no supported web browser is installed — NEXUS Lite omits a preinstalled web browser to stay lightweight. Install Falkon (lightweight) or Firefox via NEXUS Store: nexus-store-cli install apt falkon"
  if [[ "$context" == "quantum" ]]; then
    detail="${detail} (Offline Quantum UI bundle: ${NEXUS_OFFLINE_UI:-/usr/local/share/nexus-os/ui/index.html}#quantum)"
  fi
  if [[ "$DRY_RUN" == true || -n "${NEXUS_LAUNCHER_HEADLESS:-}" || -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
    fail "$detail"
  fi
  local quoted_detail msg_cmd
  printf -v quoted_detail '%q' "$detail"
  msg_cmd="printf '%s\\n\\nPress Enter to close...' ${quoted_detail}; read -r _"
  for app in qterminal lxterminal; do
    if has "$app"; then exec "$app" -e sh -c "$msg_cmd"; fi
  done
  if has gnome-terminal; then exec gnome-terminal -- sh -c "$msg_cmd"; fi
  if has xfce4-terminal; then exec xfce4-terminal -x sh -c "$msg_cmd"; fi
  if has zenity; then exec zenity --info --title="NEXUS OS" --text="$detail"; fi
  if has xmessage; then exec xmessage "$detail"; fi
  fail "$detail"
}

case "${1:-}" in
  files)
    shift
    for app in nemo pcmanfm-qt pcmanfm thunar; do
      if has "$app"; then launch_app "$app" "$@"; fi
    done
    fail "no supported file manager is installed"
    ;;
  browser)
    shift
    for app in firefox firefox-esr chromium chromium-browser falkon x-www-browser; do
      if has "$app"; then launch_app "$app" "$@"; fi
    done
    notify_missing_browser browser
    ;;
  terminal)
    shift
    for app in qterminal lxterminal gnome-terminal xfce4-terminal x-terminal-emulator; do
      if has "$app"; then launch_app "$app" "$@"; fi
    done
    fail "no supported terminal emulator is installed"
    ;;
  monitor)
    shift
    for app in gnome-system-monitor qps lxtask xfce4-taskmanager; do
      if has "$app"; then launch_app "$app" "$@"; fi
    done
    fail "no supported system monitor is installed"
    ;;
  settings)
    shift
    for app in cinnamon-settings xfce4-settings-manager lxqt-config obconf-qt obconf; do
      if has "$app"; then launch_app "$app" "$@"; fi
    done
    fail "no supported settings manager is installed"
    ;;
  store)
    shift
    if has mintinstall; then launch_app mintinstall "$@"; fi
    [[ -x "$STORE_CLI" ]] || fail "NEXUS Store CLI is not installed at $STORE_CLI"
    run_in_terminal_wait "$STORE_CLI" --help || fail "no supported terminal emulator is available for NEXUS Store CLI"
    ;;
  firstboot)
    shift
    [[ -x "$FIRSTBOOT_CLI" ]] || fail "NEXUS First-Boot helper is not installed at $FIRSTBOOT_CLI"
    run_in_terminal "$FIRSTBOOT_CLI" "$@" || fail "no supported terminal emulator is available for NEXUS First-Boot"
    ;;
  gaming)
    shift
    [[ -x "$GAMING_CLI" ]] || fail "NEXUS Gaming CLI is not installed at $GAMING_CLI"
    run_in_terminal_wait "$GAMING_CLI" status || fail "no supported terminal emulator is available for NEXUS Gaming Hub"
    ;;
  security)
    shift
    [[ -x "$SECURITY_CLI" ]] || fail "NEXUS Security CLI is not installed at $SECURITY_CLI"
    run_in_terminal_wait "$SECURITY_CLI" status || fail "no supported terminal emulator is available for NEXUS Security"
    ;;
  wallpaper)
    shift
    [[ -x "$WALLPAPER_CLI" ]] || fail "NEXUS Wallpaper CLI is not installed at $WALLPAPER_CLI"
    run_in_terminal_wait "$WALLPAPER_CLI" list || fail "no supported terminal emulator is available for NEXUS Wallpaper"
    ;;
  performance)
    shift
    [[ -x "$PERF_CLI" ]] || fail "NEXUS Performance CLI is not installed at $PERF_CLI"
    run_in_terminal_wait "$PERF_CLI" overview || fail "no supported terminal emulator is available for NEXUS Performance Centre"
    ;;
  compatibility)
    shift
    [[ -x "$COMPAT_CLI" ]] || fail "NEXUS Compatibility CLI is not installed at $COMPAT_CLI"
    run_in_terminal_wait "$COMPAT_CLI" status || fail "no supported terminal emulator is available for NEXUS Compatibility Centre"
    ;;
  installer)
    shift
    [[ -x "$INSTALLER_CLI" ]] || fail "NEXUS Installer launcher is not installed at $INSTALLER_CLI"
    launch_app "$INSTALLER_CLI" --launch
    ;;
  usb-flash)
    shift
    [[ -x "$USB_FLASH_CLI" ]] || fail "NEXUS USB Flasher is not installed at $USB_FLASH_CLI"
    run_in_terminal_wait "$USB_FLASH_CLI" --list-usb || fail "no supported terminal emulator is available for NEXUS USB Flasher"
    ;;
  quantum)
    shift
    local_ui="${NEXUS_OFFLINE_UI:-/usr/local/share/nexus-os/ui/index.html}"
    target_url="file://${local_ui}#quantum"
    for app in firefox firefox-esr chromium chromium-browser falkon x-www-browser; do
      if has "$app"; then
        [[ -r "$local_ui" ]] || printf 'NEXUS launcher: warning: offline UI bundle not found at %s\n' "$local_ui" >&2
        launch_app "$app" "$target_url"
      fi
    done
    if [[ "$DRY_RUN" != true && -z "${NEXUS_LAUNCHER_HEADLESS:-}" ]] && has notify-send; then
      notify-send "NEXUS Quantum" "No web browser is installed. Install Firefox or Falkon via NEXUS Store." >/dev/null 2>&1 || true
    fi
    notify_missing_browser quantum
    ;;
  *)
    printf 'Usage: %s [--dry-run] {files|browser|terminal|monitor|settings|store|firstboot|gaming|security|wallpaper|performance|compatibility|installer|usb-flash|quantum}\n' "$0" >&2
    exit 2
    ;;
esac
