#!/usr/bin/env bash
# Provision a Debian 12 (bookworm, arm64) chroot or guest with NEXUS OS Lite ARM64 (Openbox + tint2).
# Targets 64-bit ARM64/aarch64 UEFI systems (SystemReady PCs, Raspberry Pi 4/5 with EDK2 UEFI,
# Pinebook Pro UEFI, and Apple Silicon/QEMU aarch64 VMs) while preserving ufw, unattended-upgrades,
# and NetworkManager.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd)"
LITE_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../../.." && pwd)"
MANIFEST="$LITE_DIR/manifests/lite-arm64-packages.list"

DRY_RUN=false
WITH_BROWSER=false
SKIP_UFW=false
UFW_OFFLINE=false
FORCE=false

usage() {
  cat <<'USAGE'
Usage: sudo bash linux/lite/scripts/provision-nexus-lite-arm64.sh [OPTIONS]

Provisions a Debian 12 (bookworm, arm64) chroot or host for NEXUS OS Lite ARM64
using linux-image-arm64, Openbox, tint2, PCManFM, LXTerminal, and zram-tools.

Options:
  --dry-run       Preview provisioning commands without changing the system
  --with-browser  Include optional ARM64 browser (firefox-esr)
  --skip-ufw      Do not invoke ufw enable (recommended inside chroot ISO builds)
  --ufw-offline   Configure UFW enabled + default-deny offline for chroot ISO builds
  --force         Skip OS / architecture check
  --help, -h      Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --dry-run) DRY_RUN=true; shift ;;
    --with-browser) WITH_BROWSER=true; shift ;;
    --skip-ufw) SKIP_UFW=true; shift ;;
    --ufw-offline) UFW_OFFLINE=true; shift ;;
    --force) FORCE=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

run_cmd() {
  if [[ "$DRY_RUN" == true ]]; then
    printf '[dry-run]'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

apt_retry() {
  local apt_opts=(
    -o Acquire::ForceIPv4=true
    -o Acquire::Retries=5
    -o Acquire::http::Timeout=30
    -o Acquire::https::Timeout=30
    -o Dpkg::Use-Pty=0
  )
  if [[ "$DRY_RUN" == true ]]; then
    run_cmd env DEBIAN_FRONTEND=noninteractive apt-get "$@"
    return 0
  fi
  local attempt rc=0
  for attempt in 1 2 3; do
    if command -v timeout >/dev/null 2>&1; then
      if timeout --kill-after=30 900 env DEBIAN_FRONTEND=noninteractive apt-get "${apt_opts[@]}" "$@"; then
        return 0
      fi
    elif env DEBIAN_FRONTEND=noninteractive apt-get "${apt_opts[@]}" "$@"; then
      return 0
    fi
    rc=$?
    if (( attempt < 3 )); then
      env DEBIAN_FRONTEND=noninteractive dpkg --configure -a >/dev/null 2>&1 || true
      sleep $(( attempt * 10 ))
    fi
  done
  return "$rc"
}

if [[ "$DRY_RUN" == false && "$(id -u)" -ne 0 ]]; then
  echo 'Run provision-nexus-lite-arm64.sh as root (sudo) or pass --dry-run.' >&2
  exit 1
fi

if [[ "$DRY_RUN" == false && "$FORCE" == false ]]; then
  if [[ -r /etc/os-release ]] && ! grep -Eq '^ID=debian$' /etc/os-release; then
    echo 'Expected Debian bookworm (arm64) rootfs; pass --force to override.' >&2
    exit 1
  fi
  if command -v dpkg >/dev/null 2>&1 && [[ "$(dpkg --print-architecture)" != "arm64" ]]; then
    echo 'Expected arm64 architecture rootfs; pass --force to override.' >&2
    exit 1
  fi
fi

packages=()
while IFS=':' read -r cat pkg; do
  [[ -z "${cat:-}" || "$cat" == \#* ]] && continue
  pkg="${pkg%%[[:space:]]*}"
  case "$cat" in
    core|desktop|nexus) packages+=("$pkg") ;;
    optional) [[ "$WITH_BROWSER" == true && "$pkg" == "firefox-esr" ]] && packages+=("$pkg") ;;
  esac
done < "$MANIFEST"

if [[ "$DRY_RUN" == true ]]; then
  echo '[dry-run] Write Debian 12 bookworm APT sources (main contrib non-free non-free-firmware)'
else
  cat > /etc/apt/sources.list <<'APT'
deb http://deb.debian.org/debian bookworm main contrib non-free non-free-firmware
deb http://deb.debian.org/debian bookworm-updates main contrib non-free non-free-firmware
deb http://security.debian.org/debian-security bookworm-security main contrib non-free non-free-firmware
APT
  printf 'nexus-live\n' > /etc/hostname
  cat > /etc/hosts <<'HOSTS'
127.0.0.1 localhost
127.0.1.1 nexus-live
::1       localhost ip6-localhost ip6-loopback
HOSTS
fi

apt_retry update
apt_retry install -y --no-install-recommends "${packages[@]}"

if [[ "$DRY_RUN" == true ]]; then
  echo '[dry-run] Opportunistically install ARM64 non-free-firmware Wi-Fi/SoC blobs (firmware-brcm80211 firmware-realtek firmware-iwlwifi firmware-atheros firmware-qcom-soc firmware-misc-nonfree)'
else
  for fw_pkg in firmware-brcm80211 firmware-realtek firmware-iwlwifi firmware-atheros firmware-qcom-soc firmware-misc-nonfree; do
    if apt-cache show "$fw_pkg" >/dev/null 2>&1; then
      apt_retry install -y --no-install-recommends "$fw_pkg" || true
    fi
  done
  if [[ -f /etc/locale.gen ]]; then
    sed -i 's/^# *en_US\.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen || true
    locale-gen en_US.UTF-8 >/dev/null 2>&1 || true
    printf 'LANG=en_US.UTF-8\n' > /etc/default/locale
  fi
fi

run_cmd install -d -m 0755 /usr/local/share/nexus-os/lite /usr/local/share/nexus-os/branding /usr/local/share/nexus-os/hardware /usr/local/share/nexus-os/docs /usr/local/share/applications /usr/local/bin /etc/lightdm/lightdm.conf.d /etc/systemd/user /etc/systemd/user/default.target.wants /etc/live/config.conf.d
run_cmd install -m 0755 "$LITE_DIR/apply-nexus-lite.sh" /usr/local/bin/nexus-apply-lite
run_cmd install -m 0755 "$LITE_DIR/configure-zram.sh" /usr/local/bin/nexus-configure-zram
run_cmd install -m 0755 "$LITE_DIR/memory-audit.sh" /usr/local/bin/nexus-memory-audit
run_cmd install -m 0755 "$LITE_DIR/nexus-lite-install.sh" /usr/local/bin/nexus-lite-install
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-install-preflight.sh" /usr/local/bin/nexus-install-preflight
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-installer-launcher.sh" /usr/local/bin/nexus-installer-launcher
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-disk-install.sh" /usr/local/bin/nexus-disk-install
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-recovery.sh" /usr/local/bin/nexus-recovery
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-usb-flash.sh" /usr/local/bin/nexus-usb-flash
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-lite-wizard.sh" /usr/local/bin/nexus-lite-wizard
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-chromebook-setup.sh" /usr/local/bin/nexus-chromebook-setup
run_cmd install -m 0644 "$REPO_ROOT/docs/RECOVERY_AND_BOOT.md" /usr/local/share/nexus-os/docs/RECOVERY_AND_BOOT.md
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-hw-inventory.sh" /usr/local/bin/nexus-hw-inventory
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-hw-diagnostics.sh" /usr/local/bin/nexus-hw-diagnostics
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-hw-qualify.sh" /usr/local/bin/nexus-hw-qualify
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-browser-qualify.sh" /usr/local/bin/nexus-browser-qualify
run_cmd install -m 0755 "$REPO_ROOT/linux/security/nexus-security-audit.sh" /usr/local/bin/nexus-security-audit
run_cmd install -m 0755 "$REPO_ROOT/linux/branding/nexus-launch-app.sh" /usr/local/bin/nexus-launch-app
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-firstboot.sh" /usr/local/bin/nexus-firstboot
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-store-cli.sh" /usr/local/bin/nexus-store-cli
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-security-cli.sh" /usr/local/bin/nexus-security-cli
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-gaming-cli.sh" /usr/local/bin/nexus-gaming-cli
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-performance-cli.sh" /usr/local/bin/nexus-performance-cli
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-compat-cli.sh" /usr/local/bin/nexus-compat-cli
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-control-centre-cli.sh" /usr/local/bin/nexus-control-centre
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-wallpaper-cli.sh" /usr/local/bin/nexus-wallpaper
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-system-bridge.py" /usr/local/bin/nexus-system-bridge
run_cmd install -m 0644 "$REPO_ROOT/linux/mint/nexus-system-bridge.service" /etc/systemd/user/nexus-system-bridge.service
run_cmd ln -sf ../nexus-system-bridge.service /etc/systemd/user/default.target.wants/nexus-system-bridge.service
run_cmd install -m 0644 "$REPO_ROOT/linux/hardware/hw-compatibility-db.json" /usr/local/share/nexus-os/hardware/hw-compatibility-db.json
run_cmd install -m 0644 "$REPO_ROOT/linux/test/nexus-browser-bench.py" /usr/local/share/nexus-os/hardware/nexus-browser-bench.py
run_cmd install -m 0644 "$REPO_ROOT/linux/branding/nexus-logo.svg" /usr/local/share/nexus-os/branding/nexus-logo.svg
run_cmd install -m 0644 "$REPO_ROOT/linux/config/wallpapers.json" /usr/local/share/nexus-os/wallpapers.json
run_cmd install -m 0644 "$LITE_DIR/openbox/wallpaper.png" /usr/local/share/nexus-os/lite/wallpaper.png
run_cmd cp -a "$LITE_DIR/openbox" /usr/local/share/nexus-os/lite/
run_cmd cp -a "$LITE_DIR/themes" /usr/local/share/nexus-os/lite/
run_cmd install -d -m 0755 /usr/share/themes/NEXUS-Dark/openbox-3 /etc/skel/.themes/NEXUS-Dark/openbox-3
run_cmd install -m 0644 "$LITE_DIR/themes/NEXUS-Dark/openbox-3/themerc" /usr/share/themes/NEXUS-Dark/openbox-3/themerc
run_cmd install -m 0644 "$LITE_DIR/themes/NEXUS-Dark/openbox-3/themerc" /etc/skel/.themes/NEXUS-Dark/openbox-3/themerc
run_cmd install -d -m 0755 /usr/local/share/nexus-os/ui
run_cmd install -m 0644 "$REPO_ROOT/index.html" /usr/local/share/nexus-os/ui/index.html
run_cmd install -m 0644 "$REPO_ROOT/app.js" /usr/local/share/nexus-os/ui/app.js
run_cmd install -m 0644 "$REPO_ROOT/styles.css" /usr/local/share/nexus-os/ui/styles.css
run_cmd cp -a "$REPO_ROOT/apps" /usr/local/share/nexus-os/ui/
run_cmd cp -a "$REPO_ROOT/assets" /usr/local/share/nexus-os/ui/

for desktop_file in "$REPO_ROOT"/linux/branding/applications/*.desktop; do
  [[ -f "$desktop_file" ]] || continue
  run_cmd install -m 0644 "$desktop_file" "/usr/local/share/applications/${desktop_file##*/}"
done
run_cmd install -d -m 0755 /etc/xdg/autostart
run_cmd install -m 0644 "$REPO_ROOT/linux/branding/nexus-firstboot.desktop" /etc/xdg/autostart/nexus-firstboot.desktop

run_cmd install -d -m 0755 /etc/skel/.config/openbox /etc/skel/.config/tint2 /etc/skel/.config/autostart /etc/skel/.config/nexus-os /etc/xdg/openbox /etc/xdg/tint2
run_cmd install -m 0644 "$LITE_DIR/openbox/rc.xml" /etc/skel/.config/openbox/rc.xml
run_cmd install -m 0644 "$LITE_DIR/openbox/menu.xml" /etc/skel/.config/openbox/menu.xml
run_cmd install -m 0755 "$LITE_DIR/openbox/autostart" /etc/skel/.config/openbox/autostart
run_cmd install -m 0644 "$LITE_DIR/openbox/tint2rc" /etc/skel/.config/tint2/tint2rc
run_cmd install -m 0644 "$LITE_DIR/openbox/rc.xml" /etc/xdg/openbox/rc.xml
run_cmd install -m 0644 "$LITE_DIR/openbox/menu.xml" /etc/xdg/openbox/menu.xml
run_cmd install -m 0755 "$LITE_DIR/openbox/autostart" /etc/xdg/openbox/autostart
run_cmd install -m 0644 "$LITE_DIR/openbox/tint2rc" /etc/xdg/tint2/tint2rc

if [[ "$DRY_RUN" == true ]]; then
  echo '[dry-run] Configure Debian live-config (nexus live user), Adwaita dark GTK theme, LightDM Openbox session, zramswap, UFW, /etc/nexus-os-release, and initramfs'
else
  cat > /etc/live/config.conf.d/nexus-live.conf <<'LIVE'
LIVE_USERNAME="nexus"
LIVE_USER_FULLNAME="NEXUS Live"
LIVE_HOSTNAME="nexus-live"
LIVE_USER_DEFAULT_GROUPS="audio cdrom dip floppy video plugdev netdev sudo"
LIVE
  chmod 0644 /etc/live/config.conf.d/nexus-live.conf
  install -d -m 0750 /etc/sudoers.d
  printf 'nexus ALL=(ALL) NOPASSWD: ALL\n' > /etc/sudoers.d/nexus-live
  chmod 0440 /etc/sudoers.d/nexus-live

  printf 'profile=lite-512\n' > /etc/skel/.config/nexus-os/lite-profile
  chmod 0644 /etc/skel/.config/nexus-os/lite-profile
  install -d -m 0755 /etc/skel/.config/gtk-3.0 /etc/skel/.config/lxterminal
  cat > /etc/skel/.config/gtk-3.0/settings.ini <<'GTK3'
[Settings]
gtk-application-prefer-dark-theme=1
gtk-theme-name=Adwaita
gtk-icon-theme-name=Adwaita
GTK3
  chmod 0644 /etc/skel/.config/gtk-3.0/settings.ini
  cat > /etc/skel/.gtkrc-2.0 <<'GTK2'
gtk-theme-name="Adwaita"
gtk-icon-theme-name="Adwaita"
GTK2
  chmod 0644 /etc/skel/.gtkrc-2.0
  cat > /etc/skel/.config/lxterminal/lxterminal.conf <<'LXT'
[general]
fontname=Monospace 10
bgcolor=#0d1424
fgcolor=#eef4ff
LXT
  chmod 0644 /etc/skel/.config/lxterminal/lxterminal.conf

  cat > /etc/lightdm/lightdm.conf.d/90-nexus-lite.conf <<'DM'
[Seat:*]
user-session=openbox
autologin-session=openbox
DM
  chmod 0644 /etc/lightdm/lightdm.conf.d/90-nexus-lite.conf

  cat > /etc/lightdm/lightdm.conf.d/live-autologin.conf <<'AUTOLOGIN'
[Seat:*]
autologin-user=nexus
autologin-user-timeout=0
autologin-session=openbox
AUTOLOGIN
  chmod 0644 /etc/lightdm/lightdm.conf.d/live-autologin.conf

  install -d -m 0755 /etc/systemd/system/lightdm.service.d
  cat > /etc/systemd/system/lightdm.service.d/10-nexus-live-config.conf <<'DMWAIT'
[Unit]
After=live-config.service nexus-live-user-fallback.service
Wants=live-config.service nexus-live-user-fallback.service
DMWAIT
  chmod 0644 /etc/systemd/system/lightdm.service.d/10-nexus-live-config.conf

  cat > /etc/systemd/system/nexus-live-user-fallback.service <<'LIVEUSER'
[Unit]
Description=Ensure NEXUS live user exists before LightDM starts
After=live-config.service systemd-user-sessions.service
Before=lightdm.service display-manager.service
ConditionPathExists=/etc/live/config.conf.d/nexus-live.conf

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/sh -c 'if ! id -u nexus >/dev/null 2>&1; then useradd -m -s /bin/bash -G audio,cdrom,dip,video,plugdev,netdev,sudo -c "NEXUS Live" nexus && passwd -d nexus; fi; install -d -m 0755 -o nexus -g nexus /home/nexus; cp -a /etc/skel/. /home/nexus/ 2>/dev/null || true; chown -R nexus:nexus /home/nexus'

[Install]
WantedBy=multi-user.target
LIVEUSER
  chmod 0644 /etc/systemd/system/nexus-live-user-fallback.service
  if command -v systemctl >/dev/null 2>&1; then
    systemctl enable nexus-live-user-fallback.service >/dev/null 2>&1 || true
  fi

  if [[ -f /etc/lightdm/lightdm-gtk-greeter.conf ]]; then
    cat > /etc/lightdm/lightdm-gtk-greeter.conf <<'GREETER'
[greeter]
theme-name=Adwaita
icon-theme-name=Adwaita
background=#0d1424
GREETER
  fi

  if [[ "$SKIP_UFW" == true || "$UFW_OFFLINE" == true ]]; then
    cat > /etc/default/zramswap <<'CFG'
ALGO=zstd
PERCENT=50
PRIORITY=100
CFG
    if command -v systemctl >/dev/null 2>&1; then
      systemctl enable zramswap.service >/dev/null 2>&1 || true
      systemctl enable NetworkManager.service >/dev/null 2>&1 || true
    fi
    if [[ "$UFW_OFFLINE" == true ]]; then
      if [[ -f /etc/ufw/ufw.conf ]]; then
        sed -i 's/^ENABLED=.*/ENABLED=yes/' /etc/ufw/ufw.conf
      fi
      if [[ -f /etc/default/ufw ]]; then
        sed -i 's/^DEFAULT_INPUT_POLICY=.*/DEFAULT_INPUT_POLICY="DROP"/; s/^DEFAULT_OUTPUT_POLICY=.*/DEFAULT_OUTPUT_POLICY="ACCEPT"/; s/^DEFAULT_FORWARD_POLICY=.*/DEFAULT_FORWARD_POLICY="DROP"/' /etc/default/ufw
      fi
      if command -v systemctl >/dev/null 2>&1; then
        systemctl enable ufw.service >/dev/null 2>&1 || true
      fi
    fi
  else
    bash "$LITE_DIR/configure-zram.sh" enable
    if command -v ufw >/dev/null 2>&1; then
      ufw default deny incoming || true
      ufw default allow outgoing || true
      ufw --force enable || true
    fi
  fi

  cat > /etc/nexus-os-release <<'META'
NEXUS_NAME="NEXUS OS Lite ARM64"
NEXUS_EDITION="lite-arm64"
NEXUS_BASE_DISTRO="debian"
NEXUS_BASE_CODENAME="bookworm"
NEXUS_DESKTOP="openbox"
NEXUS_ARCH="arm64"
META
  chmod 0644 /etc/nexus-os-release

  if [[ -d /etc/sysctl.d ]]; then
    printf 'vm.swappiness=100\n' > /etc/sysctl.d/99-nexus-lite.conf
    chmod 0644 /etc/sysctl.d/99-nexus-lite.conf
  fi

  bash "$REPO_ROOT/linux/branding/plymouth/install-nexus-plymouth.sh" --edition lite-arm64 --no-initramfs
  if command -v setupcon >/dev/null 2>&1; then
    setupcon --save-only >/dev/null 2>&1 || true
  fi
  install -d -m 0755 /etc/systemd/system/console-setup.service.d
  cat > /etc/systemd/system/console-setup.service.d/nexus-before-plymouth.conf <<'EOF'
[Unit]
Before=plymouth-start.service display-manager.service

[Service]
ExecCondition=/bin/sh -c '! plymouth --ping 2>/dev/null'
EOF
  update-initramfs -u -k all
fi

echo 'NEXUS OS Lite ARM64 (Debian 12 bookworm arm64) provisioning completed.'
