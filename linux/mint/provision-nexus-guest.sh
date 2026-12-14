#!/usr/bin/env bash
# Provision a booted Linux Mint 22.3 Xfce guest with NEXUS OS baseline security,
# curated packages, branding assets, and user-space helper scripts.
# Does not build an ISO or touch Chromebook firmware.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
SYSTEM_CONF="${NEXUS_SYSTEM_CONF:-$REPO_ROOT/linux/config/nexus-system.conf}"
PKG_MANIFEST="${NEXUS_PKG_MANIFEST:-$REPO_ROOT/linux/config/mint-packages.list}"

DRY_RUN=false
WITH_GAMING=false
WITH_DEV=false
WITH_OPTIONAL=false
SKIP_UFW=false
UFW_OFFLINE=false
AUTOSTART_FIRSTBOOT=false
FORCE_DISTRO=false
PREFIX_DIR="/usr/local"

usage() {
  cat <<'USAGE'
Usage: sudo bash linux/mint/provision-nexus-guest.sh [OPTIONS]

Provisions an installed Linux Mint 22.3 Xfce (Ubuntu Noble) system with NEXUS OS
security defaults (UFW firewall, unattended-upgrades), curated packages, branding
assets, and helper scripts under /usr/local. Keeps Mint's /etc/os-release and
signed APT repositories intact.

Options:
  --dry-run              Print planned steps without modifying the system
  --with-gaming          Include optional Vulkan/GameMode/steam-installer packages
  --with-dev             Include optional development packages (git, build-essential, python3)
  --with-optional        Include optional desktop applications
  --skip-ufw             Do not alter UFW firewall state
  --ufw-offline          Configure UFW enabled + default-deny offline for chroot ISO builds
  --autostart-firstboot  Install /etc/xdg/autostart/nexus-firstboot.desktop
  --force                Skip Linux Mint / Ubuntu Noble OS verification check
  --help, -h             Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --dry-run) DRY_RUN=true; shift ;;
    --with-gaming) WITH_GAMING=true; shift ;;
    --with-dev) WITH_DEV=true; shift ;;
    --with-optional) WITH_OPTIONAL=true; shift ;;
    --skip-ufw) SKIP_UFW=true; shift ;;
    --ufw-offline) UFW_OFFLINE=true; shift ;;
    --autostart-firstboot) AUTOSTART_FIRSTBOOT=true; shift ;;
    --force) FORCE_DISTRO=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -r "$SYSTEM_CONF" ]] || { printf 'Missing config: %s\n' "$SYSTEM_CONF" >&2; exit 1; }
[[ -r "$PKG_MANIFEST" ]] || { printf 'Missing package manifest: %s\n' "$PKG_MANIFEST" >&2; exit 1; }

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
    -o Acquire::ftp::Timeout=30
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
  echo 'Run provision-nexus-guest.sh as root (via sudo) or pass --dry-run to preview.' >&2
  exit 1
fi

os_id="unknown"
os_codename="unknown"
if [[ -r /etc/os-release ]]; then
  while IFS='=' read -r key val; do
    val="${val%\"}"
    val="${val#\"}"
    case "$key" in
      ID) os_id="$val" ;;
      UBUNTU_CODENAME|VERSION_CODENAME)
        if [[ "$os_codename" == "unknown" ]]; then
          os_codename="$val"
        fi
        ;;
    esac
  done < /etc/os-release
fi

if [[ "$DRY_RUN" == false && "$FORCE_DISTRO" == false ]]; then
  if [[ "$os_id" != "linuxmint" && "$os_id" != "ubuntu" ]]; then
    printf 'Unsupported host OS (%s). Expected Linux Mint 22.3 / Ubuntu Noble; pass --force to override.\n' "$os_id" >&2
    exit 1
  fi
fi

packages=()
while IFS=':' read -r section pkg; do
  [[ -z "${section:-}" || "$section" == \#* ]] && continue
  pkg="${pkg%%[[:space:]]*}"
  [[ -n "$pkg" ]] || continue
  case "$section" in
    core|desktop|nexus) packages+=("$pkg") ;;
    gaming)
      if [[ "$WITH_GAMING" == true ]]; then
        packages+=("$pkg")
      fi
      ;;
    development)
      if [[ "$WITH_DEV" == true ]]; then
        packages+=("$pkg")
      fi
      ;;
    optional)
      if [[ "$WITH_OPTIONAL" == true ]]; then
        packages+=("$pkg")
      fi
      ;;
    *)
      printf 'Unknown package category in %s: %s\n' "$PKG_MANIFEST" "$section" >&2
      exit 1
      ;;
  esac
done < "$PKG_MANIFEST"

if ((${#packages[@]} == 0)); then
  echo 'No packages selected from manifest.' >&2
  exit 1
fi

echo "Provisioning NEXUS OS Mint baseline (host=$os_id, codename=$os_codename, gaming=$WITH_GAMING, dev=$WITH_DEV)"

apt_retry update
apt_retry install -y --no-install-recommends "${packages[@]}"

if [[ "$DRY_RUN" == true ]]; then
  echo '[dry-run] Enable i386 multiarch and opportunistically install wine32:i386 + winetricks + Flathub remote'
else
  if command -v dpkg >/dev/null 2>&1 && [[ "$(dpkg --print-architecture)" == "amd64" ]]; then
    if ! dpkg --print-foreign-architectures | grep -qx 'i386'; then
      dpkg --add-architecture i386 || true
      apt_retry update || true
    fi
    for compat_pkg in wine32:i386 winetricks; do
      if apt-cache show "$compat_pkg" >/dev/null 2>&1; then
        apt_retry install -y --no-install-recommends "$compat_pkg" || true
      fi
    done
  fi
  if command -v flatpak >/dev/null 2>&1; then
    timeout 15 flatpak remote-add --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo >/dev/null 2>&1 || true
  fi
fi

if [[ "$UFW_OFFLINE" == true ]]; then
  if [[ "$DRY_RUN" == true ]]; then
    echo '[dry-run] Configure offline UFW (/etc/ufw/ufw.conf ENABLED=yes, /etc/default/ufw DROP incoming, enable ufw.service) and zram-tools (zstd)'
  else
    if [[ -f /etc/ufw/ufw.conf ]]; then
      sed -i 's/^ENABLED=.*/ENABLED=yes/' /etc/ufw/ufw.conf
    fi
    if [[ -f /etc/default/ufw ]]; then
      sed -i 's/^DEFAULT_INPUT_POLICY=.*/DEFAULT_INPUT_POLICY="DROP"/; s/^DEFAULT_OUTPUT_POLICY=.*/DEFAULT_OUTPUT_POLICY="ACCEPT"/; s/^DEFAULT_FORWARD_POLICY=.*/DEFAULT_FORWARD_POLICY="DROP"/' /etc/default/ufw
    fi
    if command -v systemctl >/dev/null 2>&1; then
      systemctl enable ufw.service >/dev/null 2>&1 || true
    fi
    if [[ -d /etc/default ]]; then
      cat > /etc/default/zramswap <<'CFG'
ALGO=zstd
PERCENT=50
PRIORITY=100
CFG
      if command -v systemctl >/dev/null 2>&1; then
        systemctl enable zramswap.service >/dev/null 2>&1 || true
      fi
    fi
  fi
elif [[ "$SKIP_UFW" == false ]]; then
  run_cmd ufw default deny incoming
  run_cmd ufw default allow outgoing
  run_cmd ufw --force enable
  if [[ "$DRY_RUN" == false && -d /etc/default ]]; then
    cat > /etc/default/zramswap <<'CFG'
ALGO=zstd
PERCENT=50
PRIORITY=100
CFG
    if command -v systemctl >/dev/null 2>&1; then
      systemctl enable --now zramswap.service >/dev/null 2>&1 || true
    fi
  fi
fi

share_dir="$PREFIX_DIR/share/nexus-os"
bin_dir="$PREFIX_DIR/bin"

run_cmd install -d -m 0755 "$share_dir" "$share_dir/xfce" "$share_dir/cinnamon" "$share_dir/config" "$share_dir/branding" "$share_dir/docs" "$share_dir/hardware" "$share_dir/ui" "$bin_dir" /usr/local/share/applications
run_cmd install -m 0644 "$REPO_ROOT/index.html" "$share_dir/ui/index.html"
run_cmd install -m 0644 "$REPO_ROOT/app.js" "$share_dir/ui/app.js"
run_cmd install -m 0644 "$REPO_ROOT/styles.css" "$share_dir/ui/styles.css"
run_cmd cp -a "$REPO_ROOT/apps" "$share_dir/ui/"
run_cmd cp -a "$REPO_ROOT/assets" "$share_dir/ui/"
run_cmd install -m 0644 "$REPO_ROOT/linux/xfce/nexus-dark.css" "$share_dir/xfce/nexus-dark.css"
run_cmd install -m 0644 "$REPO_ROOT/linux/config/wallpapers.json" "$share_dir/wallpapers.json"
run_cmd install -m 0644 "$REPO_ROOT/linux/cinnamon/themes.json" "$share_dir/cinnamon/themes.json"
run_cmd install -m 0644 "$REPO_ROOT/linux/cinnamon/wallpapers.json" "$share_dir/cinnamon/wallpapers.json"
run_cmd install -m 0644 "$REPO_ROOT/linux/cinnamon/cinnamon-base.css" "$share_dir/cinnamon/cinnamon-base.css"
run_cmd install -m 0644 "$REPO_ROOT/linux/cinnamon/gtk3-base.css" "$share_dir/cinnamon/gtk3-base.css"
run_cmd install -m 0755 "$REPO_ROOT/linux/cinnamon/apply-nexus-cinnamon.sh" "$share_dir/cinnamon/apply-nexus-cinnamon.sh"
run_cmd install -m 0644 "$REPO_ROOT/linux/branding/nexus-logo.svg" "$share_dir/branding/nexus-logo.svg"
run_cmd install -m 0644 "$SYSTEM_CONF" "$share_dir/config/nexus-system.conf"
run_cmd install -m 0644 "$REPO_ROOT/LICENSE" "$share_dir/LICENSE"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/apply-nexus-xfce.sh" "$bin_dir/nexus-apply-xfce"
run_cmd ln -sf "$share_dir/cinnamon/apply-nexus-cinnamon.sh" "$bin_dir/nexus-apply-cinnamon"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/measure-footprint.sh" "$bin_dir/nexus-measure-footprint"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-panel-status.sh" "$bin_dir/nexus-panel-status"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-control-centre-cli.sh" "$bin_dir/nexus-control-centre"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-wallpaper-cli.sh" "$bin_dir/nexus-wallpaper"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/madoo-qualify-report.sh" "$bin_dir/nexus-qualify-report"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-firstboot.sh" "$bin_dir/nexus-firstboot"
run_cmd install -m 0755 "$REPO_ROOT/linux/branding/nexus-launch-app.sh" "$bin_dir/nexus-launch-app"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-store-cli.sh" "$bin_dir/nexus-store-cli"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-security-cli.sh" "$bin_dir/nexus-security-cli"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-gaming-cli.sh" "$bin_dir/nexus-gaming-cli"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-performance-cli.sh" "$bin_dir/nexus-performance-cli"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-compat-cli.sh" "$bin_dir/nexus-compat-cli"
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-install-preflight.sh" "$bin_dir/nexus-install-preflight"
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-installer-launcher.sh" "$bin_dir/nexus-installer-launcher"
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-disk-install.sh" "$bin_dir/nexus-disk-install"
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-recovery.sh" "$bin_dir/nexus-recovery"
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-usb-flash.sh" "$bin_dir/nexus-usb-flash"
run_cmd install -m 0755 "$REPO_ROOT/linux/installer/nexus-lite-wizard.sh" "$bin_dir/nexus-lite-wizard"
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-chromebook-setup.sh" "$bin_dir/nexus-chromebook-setup"
run_cmd install -m 0644 "$REPO_ROOT/docs/RECOVERY_AND_BOOT.md" "$share_dir/docs/RECOVERY_AND_BOOT.md"
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-hw-inventory.sh" "$bin_dir/nexus-hw-inventory"
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-hw-diagnostics.sh" "$bin_dir/nexus-hw-diagnostics"
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-hw-qualify.sh" "$bin_dir/nexus-hw-qualify"
run_cmd install -m 0755 "$REPO_ROOT/linux/hardware/nexus-browser-qualify.sh" "$bin_dir/nexus-browser-qualify"
run_cmd install -m 0755 "$REPO_ROOT/linux/security/nexus-security-audit.sh" "$bin_dir/nexus-security-audit"
run_cmd install -m 0644 "$REPO_ROOT/linux/hardware/hw-compatibility-db.json" "$share_dir/hardware/hw-compatibility-db.json"
run_cmd install -m 0644 "$REPO_ROOT/linux/test/nexus-browser-bench.py" "$share_dir/hardware/nexus-browser-bench.py"
run_cmd install -m 0755 "$REPO_ROOT/linux/mint/nexus-system-bridge.py" "$bin_dir/nexus-system-bridge"
run_cmd install -d -m 0755 /etc/systemd/user /etc/systemd/user/default.target.wants
run_cmd install -m 0644 "$REPO_ROOT/linux/mint/nexus-system-bridge.service" /etc/systemd/user/nexus-system-bridge.service
run_cmd ln -sf ../nexus-system-bridge.service /etc/systemd/user/default.target.wants/nexus-system-bridge.service

for desktop_file in "$REPO_ROOT"/linux/branding/applications/*.desktop; do
  [[ -f "$desktop_file" ]] || continue
  run_cmd install -m 0644 "$desktop_file" "/usr/local/share/applications/${desktop_file##*/}"
done

if [[ "$DRY_RUN" == true ]]; then
  printf '[dry-run] Write /etc/nexus-os-release (preserving /etc/os-release) and stage edition desktop dark defaults\n'
  bash "$REPO_ROOT/linux/branding/plymouth/install-nexus-plymouth.sh" --edition xfce --dry-run
else
  detected_de="xfce"
  if command -v cinnamon-session >/dev/null 2>&1; then
    detected_de="cinnamon"
  fi
  cat > /etc/nexus-os-release <<META
NEXUS_NAME="NEXUS OS"
NEXUS_EDITION="$detected_de"
NEXUS_BASE_DISTRO="$os_id"
NEXUS_BASE_CODENAME="$os_codename"
NEXUS_DESKTOP="$detected_de"
NEXUS_GAMING_PROVISIONED="$WITH_GAMING"
NEXUS_DEV_PROVISIONED="$WITH_DEV"
META
  chmod 0644 /etc/nexus-os-release
  ply_flags=(--edition "$detected_de")
  [[ "$UFW_OFFLINE" == true ]] && ply_flags+=(--no-initramfs)
  bash "$REPO_ROOT/linux/branding/plymouth/install-nexus-plymouth.sh" "${ply_flags[@]}"

  if [[ "$detected_de" == "cinnamon" ]]; then
    install -d -m 0755 /etc/dconf/profile /etc/dconf/db/local.d
    if [[ ! -f /etc/dconf/profile/user ]]; then
      printf 'user-db:user\nsystem-db:local\n' > /etc/dconf/profile/user
      chmod 0644 /etc/dconf/profile/user
    fi
    cat > /etc/dconf/db/local.d/00-nexus-cinnamon <<'DCONF'
[org/cinnamon/desktop/interface]
gtk-theme='Mint-Y-Dark-Sand'

[org/cinnamon/desktop/wm/preferences]
theme='Mint-Y-Dark-Sand'
num-workspaces=4

[org/cinnamon/desktop/background]
color-shading-type='vertical'
primary-color='#0d1424'
secondary-color='#191a20'
DCONF
    chmod 0644 /etc/dconf/db/local.d/00-nexus-cinnamon
    if command -v dconf >/dev/null 2>&1; then
      dconf update || true
    fi
  else
    install -d -m 0755 /etc/skel/.config/gtk-3.0 /etc/skel/.config/xfce4/terminal
    install -m 0644 "$REPO_ROOT/linux/xfce/nexus-dark.css" /etc/skel/.config/gtk-3.0/gtk.css
    cat > /etc/skel/.config/xfce4/terminal/terminalrc <<'TERM'
[Configuration]
ColorForeground=#eef4ff
ColorBackground=#0d1424
ColorCursor=#66a3ff
ColorUseTheme=FALSE
MiscAlwaysShowTabs=FALSE
MiscMenubarDefault=TRUE
MiscBordersDefault=TRUE
ScrollingBar=TERMINAL_SCROLLBAR_RIGHT
TERM
    chmod 0644 /etc/skel/.config/xfce4/terminal/terminalrc
  fi
fi

if [[ "$AUTOSTART_FIRSTBOOT" == true ]]; then
  run_cmd install -d -m 0755 /etc/xdg/autostart
  run_cmd install -m 0644 "$REPO_ROOT/linux/branding/nexus-firstboot.desktop" /etc/xdg/autostart/nexus-firstboot.desktop
fi

if [[ "$DRY_RUN" == true ]]; then
  printf '[dry-run] Configure fwupd-refresh.service and fwupd.service drop-ins (ConditionVirtualization=no, ConditionMemory=>=1024M)\n'
elif [[ -d /etc/systemd/system ]]; then
  for fw_unit in fwupd-refresh.service fwupd.service; do
    install -d -m 0755 "/etc/systemd/system/${fw_unit}.d"
    cat > "/etc/systemd/system/${fw_unit}.d/10-nexus-vm-skip.conf" <<'DROPIN'
[Unit]
ConditionVirtualization=no
ConditionMemory=>=1024M
DROPIN
    chmod 0644 "/etc/systemd/system/${fw_unit}.d/10-nexus-vm-skip.conf"
  done
fi

echo 'NEXUS guest provisioning complete. Run nexus-firstboot as your regular desktop user.'
