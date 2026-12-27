# NEXUS OS Linux Mint Architecture, ISO Build & Virtual Qualification Guide (Phase 13.2)

## Status

All **6 NEXUS OS editions** (**NEXUS Standard Cinnamon**, **NEXUS OS Xfce**, **NEXUS Lite Openbox**, **NEXUS Lite LXQt**, **NEXUS Lite 32-bit `lite-i386`**, and **NEXUS Lite ARM64 `lite-arm64`**) are built reproducibly, verified free of test infrastructure (including per-edition `casper/initrd` Plymouth themes), graphically booted in QEMU/OVMF/AAVMF/SeaBIOS, installed onto disposable virtual disks, and verified across 3 ISO-free reboots (**17/17 PASS** in CI run [`49298126611`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49298126611), superseding `48996946928` and `45919673389`). Pre-release **[`v0.3.0-beta.2`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases/tag/v0.3.0-beta.2)** is published (`49362989872` / `49344888126`, GPG-signed `SHA256SUMS` (`SHA256SUMS.asc` + `RELEASE_SIGNING_KEY.asc`), automatic `1,800 MiB` `.iso.part.*` splitting for >2 GiB `amd64` assets). Physical bare-metal qualification remains `NOT TESTED` (`Stage: Beta Pre-Release (Virtual Only)`).

## NEXUS Linux Architecture

NEXUS OS uses **Linux Mint 22.3** (Ubuntu 24.04 LTS Noble package base, `x86_64`) as its foundation:

- **Kernel & Hardware Drivers:** Inherited from Linux Mint / Ubuntu Noble (`linux-generic` / HWE).
- **Package Management:** Signed Ubuntu/Mint APT repositories (`apt`, `unattended-upgrades`) plus Flatpak (`flatpak`) for desktop applications.
- **Editions:**
  - `cinnamon`: Full NEXUS Standard Cinnamon desktop (`linux/config/cinnamon-packages.list`).
  - `xfce`: NEXUS OS Xfce desktop (`linux/config/mint-packages.list`), tuned for 4 GiB RAM / 32 GiB eMMC targets.
  - `lite`: Ultra-low-RAM Openbox + `tint2` + `zram` desktop (`linux/lite/lite-packages.list` / `linux/lite/manifests/lite-openbox-packages.list`).
  - `lite-lxqt`: Curated Lubuntu/Ubuntu Noble LXQt + Openbox + `zram` desktop (`linux/lite/manifests/lite-lxqt-packages.list`).
  - `lite-i386`: Debian 12 Bookworm (`i386`, non-PAE & PAE `linux-image-686`) Openbox + `tint2` + `zram` desktop with hybrid Legacy BIOS + 32-bit IA32 UEFI (`BOOTIA32.EFI`) (`linux/lite/manifests/lite-i386-packages.list`, `linux/build/build-nexus-i386-iso.sh`).
  - `lite-arm64`: Debian 12 Bookworm (`arm64`, `linux-image-arm64`) Openbox + `tint2` + `zram` desktop with 64-bit ARM64 UEFI (`BOOTAA64.EFI`) (`linux/lite/manifests/lite-arm64-packages.list`, `linux/build/build-nexus-arm64-iso.sh`).
- **Offline UEFI Install Readiness:** The 64-bit x86 manifests include `grub2-common`, `grub-efi-amd64-bin`, `grub-efi-amd64-signed`, `shim-signed`, `mokutil`, `efibootmgr`, `parted`, and `dosfstools` under `core:` (while `lite-i386` packages `grub-pc-bin` + `grub-efi-ia32-bin` and `lite-arm64` packages `grub-efi-arm64-bin`) so `nexus-disk-install` works offline without network access.
- **Boot & Init:** Hybrid BIOS+UEFI ISO (`boot/grub/efi.img` + `OVMF` tested) + GRUB bootloader + `systemd`.
- **Production/Test Separation:** Production ISOs contain **zero** QEMU test agents, **zero** `org.nexus.test.0` units, and **zero** test listeners. During QEMU CI runs, `run-qemu-validation.sh` extracts `/casper/initrd*` into a temporary host-side copy and injects `casper-test-hook.sh` strictly into RAM for the test run; `verify-nexus-iso.sh` unpacks every built ISO's `initrd` (`unmkinitramfs`) and SquashFS manifest (`unsquashfs -l`) and fails the build if any test artifact leaks.
- **Browser Prototype Boundary:** The static web desktop (`index.html`, `app.js`, `apps/*.js`) remains a separate UI reference prototype and is not part of the ISO build or native runtime.

## Build Prerequisites

Run the read-only prerequisite check on a Linux build host:

```sh
bash linux/build/check-build-prereqs.sh --edition lite-lxqt --strict
```

Required tools on Ubuntu/Debian/Linux Mint:

```sh
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  bash coreutils curl gnupg xorriso squashfs-tools \
  qemu-system-x86 qemu-utils ovmf shellcheck cpio gzip \
  initramfs-tools-core zstd xz-utils
```

Recommended free disk space: at least 12–15 GiB under `build/` (ignored by Git).

## How to Build & Verify the ISO

1. Acquire and GPG/SHA-256 verify the pinned Linux Mint 22.3 base ISO:

   ```sh
   bash scripts/download-linux-mint.sh --edition xfce      # or cinnamon
   ```

2. Build and verify production/test separation (requires `root` for `unsquashfs`/`chroot`/`mksquashfs`):

   ```sh
   sudo bash linux/build/build-nexus-iso.sh --edition xfce # or cinnamon
   sudo bash linux/lite/build-nexus-lite-iso.sh            # for lite
   sudo bash linux/lite/scripts/build-nexus-lite-lxqt-iso.sh # for lite-lxqt
   sudo bash linux/build/build-nexus-i386-iso.sh           # for lite-i386 (Debian 12 i386)
   sudo bash linux/build/build-nexus-arm64-iso.sh          # for lite-arm64 (Debian 12 arm64)
   bash linux/build/verify-nexus-iso.sh --edition lite-lxqt
   ```

3. Release artifacts under ignored `build/iso/out/`:
   - `nexus-os-22.3-<edition>-amd64.iso` (or `nexus-os-12-lite-i386.iso` / `nexus-os-12-lite-arm64.iso`)
   - `<iso>.sha256`
   - `<iso>.build-info.json`

## Automated 6-Edition GitHub Release & Safe USB Flashing

- **Automated GitHub Releases:** `.github/workflows/release-isos.yml` builds all 6 editions on `v*` tag pushes or manual `workflow_dispatch` (with optional `source_run_id` artifact reuse), splits ISOs exceeding `1,900 MiB` into `1,800 MiB` `.iso.part.00`/`.part.01` chunks to fit GitHub Releases' `2 GiB` per-file cap, verifies checksums via `linux/build/prepare-release.sh`, generates unified `SHA256SUMS`, and publishes assets to GitHub Releases (`v0.3.0-beta.2`).
- **Safe USB Flashing & SHA-256 Verification:** Use `linux/installer/nexus-usb-flash.sh` (installed as `nexus-usb-flash`):

   ```sh
   # 1. List removable USB/SD drives safely (internal OS disks are hidden/protected)
   nexus-usb-flash --list-usb

   # 2. Verify ISO SHA-256 against SHA256SUMS or .sha256
   nexus-usb-flash --verify-iso --iso ~/Downloads/nexus-os-12-lite-i386.iso --sha256 ~/Downloads/SHA256SUMS

   # 3. Preview flash plan (--dry-run), then write with explicit --yes-erase-usb
   nexus-usb-flash --flash --iso ~/Downloads/nexus-os-12-lite-i386.iso --device /dev/sdX --dry-run
   sudo nexus-usb-flash --flash --iso ~/Downloads/nexus-os-12-lite-i386.iso --device /dev/sdX --sha256 ~/Downloads/SHA256SUMS --yes-erase-usb
   ```

## How to Launch the Installer & Test First Boot in QEMU

Reproducible disposable VM profiles in `scripts/launch-qemu.sh` (all qcow2 disks stay under ignored `build/images/`, never host disks):

- **Minimum profile (`--profile minimum`):** `2` vCPUs, `4096 MiB` RAM, `30G` disposable qcow2 disk
- **Recommended profile (`--profile recommended`):** `4` vCPUs, `8192 MiB` RAM, `50G` disposable qcow2 disk

```sh
# 1. Inspect resolved profile safely
bash scripts/launch-qemu.sh --profile minimum --edition lite-lxqt --dry-run

# 2. Boot the built ISO in UEFI/OVMF QEMU and run the installer inside the VM
bash scripts/launch-qemu.sh --profile minimum --edition lite-lxqt
# Inside the booted live VM:
#   - GUI installer: nexus-installer-launcher --launch
#   - Deterministic CLI installer (e.g. disposable /dev/vda):
#       sudo nexus-disk-install --disk /dev/vda --edition lite-lxqt \
#         --locale en_US.UTF-8 --keymap us --timezone UTC --yes-erase-disk

# 3. Detach ISO and test first boot directly from the installed virtual disk
bash scripts/launch-qemu.sh --profile minimum --edition lite-lxqt --disk-only
```

## Automated Virtual Qualification & Reports

Run the automated qualification harness (`linux/test/run-virtual-qualification.sh`), which strictly distinguishes `PASS`, `FAIL`, `BLOCKED`, and `NOT TESTED` and writes `build/reports/virtual-qualification-<edition>.{json,md}`:

```sh
# Local installer/manifest/security/profile checks + honest BLOCKED/NOT TESTED status when QEMU/ISO absent:
bash linux/test/run-virtual-qualification.sh --edition lite-lxqt --profile minimum

# Full automated QEMU/OVMF matrix + disposable install + 3-reboot persistence test:
bash linux/test/run-qemu-validation.sh --edition lite-lxqt --ram-matrix "1024 2048 4096" --install-ram-matrix "1024 2048" --graphical --install-test --reliability

# Or attempt local VM qualification directly via run-virtual-qualification.sh (exits 3 if BLOCKED by missing tools/ISO):
bash linux/test/run-virtual-qualification.sh --edition lite-lxqt --profile minimum --run-vm
```

## Troubleshooting & Known Limitations

- **QEMU TCG slowness / timeouts:** Software emulation (`NEXUS_QEMU_ACCEL=tcg`) is portable but slow; use KVM (`NEXUS_QEMU_ACCEL=kvm`) when `/dev/kvm` is available.
- **Missing local QEMU / OVMF / ISO:** Without `qemu-system-x86_64`, `ovmf`, and a built ISO under `build/iso/out/`, `run-virtual-qualification.sh --run-vm` marks VM checks `BLOCKED` and exits `3` rather than faking results.
- **Legacy BIOS / MBR & 32-bit IA32 UEFI:** `nexus-disk-install.sh --boot-mode bios` supports Legacy BIOS GRUB (`i386-pc`) and passed QEMU BIOS install + 3-reboot verification on `lite-lxqt` and `lite-i386` in CI (`48996946928`). `lite-i386` also builds `BOOTIA32.EFI` (`verify-nexus-iso.sh`), though live 32-bit IA32 UEFI firmware boot remains `NOT TESTED` on physical hardware.
- **Complete Ubiquity GUI install & physical bare-metal hardware:** Full click-through Ubiquity GUI installation and bare-metal GPU/Wi-Fi/audio/NVMe/OEM Secure Boot tests remain `NOT TESTED` (`docs/HARDWARE_TESTING_GUIDE.md`, `docs/RECOVERY_AND_BOOT.md`).
