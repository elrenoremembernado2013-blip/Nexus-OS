#!/usr/bin/env bash
# Build an authentic bootable NEXUS OS Lite ARM64 (Debian 12 bookworm arm64) ISO
# with ARM64 UEFI (EFI/BOOT/BOOTAA64.EFI) + hybrid GPT support using debootstrap and xorriso.
# Supports native arm64 builds or cross-architecture builds from x86_64 via qemu-aarch64-static.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
PREREQ_SCRIPT="$REPO_ROOT/linux/build/check-build-prereqs.sh"
VALIDATE_SCRIPT="$REPO_ROOT/linux/build/validate-packages.sh"
BRANDING_SCRIPT="$REPO_ROOT/linux/build/apply-iso-branding.sh"
SYSTEM_CONF="${NEXUS_SYSTEM_CONF:-$REPO_ROOT/linux/lite/nexus-lite-arm64.conf}"
PKG_MANIFEST="${NEXUS_PKG_MANIFEST:-$REPO_ROOT/linux/lite/manifests/lite-arm64-packages.list}"
PROVISION_SCRIPT="linux/lite/scripts/provision-nexus-lite-arm64.sh"
OUT_DIR="${NEXUS_ISO_OUT_DIR:-$REPO_ROOT/build/iso/out}"
WORK_DIR="${NEXUS_ISO_WORK_DIR:-$REPO_ROOT/build/iso/work-lite-arm64}"
DEBIAN_MIRROR="${NEXUS_DEBIAN_MIRROR:-http://deb.debian.org/debian}"
OUT_ISO="$OUT_DIR/nexus-os-12-lite-arm64.iso"
BUILD_INFO_PATH="${OUT_ISO}.build-info.json"

DRY_RUN=false
CHECK_ONLY=false
WITH_BROWSER=false

usage() {
  cat <<'USAGE'
Usage: sudo bash linux/build/build-nexus-arm64-iso.sh [OPTIONS]

Builds a standalone Debian 12 (bookworm) arm64 NEXUS OS Lite ARM64 live/installer ISO
supporting 64-bit ARM64 UEFI systems (SystemReady PCs, Raspberry Pi 4/5 w/ EDK2 UEFI,
Pinebook Pro UEFI, and Apple Silicon/QEMU aarch64 VMs).

Options:
  --dry-run       Validate scripts and print ARM64 ISO build plan without building
  --check         Run prerequisite checks for lite-arm64 and exit
  --with-browser  Include optional ARM64 firefox-esr browser in the ISO rootfs
  --help, -h      Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --dry-run) DRY_RUN=true; shift ;;
    --check) CHECK_ONLY=true; shift ;;
    --with-browser) WITH_BROWSER=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -r "$SYSTEM_CONF" ]] || { printf 'Missing system config: %s\n' "$SYSTEM_CONF" >&2; exit 1; }
[[ -r "$PKG_MANIFEST" ]] || { printf 'Missing package manifest: %s\n' "$PKG_MANIFEST" >&2; exit 1; }
bash "$VALIDATE_SCRIPT" "$PKG_MANIFEST" >/dev/null

if [[ "$CHECK_ONLY" == true ]]; then
  exec bash "$PREREQ_SCRIPT" --edition lite-arm64
fi

conf_edition="lite-arm64"
conf_codename="bookworm"
conf_version="12"
conf_arch="arm64"
while IFS='=' read -r k v; do
  [[ -z "${k:-}" || "$k" == \#* ]] && continue
  v="${v%%#*}"
  v="${v%"${v##*[![:space:]]}"}"
  case "$k" in
    NEXUS_EDITION) conf_edition="$v" ;;
    NEXUS_BASE_CODENAME) conf_codename="$v" ;;
    NEXUS_BASE_VERSION) conf_version="$v" ;;
    NEXUS_TARGET_ARCH) conf_arch="$v" ;;
  esac
done < "$SYSTEM_CONF"

[[ "$conf_arch" == "arm64" ]] || { printf 'Expected NEXUS_TARGET_ARCH=arm64 in %s (got %s)\n' "$SYSTEM_CONF" "$conf_arch" >&2; exit 1; }

if [[ "$DRY_RUN" == true ]]; then
  echo "NEXUS OS Lite ARM64 ISO Build Plan (dry-run)"
  echo "  Config: $SYSTEM_CONF (edition=$conf_edition base=debian/$conf_codename arch=$conf_arch)"
  echo "  Manifest: $PKG_MANIFEST (with_browser=$WITH_BROWSER)"
  echo "  Mirror: $DEBIAN_MIRROR"
  echo "  Output ISO: $OUT_ISO"
  echo "  Build info: $BUILD_INFO_PATH"
  echo "  Work dir: $WORK_DIR"
  echo "  Host arch: $(uname -m)"
  echo "  Step 1: bash $PREREQ_SCRIPT --edition lite-arm64 --strict"
  echo "  Step 2: debootstrap --arch=$conf_arch --variant=minbase $conf_codename (with qemu-aarch64-static if cross-building)"
  echo "  Step 3: chroot provision-nexus-lite-arm64.sh --ufw-offline --force"
  echo "  Step 4: Apply lite-arm64 branding, build ARM64 UEFI (EFI/BOOT/BOOTAA64.EFI + boot/grub/efi.img), and pack /live/filesystem.squashfs via mksquashfs -comp xz"
  echo "  Step 5: Build EFI-bootable GPT ISO with xorriso and generate SHA-256 + build-info.json"
  exit 0
fi

if [[ "$(id -u)" -ne 0 ]]; then
  echo 'ISO building requires root privileges for debootstrap/squashfs/chroot operations. Use --dry-run or --check for unprivileged inspection.' >&2
  exit 1
fi

bash "$PREREQ_SCRIPT" --edition lite-arm64 --strict

host_arch="$(uname -m)"
need_qemu_static=false
qemu_host_bin=""
if [[ "$host_arch" != "aarch64" && "$host_arch" != "arm64" ]]; then
  need_qemu_static=true
  if [[ -x /usr/bin/qemu-aarch64-static ]]; then
    qemu_host_bin="/usr/bin/qemu-aarch64-static"
  elif [[ -x /usr/bin/qemu-aarch64 ]]; then
    qemu_host_bin="/usr/bin/qemu-aarch64"
  else
    qemu_host_bin="$(command -v qemu-aarch64-static || command -v qemu-aarch64 || true)"
  fi
  [[ -n "$qemu_host_bin" && -x "$qemu_host_bin" ]] || {
    echo 'Cross-building arm64 ISO on non-arm64 host requires qemu-aarch64-static or qemu-aarch64 (install qemu-user-binfmt / qemu-user-static).' >&2
    exit 1
  }
fi

iso_root="$WORK_DIR/iso-root"
squash_root="$WORK_DIR/squashfs-root"
mounted_chroot=false
resolv_backup=""
policy_rc_added=false
qemu_static_staged=false
CURRENT_STAGE="init"

cleanup() {
  if [[ "$policy_rc_added" == true ]]; then
    rm -f -- "$squash_root/usr/sbin/policy-rc.d" 2>/dev/null || true
    policy_rc_added=false
  fi
  if [[ "$qemu_static_staged" == true ]]; then
    rm -f -- "$squash_root/usr/bin/qemu-aarch64-static" "$squash_root/usr/bin/qemu-aarch64" 2>/dev/null || true
    qemu_static_staged=false
  fi
  if [[ -n "$resolv_backup" ]]; then
    rm -f -- "$squash_root/etc/resolv.conf" 2>/dev/null || true
    if [[ "$resolv_backup" == "__SYMLINK__:"* ]]; then
      ln -s "${resolv_backup#__SYMLINK__:}" "$squash_root/etc/resolv.conf" 2>/dev/null || true
    elif [[ -f "$resolv_backup" ]]; then
      mv -f -- "$resolv_backup" "$squash_root/etc/resolv.conf" 2>/dev/null || true
    fi
    resolv_backup=""
  fi
  if [[ "$mounted_chroot" == true ]]; then
    umount -lf "$squash_root/dev/pts" 2>/dev/null || true
    umount -lf "$squash_root/dev" 2>/dev/null || true
    umount -lf "$squash_root/proc" 2>/dev/null || true
    umount -lf "$squash_root/sys" 2>/dev/null || true
    umount -lf "$squash_root/run" 2>/dev/null || true
  fi
}

on_error() {
  local rc=$?
  local failed_cmd="${BASH_COMMAND:-unknown}"
  local iso_exists="false"
  local iso_size="0"
  if [[ -f "$OUT_ISO" ]]; then
    iso_exists="true"
    iso_size="$(stat -c %s "$OUT_ISO" 2>/dev/null || echo 0)"
  fi
  printf 'BUILD STAGE FAILED: stage=%s edition=%s exit=%s out_iso=%s iso_exists=%s iso_size=%s cmd=%s\n' \
    "$CURRENT_STAGE" "$conf_edition" "$rc" "$OUT_ISO" "$iso_exists" "$iso_size" "$failed_cmd" >&2
}

trap on_error ERR
trap cleanup EXIT

CURRENT_STAGE="clean-work-dir"
rm -rf -- "$iso_root" "$squash_root"
mkdir -p -- "$iso_root/live" "$iso_root/boot/grub" "$iso_root/EFI/BOOT" "$iso_root/.disk" "$OUT_DIR"

CURRENT_STAGE="debootstrap-arm64"
if [[ "$need_qemu_static" == true ]]; then
  debootstrap \
    --arch="$conf_arch" \
    --variant=minbase \
    --foreign \
    --include=ca-certificates,gnupg,locales,systemd-sysv,sudo,dbus,kmod,udev \
    "$conf_codename" \
    "$squash_root" \
    "$DEBIAN_MIRROR"
  cp -f -- "$qemu_host_bin" "$squash_root/usr/bin/qemu-aarch64-static"
  cp -f -- "$qemu_host_bin" "$squash_root/usr/bin/qemu-aarch64"
  chmod 0755 "$squash_root/usr/bin/qemu-aarch64-static" "$squash_root/usr/bin/qemu-aarch64"
  qemu_static_staged=true
  CURRENT_STAGE="debootstrap-arm64-second-stage"
  chroot "$squash_root" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin DEBIAN_FRONTEND=noninteractive /debootstrap/debootstrap --second-stage
else
  debootstrap \
    --arch="$conf_arch" \
    --variant=minbase \
    --include=ca-certificates,gnupg,locales,systemd-sysv,sudo,dbus,kmod,udev \
    "$conf_codename" \
    "$squash_root" \
    "$DEBIAN_MIRROR"
fi

CURRENT_STAGE="mount-chroot"
mount --bind /dev "$squash_root/dev"
mount --bind /dev/pts "$squash_root/dev/pts"
mount -t proc proc "$squash_root/proc"
mount -t sysfs sysfs "$squash_root/sys"
mount --bind /run "$squash_root/run"
mounted_chroot=true

if [[ -L "$squash_root/etc/resolv.conf" ]]; then
  resolv_backup="__SYMLINK__:$(readlink "$squash_root/etc/resolv.conf")"
  rm -f -- "$squash_root/etc/resolv.conf"
elif [[ -f "$squash_root/etc/resolv.conf" ]]; then
  resolv_backup="$WORK_DIR/resolv.conf.orig"
  cp -a "$squash_root/etc/resolv.conf" "$resolv_backup"
fi
if [[ -r /etc/resolv.conf ]]; then
  cp -L /etc/resolv.conf "$squash_root/etc/resolv.conf"
fi
if [[ ! -e "$squash_root/usr/sbin/policy-rc.d" ]]; then
  printf '#!/bin/sh\nexit 101\n' > "$squash_root/usr/sbin/policy-rc.d"
  chmod 0755 "$squash_root/usr/sbin/policy-rc.d"
  policy_rc_added=true
fi

CURRENT_STAGE="stage-chroot-repo"
for req_entry in linux LICENSE docs index.html app.js styles.css apps assets; do
  [[ -e "$REPO_ROOT/$req_entry" ]] || {
    printf 'Missing required repository artifact for chroot staging: %s\n' "$REPO_ROOT/$req_entry" >&2
    exit 1
  }
done
mkdir -p -- "$squash_root/tmp/nexus-repo"
cp -a "$REPO_ROOT/linux" "$squash_root/tmp/nexus-repo/linux"
cp -a "$REPO_ROOT/LICENSE" "$squash_root/tmp/nexus-repo/LICENSE"
cp -a "$REPO_ROOT/docs" "$squash_root/tmp/nexus-repo/docs"
cp -a "$REPO_ROOT/index.html" "$squash_root/tmp/nexus-repo/index.html"
cp -a "$REPO_ROOT/app.js" "$squash_root/tmp/nexus-repo/app.js"
cp -a "$REPO_ROOT/styles.css" "$squash_root/tmp/nexus-repo/styles.css"
cp -a "$REPO_ROOT/apps" "$squash_root/tmp/nexus-repo/apps"
cp -a "$REPO_ROOT/assets" "$squash_root/tmp/nexus-repo/assets"

CURRENT_STAGE="chroot-provision"
prov_args=(--ufw-offline --force)
[[ "$WITH_BROWSER" == true ]] && prov_args+=(--with-browser)
chroot "$squash_root" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin bash "/tmp/nexus-repo/${PROVISION_SCRIPT}" "${prov_args[@]}"

CURRENT_STAGE="chroot-apt-clean"
chroot "$squash_root" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin apt-get clean
rm -rf -- "$squash_root/tmp/nexus-repo"

CURRENT_STAGE="build-grub-arm64-efi"
cat > "$squash_root/tmp/early-grub.cfg" <<'EARLY'
search --no-floppy --file --set=root /.disk/info
set prefix=($root)/boot/grub
configfile ($root)/boot/grub/grub.cfg
EARLY

# 64-bit ARM64 UEFI (arm64-efi / BOOTAA64.EFI)
chroot "$squash_root" /usr/bin/grub-mkimage \
  -O arm64-efi \
  -p /boot/grub \
  -c /tmp/early-grub.cfg \
  -o /tmp/bootaa64.efi \
  part_gpt part_msdos fat iso9660 ext2 linux normal configfile search search_fs_file search_fs_uuid search_label ls cat echo test all_video efi_gop
cp -f -- "$squash_root/tmp/bootaa64.efi" "$iso_root/EFI/BOOT/BOOTAA64.EFI"
rm -f -- "$squash_root/tmp/early-grub.cfg" "$squash_root/tmp/bootaa64.efi"

dd if=/dev/zero of="$iso_root/boot/grub/efi.img" bs=1M count=16 status=none
mkfs.vfat -F 16 "$iso_root/boot/grub/efi.img" >/dev/null
mmd -i "$iso_root/boot/grub/efi.img" ::/EFI ::/EFI/BOOT
mcopy -i "$iso_root/boot/grub/efi.img" "$iso_root/EFI/BOOT/BOOTAA64.EFI" ::/EFI/BOOT/BOOTAA64.EFI

CURRENT_STAGE="unmount-chroot"
cleanup
mounted_chroot=false

CURRENT_STAGE="extract-kernel-initrd"
vmlinuz_src="$(find "$squash_root/boot" -maxdepth 1 \( -name 'vmlinuz-*' -o -name 'vmlinuz' \) -type f | sort | head -n1)"
initrd_src="$(find "$squash_root/boot" -maxdepth 1 \( -name 'initrd.img-*' -o -name 'initrd.img' \) -type f | sort | head -n1)"
[[ -n "$vmlinuz_src" && -r "$vmlinuz_src" ]] || { echo 'Missing vmlinuz in arm64 rootfs /boot' >&2; exit 1; }
[[ -n "$initrd_src" && -r "$initrd_src" ]] || { echo 'Missing initrd.img in arm64 rootfs /boot' >&2; exit 1; }
cp -f -- "$vmlinuz_src" "$iso_root/live/vmlinuz"
cp -f -- "$initrd_src" "$iso_root/live/initrd.img"

CURRENT_STAGE="write-grub-menu"
printf 'NEXUS OS %s %s (%s) - Debian %s %s\n' "$conf_version" "$conf_edition" "$conf_arch" "$conf_codename" "$(date -u +%Y%m%d)" > "$iso_root/.disk/info"
cat > "$iso_root/boot/grub/grub.cfg" <<'GRUBCFG'
set timeout=5
set default=0

menuentry "Start NEXUS OS Lite ARM64 (Openbox)" {
  linux /live/vmlinuz boot=live components quiet splash console=ttyAMA0,115200 console=tty0
  initrd /live/initrd.img
}

menuentry "Start NEXUS OS Lite ARM64 (Safe Graphics / nomodeset)" {
  linux /live/vmlinuz boot=live components nomodeset console=ttyAMA0,115200 console=tty0
  initrd /live/initrd.img
}
GRUBCFG

CURRENT_STAGE="apply-iso-branding"
bash "$BRANDING_SCRIPT" --iso-root "$iso_root" --squash-root "$squash_root" --edition lite-arm64

CURRENT_STAGE="mksquashfs"
rm -f -- "$iso_root/live/filesystem.squashfs"
mksquashfs "$squash_root" "$iso_root/live/filesystem.squashfs" -comp xz -noappend
printf '%s\n' "$(du -sx --block-size=1 "$squash_root" | awk '{print $1}')" > "$iso_root/live/filesystem.size"

CURRENT_STAGE="md5sum-manifest"
(
  cd "$iso_root"
  rm -f md5sum.txt
  find . -type f ! -path './boot/grub/*' -print0 | xargs -0 md5sum > md5sum.txt
)

CURRENT_STAGE="xorriso-mkisofs"
xorriso -as mkisofs \
  -iso-level 3 \
  -full-iso9660-filenames \
  -volid "NEXUS_LITE_ARM64_12" \
  -e boot/grub/efi.img \
  -no-emul-boot \
  -isohybrid-gpt-basdat \
  -output "$OUT_ISO" \
  "$iso_root"

CURRENT_STAGE="sha256sum"
(
  cd "$OUT_DIR"
  sha256sum "${OUT_ISO##*/}" > "${OUT_ISO##*/}.sha256"
)

CURRENT_STAGE="build-info"
built_sha="$(awk '{print $1}' "${OUT_ISO}.sha256")"
git_commit="$(git -C "$REPO_ROOT" rev-parse HEAD 2>/dev/null || echo 'unknown')"
git_branch="$(git -C "$REPO_ROOT" rev-parse --abbrev-ref HEAD 2>/dev/null || echo 'unknown')"
git_dirty="false"
if [[ -n "$(git -C "$REPO_ROOT" status --porcelain 2>/dev/null || true)" ]]; then
  git_dirty="true"
fi
xorriso_ver="$(xorriso -version 2>/dev/null | head -n1 | tr -d '"' || echo 'unknown')"

cat > "$BUILD_INFO_PATH" <<JSON
{
  "name": "NEXUS OS",
  "base_distro": "debian",
  "base_codename": "${conf_codename}",
  "base_version": "${conf_version}",
  "edition": "${conf_edition}",
  "arch": "${conf_arch}",
  "kernel": "linux-image-arm64 (64-bit ARMv8/aarch64)",
  "firmware_support": ["uefi-arm64-aa64"],
  "output_iso": "${OUT_ISO##*/}",
  "output_iso_size_bytes": $(stat -c %s "$OUT_ISO"),
  "output_iso_sha256": "${built_sha}",
  "package_manifest": "${PKG_MANIFEST#"$REPO_ROOT"/}",
  "provision_script": "${PROVISION_SCRIPT}",
  "git_commit": "${git_commit}",
  "git_branch": "${git_branch}",
  "git_dirty": ${git_dirty},
  "xorriso_version": "${xorriso_ver}",
  "built_at_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
JSON

echo "Built NEXUS OS ARM64 ISO: $OUT_ISO"
echo "SHA-256 manifest: ${OUT_ISO}.sha256"
echo "Build info metadata: $BUILD_INFO_PATH"
