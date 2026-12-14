# NEXUS OS Release Readiness Dashboard

**Current Release Stage:** `Alpha` / `Pre-Release Beta Candidate (Virtual Only)` — Full 5-edition x86 CI matrix run [`48996946928`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/48996946928) (`8b80f7c`, merged to `main` at `5fefe0b94d707150653e6ad65eb1285c591f4ac2`, post-merge checks [`49022532159`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49022532159) `success`) passed **16/16 jobs** across all 5 x86 editions (`cinnamon`, `xfce`, `lite-lxqt`, `lite`, `lite-i386`), covering UEFI x64, Legacy BIOS, RAM matrices (`512M`–`4096M`), LUKS2 cold-boot unlock, simulated dual-boot `--keep-efi` + NTFS preservation, enforced OVMF Secure Boot, browser benchmarks, and `NEXUS-16-SVC` native telemetry. The **6th edition (`lite-arm64`)** extends support to ARM64 UEFI (`BOOTAA64.EFI`) hardware and VMs.
**Release Automation & USB Tooling:** Added `.github/workflows/release-isos.yml` (tag/manual 6-ISO release builder with unified `SHA256SUMS` and optional GPG signing), `linux/installer/nexus-usb-flash.sh` (removable-drive-guarded USB flasher + SHA-256 verifier), `linux/installer/nexus-lite-wizard.sh`, `linux/hardware/nexus-chromebook-setup.sh`, and live 6-edition hardware-to-edition advisor in `apps/welcome.js` and `apps/hardware-centre.js`.
**Stable Release Decision:** **HOLD — Not eligible for `Stable`.** QEMU/OVMF/SeaBIOS passes do not substitute for physical bare-metal hardware qualification (Intel/AMD/NVIDIA GPUs, Wi-Fi/Bluetooth, SOF audio, touchpads, battery/suspend, physical NVMe/eMMC, 32-bit IA32 UEFI Bay Trail tablets/netbooks, ARM64 UEFI / Raspberry Pi hardware, physical-GPU browser runs, full interactive Ubiquity GUI installation, and physical OEM Secure Boot all remain **`NOT TESTED`** on physical computers).

## 6-Edition Maturity Classification Matrix

| Edition | Base & Arch | Target RAM | QEMU Status (`48996946928`) | Physical Bare-Metal Status | Assigned Maturity |
|---|---|---|---|---|---|
| **NEXUS Standard (Cinnamon)** (`cinnamon`) | Mint 22.3 / Ubuntu 24.04 (`amd64`) | `2048 MiB` floor / `4096 MiB` rec | `3/3` live (`4G`), `2/2` inst (`4G`), `1/1` live & `1/1` inst (`2G`), `3/3` ISO-free boots (`4G` & `2G`), `persist=true`, `bios=true` | `NOT TESTED` | `Alpha` (`4G`) / `Development` (`2G`) |
| **NEXUS Desktop (Xfce)** (`xfce`) | Mint 22.3 / Ubuntu 24.04 (`amd64`) | `2048 MiB` floor / `4096 MiB` rec | `3/3` live, `2/2` inst, `3/3` ISO-free boots, `persist=true`, `bios=true` | `NOT TESTED` | `Alpha` |
| **NEXUS Lite LXQt** (`lite-lxqt`) | Mint 22.3 / Ubuntu 24.04 (`amd64`) | `1024 MiB+` primary (`512–768 MiB` fallback) | `512/768/1024/2048/4096M` live+ZRAM PASS; `512/768/1024/2048M` inst + `12/12` boots PASS; BIOS install, manual, recovery, LUKS2 cold-boot unlock, dual-boot `--keep-efi` + NTFS, enforced OVMF Secure Boot, & Firefox `6`-tab `1G/2G/4G` PASS | `NOT TESTED` | `Experimental` (`512M`) / `Development` (`768M`) / `Alpha` (`1G+`) |
| **NEXUS Lite Openbox 64-bit** (`lite`) | Mint 22.3 / Ubuntu 24.04 (`amd64`) | `512–768 MiB` fallback / `1024 MiB+` | `512/768/1024/2048/4096M` live+ZRAM PASS; `1024M` inst + `3/3` boots PASS; Firefox/Falkon `6`-tab `1G/2G/4G` PASS | `NOT TESTED` | `Experimental` (`512M`) / `Development` (`768M`) / `Alpha` (`1G+`) |
| **NEXUS Lite 32-bit Openbox** (`lite-i386`) | Debian 12 Bookworm (`i386` non-PAE & PAE `linux-image-686`) | `512 MiB+` | `nexus-os-12-lite-i386.iso` (`663,588,864` B): `512M` live `3/3` (`140` MiB idle, `tint2` `6.51` MiB RSS, `zram: PASS`, `bios: true`) + `1024M` BIOS install (`418.0s`) & `3/3` ISO-free reboots (`persist=true`, `0` failed units, `vq_rc=0`); `BOOTIA32.EFI` built (`verify-nexus-iso.sh`), IA32 OVMF runtime untested on runner lacking IA32 OVMF | `NOT TESTED` | `Alpha` (BIOS) / `Experimental` (`IA32 UEFI` unbooted in CI) |
| **NEXUS Lite ARM64 Openbox** (`lite-arm64`) | Debian 12 Bookworm (`arm64` / `aarch64` `linux-image-arm64`) | `512 MiB` min / `1024 MiB+` rec | `nexus-os-12-lite-arm64.iso`: ARM64 UEFI (`BOOTAA64.EFI`) + `qemu-system-aarch64` (`virt` + AAVMF) validation wired in CI (`49089227262`+) | `NOT TESTED` | `Experimental` / `Development` |

## Installer, Recovery, Dual-Boot, Secure Boot & USB Matrix

| Test Stream | Environment | Status | Notes |
|---|---|---|---|
| **Preflight, Refusal, USB Flash Guard & Recovery (`test-installer-safety.sh`, `nexus-usb-flash.sh`)** | Local / CI Static | **PASS** | Verifies `--yes-erase-disk` / `--yes-erase-usb` refusals, removable-disk-only `lsblk` guard, SHA-256 verification, empty `--password-file` refusal, and `nexus-recovery` UUID redaction. |
| **Unencrypted Guided (`cinnamon`, `xfce`, `lite-lxqt`, `lite`, `lite-i386`)** | Disposable QEMU | **PASS (`48996946928`)** | All 5 editions installed to `/dev/vda` via `nexus-disk-install.sh` and completed `3/3` ISO-free boots (`persist=true`, `0` failed units). |
| **Unencrypted Manual Partitioning (`lite-lxqt`)** | Disposable QEMU/OVMF | **PASS (`48996946928`)** | `/dev/vda3` preserved during & after installed boot (`0` failed units). |
| **Interrupted-Install Recovery (`lite-lxqt`)** | Disposable QEMU/OVMF | **PASS (`48996946928`)** | Unconfirmed run refused; stale mounted `/mnt/nexus-install-target` cleanly recovered. |
| **Separate LUKS2 Cold-Boot Unlock (`lite-lxqt`)** | Disposable QEMU/OVMF | **PASS (`48996946928`)** | Wrong passphrase rejected, valid ephemeral passphrase unlocked `boot1` & `boot2` (`persist=true`; ANSI CSI strip + regex fix verified). |
| **Simulated Dual-Boot / NTFS / `--keep-efi` (`--dualboot-test`)** | Disposable QEMU/OVMF | **PASS (`48996946928`)** | `dualboot_preflight_detected: true`, `dualboot_efi_preserved_after_boot: true`, `dualboot_os_part_preserved_after_boot: true`, `0` failed units (`lite-lxqt`). |
| **Enforced OVMF Secure Boot Signed Chain (`--secure-boot-test`)** | Disposable QEMU/OVMF SB | **PASS (`48996946928`)** | Installed `lite-lxqt` booted under `OVMF_CODE_4M.secboot.fd` + `OVMF_VARS_4M.ms.fd` (`smm=on`) with `secure_boot_state: "enabled"`, `efi_boot_ok: true`, `0` failed units. |
| **Complete Ubiquity GUI Install + Reboot** | Interactive GUI | **`NOT TESTED`** | Launch (`ubiquity gtk_ui`) & navigation verified; full click-through GUI install remains untested in automated CI. |
| **Physical-GPU Browser & Bare-Metal Hardware Qualification** | Bare Metal | **`NOT TESTED`** | Stage A/B hardware (`nexus-hw-qualify`), IA32 UEFI Bay Trail boot, and physical-GPU browser (`nexus-browser-qualify`) runs awaited. |

## Remaining Gates Before `Stable`

1. Bare-metal Stage A & Stage B hardware qualification (`docs/HARDWARE_TESTING_GUIDE.md`) across Intel, AMD, NVIDIA, Wi-Fi/BT, SOF audio, touchpads, battery, suspend/resume, internal NVMe/eMMC, 32-bit IA32 UEFI (`BOOTIA32.EFI`), and physical OEM UEFI Secure Boot (`NOT TESTED`).
2. Physical GPU-accelerated browser verification across all 6 editions (`NOT TESTED`) and complete interactive Ubiquity GUI wizard walkthrough on spare test disks (`NOT TESTED`).
3. Signed GPG release checksums (`SHA256SUMS.gpg`) for GA distribution (`.github/workflows/release-isos.yml` currently publishes unsigned SHA-256 `SHA256SUMS` pre-releases).
