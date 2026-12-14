#!/usr/bin/env bash
# Reproducible Debian 12 (bookworm, i386) live-ISO builder for NEXUS OS Lite 32-bit.
# Builds a dual-bootable Legacy BIOS (i386-pc) + 32-bit UEFI (i386-efi / BOOTIA32.EFI) ISO
# with non-PAE kernel (linux-image-686) for pure 32-bit CPUs and legacy low-RAM PCs.
set -eEuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
PREREQ_SCRIPT="$SCRIPT_DIR/check-build-prereqs.sh"
VALIDATE_PKGS="$SCRIPT_DIR/validate-packages.sh"
BRANDING_SCRIPT="$SCRIPT_DIR/apply-iso-branding.sh"

SYSTEM_CONF="${NEXUS_SYSTEM_CONF:-$REPO_ROOT/linux/lite/nexus-lite-i386.conf}"
PKG_MANIFEST="${NEXUS_PKG_MANIFEST:-$REPO_ROOT/linux/lite/manifests/lite-i386-packages.list}"
PROVISION_SCRIPT="linux/lite/scripts/provision-nexus-lite-i386.sh"
DEBIAN_MIRROR="${NEXUS_DEBIAN_MIRROR:-http://deb.debian.org/debian}"
WORK_DIR="${NEXUS_ISO_WORK_DIR:-$REPO_ROOT/build/iso/work-lite-i386}"
OUT_DIR="${NEXUS_ISO_OUT_DIR:-$REPO_ROOT/build/iso/out}"

DRY_RUN=false
CHECK_ONLY=false
WITH_BROWSER=false

usage() {
  cat <<'USAGE'
Usage: sudo bash linux/build/build-nexus-i386-iso.sh [OPTIONS]

Bootstraps a Debian 12 (bookworm, i386) rootfs via debootstrap and builds a hybrid
Legacy BIOS + 32-bit UEFI (BOOTIA32.EFI) NEXUS OS Lite 32-bit live ISO under build/iso/out/.

Options:
  --check         Check host build prerequisites and exit
  --dry-run       Validate configuration and print exact build steps without root or tools
  --with-browser  Include optional 32-bit Firefox ESR in the ISO
  --help, -h      Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --check) CHECK_ONLY=true; shift ;;
    --dry-run) DRY_RUN=true; shift ;;
    --with-browser) WITH_BROWSER=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -r "$SYSTEM_CONF" ]] || { printf 'Missing system config: %s\n' "$SYSTEM_CONF" >&2; exit 1; }
[[ -r "$PKG_MANIFEST" ]] || { printf 'Missing package manifest: %s\n' "$PKG_MANIFEST" >&2; exit 1; }
bash "$VALIDATE_PKGS" "$PKG_MANIFEST" >/dev/null

if [[ "$CHECK_ONLY" == true ]]; then
  exec bash "$PREREQ_SCRIPT" --edition lite-i386
fi

conf_version="12"
conf_codename="bookworm"
conf_edition="lite-i386"
conf_arch="i386"
while IFS='=' read -r key val; do
  case "$key" in
    NEXUS_BASE_VERSION) conf_version="$val" ;;
    NEXUS_BASE_CODENAME) conf_codename="$val" ;;
    NEXUS_EDITION) conf_edition="$val" ;;
    NEXUS_TARGET_ARCH) conf_arch="$val" ;;
  esac
done < "$SYSTEM_CONF"

OUT_ISO="$OUT_DIR/nexus-os-${conf_version}-${conf_edition}.iso"
BUILD_INFO_PATH="${OUT_ISO}.build-info.json"

packages=()
while IFS=':' read -r category pkg; do
  [[ -z "${category:-}" || "$category" == \#* ]] && continue
  pkg="${pkg%%[[:space:]]*}"
  [[ -n "$pkg" ]] || continue
  case "$category" in
    core|desktop|nexus) packages+=("$pkg") ;;
    optional) [[ "$WITH_BROWSER" == true && "$pkg" == "firefox-esr" ]] && packages+=("$pkg") ;;
  esac
done < "$PKG_MANIFEST"

if [[ "$DRY_RUN" == true ]]; then
  echo "NEXUS OS 32-bit ISO Build Plan (dry-run, edition=$conf_edition)"
  echo "  Config: $SYSTEM_CONF"
  echo "  Package manifest: $PKG_MANIFEST"
  echo "  Debian release/mirror: $conf_codename ($conf_arch) from $DEBIAN_MIRROR"
  echo "  Work dir: $WORK_DIR"
  echo "  Output ISO: $OUT_ISO"
  echo "  Build info: $BUILD_INFO_PATH"
  echo "  Packages (${#packages[@]}): ${packages[*]}"
  echo "Step 1: bash $PREREQ_SCRIPT --edition lite-i386 --strict"
  echo "Step 2: debootstrap --arch=$conf_arch --variant=minbase $conf_codename $WORK_DIR/squashfs-root $DEBIAN_MIRROR"
  echo "Step 3: Stage linux/, LICENSE, docs/, index.html, app.js, styles.css, apps/, assets/ and run $PROVISION_SCRIPT inside i386 chroot"
  echo "Step 4: Apply lite-i386 branding, extract /live/vmlinuz + /live/initrd.img, and pack /live/filesystem.squashfs via mksquashfs -comp xz"
  echo "Step 5: Build hybrid Legacy BIOS (i386-pc eltorito.img + boot_hybrid.img) and 32-bit UEFI (i386-efi BOOTIA32.EFI + efi.img)"
  echo "Step 6: Repack ISO with xorriso to $OUT_ISO and generate .sha256 + $BUILD_INFO_PATH"
  exit 0
fi

if [[ "$(id -u)" -ne 0 ]]; then
  echo 'ISO building requires root privileges for debootstrap/squashfs/chroot operations. Use --dry-run or --check for unprivileged inspection.' >&2
  exit 1
fi

bash "$PREREQ_SCRIPT" --edition lite-i386 --strict

iso_root="$WORK_DIR/iso-root"
squash_root="$WORK_DIR/squashfs-root"
mounted_chroot=false
resolv_backup=""
policy_rc_added=false
CURRENT_STAGE="init"

cleanup() {
  if [[ "$policy_rc_added" == true ]]; then
    rm -f -- "$squash_root/usr/sbin/policy-rc.d" 2>/dev/null || true
    policy_rc_added=false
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
mkdir -p -- "$iso_root/live" "$iso_root/boot/grub/i386-pc" "$iso_root/EFI/BOOT" "$iso_root/.disk" "$OUT_DIR"

CURRENT_STAGE="debootstrap-i386"
debootstrap \
  --arch="$conf_arch" \
  --variant=minbase \
  --include=ca-certificates,gnupg,locales,systemd-sysv,sudo,dbus,kmod,udev \
  "$conf_codename" \
  "$squash_root" \
  "$DEBIAN_MIRROR"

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
chroot_cmd=(chroot "$squash_root" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin bash "/tmp/nexus-repo/${PROVISION_SCRIPT}" "${prov_args[@]}")
if command -v linux32 >/dev/null 2>&1; then
  linux32 "${chroot_cmd[@]}"
else
  "${chroot_cmd[@]}"
fi

CURRENT_STAGE="chroot-apt-clean"
chroot "$squash_root" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin apt-get clean
rm -rf -- "$squash_root/tmp/nexus-repo"

CURRENT_STAGE="build-grub-bootloaders"
cat > "$squash_root/tmp/early-grub.cfg" <<'EARLY'
search --no-floppy --file --set=root /.disk/info
set prefix=($root)/boot/grub
configfile ($root)/boot/grub/grub.cfg
EARLY

# Legacy BIOS (i386-pc) El Torito + hybrid MBR
cp -a "$squash_root/usr/lib/grub/i386-pc/." "$iso_root/boot/grub/i386-pc/"
chroot "$squash_root" /usr/bin/grub-mkimage \
  -O i386-pc \
  -p /boot/grub \
  -c /tmp/early-grub.cfg \
  -o /tmp/core.img \
  biosdisk iso9660 part_msdos part_gpt ext2 fat linux normal configfile search search_fs_file search_label ls cat echo test
cat "$squash_root/usr/lib/grub/i386-pc/cdboot.img" "$squash_root/tmp/core.img" > "$iso_root/boot/grub/i386-pc/eltorito.img"

# 32-bit UEFI (i386-efi / BOOTIA32.EFI)
chroot "$squash_root" /usr/bin/grub-mkimage \
  -O i386-efi \
  -p /boot/grub \
  -c /tmp/early-grub.cfg \
  -o /tmp/bootia32.efi \
  part_gpt part_msdos fat iso9660 ext2 linux normal configfile search search_fs_file search_fs_uuid search_label ls cat echo test all_video efi_gop efi_uga
cp -f -- "$squash_root/tmp/bootia32.efi" "$iso_root/EFI/BOOT/BOOTIA32.EFI"
rm -f -- "$squash_root/tmp/early-grub.cfg" "$squash_root/tmp/core.img" "$squash_root/tmp/bootia32.efi"

dd if=/dev/zero of="$iso_root/boot/grub/efi.img" bs=1M count=16 status=none
mkfs.vfat -F 16 "$iso_root/boot/grub/efi.img" >/dev/null
mmd -i "$iso_root/boot/grub/efi.img" ::/EFI ::/EFI/BOOT
mcopy -i "$iso_root/boot/grub/efi.img" "$iso_root/EFI/BOOT/BOOTIA32.EFI" ::/EFI/BOOT/BOOTIA32.EFI

CURRENT_STAGE="unmount-chroot"
cleanup
mounted_chroot=false

CURRENT_STAGE="extract-kernel-initrd"
vmlinuz_src="$(find "$squash_root/boot" -maxdepth 1 -name 'vmlinuz-*' -type f | sort | head -n1)"
initrd_src="$(find "$squash_root/boot" -maxdepth 1 -name 'initrd.img-*' -type f | sort | head -n1)"
[[ -n "$vmlinuz_src" && -r "$vmlinuz_src" ]] || { echo 'Missing vmlinuz in i386 rootfs /boot' >&2; exit 1; }
[[ -n "$initrd_src" && -r "$initrd_src" ]] || { echo 'Missing initrd.img in i386 rootfs /boot' >&2; exit 1; }
cp -f -- "$vmlinuz_src" "$iso_root/live/vmlinuz"
cp -f -- "$initrd_src" "$iso_root/live/initrd.img"

CURRENT_STAGE="write-grub-menu"
printf 'NEXUS OS %s %s (%s) - Debian %s %s\n' "$conf_version" "$conf_edition" "$conf_arch" "$conf_codename" "$(date -u +%Y%m%d)" > "$iso_root/.disk/info"
cat > "$iso_root/boot/grub/grub.cfg" <<'GRUBCFG'
set timeout=5
set default=0

menuentry "Start NEXUS OS Lite 32-bit (Openbox)" {
  linux /live/vmlinuz boot=live components quiet splash console=ttyS0,115200 console=tty1
  initrd /live/initrd.img
}

menuentry "Start NEXUS OS Lite 32-bit (Safe Graphics / nomodeset)" {
  linux /live/vmlinuz boot=live components nomodeset console=ttyS0,115200 console=tty1
  initrd /live/initrd.img
}
GRUBCFG

CURRENT_STAGE="apply-iso-branding"
bash "$BRANDING_SCRIPT" --iso-root "$iso_root" --squash-root "$squash_root" --edition lite-i386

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
mkisofs_args=(
  -iso-level 3
  -full-iso9660-filenames
  -volid "NEXUS_LITE_I386_12"
)
if [[ -f "$iso_root/boot/grub/i386-pc/boot_hybrid.img" ]]; then
  mkisofs_args+=(--grub2-mbr "$iso_root/boot/grub/i386-pc/boot_hybrid.img")
fi
mkisofs_args+=(
  -eltorito-boot boot/grub/i386-pc/eltorito.img
  -no-emul-boot
  -boot-load-size 4
  -boot-info-table
  --grub2-boot-info
  -eltorito-alt-boot
  -e boot/grub/efi.img
  -no-emul-boot
  -isohybrid-gpt-basdat
)
xorriso -as mkisofs "${mkisofs_args[@]}" -output "$OUT_ISO" "$iso_root"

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
  "kernel": "linux-image-686 (non-PAE/PAE 32-bit)",
  "firmware_support": ["bios-i386-pc", "uefi-i386-ia32"],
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

echo "Built NEXUS OS 32-bit ISO: $OUT_ISO"
echo "SHA-256 manifest: ${OUT_ISO}.sha256"
echo "Build info metadata: $BUILD_INFO_PATH"
