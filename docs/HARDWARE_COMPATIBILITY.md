# NEXUS OS Hardware Compatibility & Diagnostics Matrix (Phase 13.1)

**Foundation:**
- **64-bit x86 (`x86_64`) editions (`cinnamon`, `xfce`, `lite`, `lite-lxqt`):** Linux Mint 22.3 (`noble` Ubuntu 24.04 LTS kernel & drivers, `x86_64`).
- **32-bit x86 (`i386`) edition (`lite-i386`):** Debian 12 (`bookworm`, `i386`, non-PAE & PAE `linux-image-686`), dual-bootable on **Legacy BIOS (`i386-pc`)** and **32-bit UEFI (`IA32` / `BOOTIA32.EFI`)** down to **512 MiB RAM**.
- **64-bit ARM (`arm64` / `aarch64`) edition (`lite-arm64`):** Debian 12 (`bookworm`, `arm64`, `linux-image-arm64`), bootable on **ARM64 UEFI (`BOOTAA64.EFI`)** devices and VMs down to **512 MiB RAM**.
**Classification Policy:** NEXUS OS strictly separates QEMU/OVMF virtual verification from physical bare-metal qualification:
- **`tested` (QEMU/OVMF only):** Verified in automated QEMU/OVMF virtual hardware tests (`bochs-drm`, `virtio_blk`, `virtio-net-pci`, `zram0`). Never presented as physical bare-metal proof.
- **`supported`:** Driver/firmware shipped in the Ubuntu 24.04 LTS / Linux Mint 22.3 or Debian 12 baseline, **`NOT TESTED` on physical bare metal**.
- **`partially_tested` / `detected`:** Probed read-only by NEXUS hardware tools or exhibits hardware-dependent caveats (e.g., `llvmpipe` latency or proprietary driver requirements).
- **`unknown` / `unsupported`:** Unverified third-party/USB hardware or architectures without UEFI ISO support (bare-metal Apple Silicon `m1n1`, Depthcharge ARM Chromebooks, PowerPC, RISC-V, pre-i686). (`i386` **is supported** via `lite-i386`; `arm64`/`aarch64` UEFI **is supported** via `lite-arm64`.)

## Hardware Qualification Toolkit (`linux/hardware/`, Packaged in All 6 Editions)

All 6 NEXUS OS editions (`cinnamon`, `xfce`, `lite`, `lite-lxqt`, `lite-i386`, `lite-arm64`) package `/usr/local/share/nexus-os/hardware/hw-compatibility-db.json` (`schema_version: 2`) and the non-destructive qualification suite (plus `/usr/local/bin/nexus-chromebook-setup` for Chromebook & 2-in-1 readiness):

1. **`linux/hardware/nexus-hw-inventory.sh` (`/usr/local/bin/nexus-hw-inventory`, `--json` / `--markdown`):**
   - Strictly **read-only** detection of CPU architecture/category (`intel_x86_64` / `amd_x86_64` / `virtual_or_emulated`), RAM, `environment` (`is_virtual_machine`, `is_chromebook_board`), `graphics_qualification` (PCI GPU drivers + vendor names, `/dev/dri` nodes, Mesa DRI, `glxinfo -B`, Vulkan ICDs + `vulkaninfo --summary`, `gpu_driver_errors`, explicitly separating `genuine_hardware_gpu_driver_bound` from `software_llvmpipe_or_virtual`), `network_qualification` (NetworkManager, Wi-Fi HW/radio state, Bluetooth adapters — **zero SSIDs, BSSIDs, passwords, MACs, or IPs**), `audio` (ALSA cards, HDA/SOF `codecs`, playback/capture counts, PipeWire/PulseAudio server, SOF modules + `/lib/firmware/intel/sof*`, `audio_service_errors` — **zero audio capture**), `touchpads` & sanitized `input_devices`, `usb_controllers` & peripheral `category` classification (`vendor:product` only, zero serials), `storage_controllers` (`nvme`/`sata_ahci`/`scsi`) & `drive_type` (`nvme_ssd`/`emmc_or_sd`/`sata_ssd`/`sata_hdd`/`virtio_virtual_disk`), `power_management` (`BAT*`, `AC*`, `upower`, `power-profiles-daemon`, `cpu_scaling_governor`), `suspend_capabilities` (exposed states only, `tested: false`), and `secure_boot_chain` (`efivars`/`mokutil`, `shimx64.efi`, `grubx64.efi`, `vmlinuz-*`, `sbverify` PE signature checks).
2. **`linux/hardware/nexus-hw-diagnostics.sh` (`/usr/local/bin/nexus-hw-diagnostics`, `--preview` / `--json` / `--export DIR` / `--contribute-template`):**
   - Adds `rfkill` block state, `service_states` (`NetworkManager`, `wpa_supplicant`, `bluetooth`, `upower`, `pipewire`, `wireplumber`, `pulseaudio`), `glxinfo -B`, `pactl` sink status, read-only `/sys/block/*/stat`, an automated `privacy_audit` self-check confirming `0` unredacted MACs/UUIDs/IPv4s/IPv6s/hostnames/usernames, and `--contribute-template` (`schema_version: 2`, `compatibility_status`, `untested_components`, `evidence_references`, `human_review_required: true`, `auto_upload: false`).
3. **`linux/hardware/nexus-hw-qualify.sh` (`/usr/local/bin/nexus-hw-qualify`) & `docs/HARDWARE_TESTING_GUIDE.md`:**
   - **Stage A (default):** Read-only preflight, environment/Chromebook safety check, and privacy-audited export.
   - **Stage B (`--run-test <name> --confirm-test <name>`):** Individually confirmed checks (`gpu`, `wifi`, `bluetooth`, `audio-output`, `microphone` [metadata only, never records], `touchpad`, `usb`, `battery`, `suspend` [explicit opt-in only], `all-safe` [excludes `suspend`]) with pre-run safety explanations (`WILL DO` / `WILL NOT DO`) and Stage B `privacy_audit` self-check.
4. **`linux/hardware/nexus-browser-qualify.sh` (`/usr/local/bin/nexus-browser-qualify`):**
   - Standalone physical-GPU browser benchmark wrapper (`startup`, load ms, WebGL/renderer, HTML5 video codecs `H.264`/`VP9`/`VP8`/`AV1`, RSS/CPU/ZRAM/swap across `1–6` tabs, post-close recovery).

## Compatibility Classification Matrix

| Hardware / Feature | Classification | Bare-Metal Status | Evidence & Notes |
|---|---|---|---|
| `x86_64` Virtualized CPU (`qemu64`/`max` under `tcg`) | **Tested (QEMU)** | `NOT TESTED` | Verified in CI QEMU/OVMF across `lite`, `lite-lxqt`, `cinnamon`, and `xfce` (`45919673389`). |
| VirtIO block (`/dev/vda` GPT ESP + ext4 / LUKS2 / simulated NTFS+ESP), VirtIO NIC (`virtio-net-pci`), `bochs-drm`, `virtio_gpu`, OVMF UEFI + Enforced OVMF Secure Boot | **Tested (QEMU/OVMF)** | `NOT TESTED` | Verified in `45919673389` (`hw_summary`: `bochs-drm: tested`, `/dev/vda virtio_blk: tested`, `missing_fw_count: 0`, LUKS2 cold-boot unlock, dual-boot `--keep-efi`, and `lite-lxqt` enforced OVMF Secure Boot `secure_boot_state=enabled`). |
| Software OpenGL (`Mesa llvmpipe`) with Cinnamon & QtWebEngine (`falkon`) | **Partially tested (QEMU)** | `NOT TESTED` | Cinnamon works at `4G` with `>30s` initial frame warm-up under `-vga std` + `tcg`; `falkon` stalls past `1–2` tabs under `llvmpipe` while `firefox` completes `6/6` tabs. |
| Intel `i915` / `xe` & AMD `amdgpu` / RADV Vulkan | **Supported** | `NOT TESTED` | Shipped in Mint 22.3 / Ubuntu 24.04; hardware compositing, browser WebGL/video, HDMI/DP hotplug, and suspend require physical testing. |
| NVIDIA GPUs (`nouveau` vs `nvidia-driver`) | **Partially tested / Driver-dependent** | `NOT TESTED` | Proprietary driver requires Mint **Driver Manager** (`mintdrivers`); Wayland/Xorg/Vulkan/MOK behavior unverified on hardware. |
| Wi-Fi (`iwlwifi`, `ath10k_pci`, `ath11k_pci`, `rtw88`, `mt7921e`) & Bluetooth (`btusb`) | **Supported / Unknown by USB chipset** | `NOT TESTED` | Common PCIe chipsets supported via `linux-firmware`; Broadcom/Realtek USB dongles remain `unknown` until bare-metal tested. |
| Audio (`snd_hda_intel`, `snd_sof_pci` / Chromebook MADOO), Speakers & Mics | **Supported / Hardware-dependent** | `NOT TESTED` | HDA + PipeWire/ALSA shipped; Chromebook SOF UCM/topology requires physical validation (`docs/MADOO_CHROMEBOOK_QUALIFICATION.md`). |
| Touchpads / Multi-touch (`libinput`), USB Peripherals, Battery (`BAT*`), S3 / `s2idle` Suspend & Resume | **Detected / Supported** | `NOT TESTED` | Stage A/B probes implemented in `nexus-hw-qualify`; physical wake, palm rejection, and drain curves untested. |
| Internal NVMe / SATA AHCI / eMMC & Physical UEFI + Signed `shimx64.efi` Secure Boot | **Supported** | `NOT TESTED` | All 4 manifests include `shim-signed`, `grub-efi-amd64-signed`, `mokutil`; `nexus-install-preflight` & `nexus-recovery` verify EFI/Secure Boot readiness read-only; physical NVMe/eMMC & OEM Secure Boot untested on bare metal. |
| `i386` / 32-bit x86 (Pentium 4 / Pentium M / Core Duo / Atom) & 32-bit IA32 UEFI | **Supported via `lite-i386`** | `NOT TESTED` (bare metal) | Dedicated **NEXUS OS Lite 32-bit (`lite-i386`)** Debian 12 (`bookworm`) ISO with `linux-image-686`, Legacy BIOS + `BOOTIA32.EFI`, and Openbox + `zram`. |
| `arm64` / `aarch64` UEFI (SystemReady PCs, RPi 4/5 EDK2 UEFI, Pinebook Pro UEFI, Apple Silicon VMs) | **Supported via `lite-arm64`** | `NOT TESTED` (bare metal) | Dedicated **NEXUS OS Lite ARM64 (`lite-arm64`)** Debian 12 (`bookworm`, `arm64`) ISO with `linux-image-arm64`, `BOOTAA64.EFI`, and Openbox + `zram`. |
| Non-UEFI / Vendor-Locked ARM, PowerPC, RISC-V, pre-i686 | **Unsupported** | `Unsupported` | Bare-metal Apple Silicon (`m1n1`), Depthcharge ARM Chromebooks, locked phones/consoles, PowerPC, RISC-V, and `< 512 MiB` / pre-i686 systems cannot boot generic UEFI ISOs. |

---

## Computer Class Compatibility & Unsupported Devices

Beyond single-component checks, below is how NEXUS OS maps onto major real-world computer families (remembering that physical bare-metal peripherals remain `NOT TESTED` until verified via `nexus-hw-qualify`):

| Computer Class | Recommended NEXUS Edition | Boot Path & Firmware | Known Caveats / Required Setup |
|---|---|---|---|
| **Modern Windows/Linux Desktops & Laptops** (Intel Core 8th–14th Gen / AMD Ryzen, 4–64+ GB RAM, NVMe/SATA) | `cinnamon` (4 GB+) or `xfce` (2–4 GB+) | 64-bit UEFI (`shim-signed` Secure Boot) | If an internal NVMe SSD does not appear in the installer, switch BIOS SATA/Storage mode from **Intel VMD / RST RAID** to **AHCI**; disable Windows Fast Startup before dual-booting. |
| **x86 Chromebooks & 2-in-1 Convertibles** (e.g. **HP Chromebook x360 14b `MADOO`**, 4 GB RAM, 32 GB eMMC) | `xfce` (or `lite-lxqt`) | `RW_LEGACY` (SeaBIOS) or MrChromebox UEFI Full ROM | Run `nexus-chromebook-setup --status` for Intel SOF audio, `iio-sensor-proxy` auto-rotation, `onboard` OSK, reversible Chromebook keymap, and 32 GB eMMC `fstrim` / free-space health. |
| **32-Bit IA32 UEFI Tablets & Mini-PCs** (2013–2016 Intel Atom Bay Trail / Cherry Trail, e.g. ASUS T100, HP Stream 7/8, Lenovo Miix 300) | `lite-lxqt` (1–2 GB), `lite` (512 MB–1 GB), or `lite-i386` | `BOOTIA32.EFI` (included in all 5 x86 ISOs) | Turn **Secure Boot off** for `lite-i386`; Bay Trail SST audio (`bytcr-rt5640`) and SDIO Wi-Fi (`brcmfmac`/`rtl8723bs`) require bare-metal testing. |
| **Vintage 32-Bit x86 Laptops & Netbooks** (2005–2011 Intel Core Duo, Pentium M, Atom N270/N450, AMD Athlon XP, 512 MB–2 GB) | `lite-i386` | Legacy BIOS (`i386-pc`) or IA32 UEFI | Use `nexus-lite-wizard` on `< 850 MiB` RAM; `lite-i386` uses Debian 12 `linux-image-686`. |
| **Intel Apple Macs (2006–2017)** (MacBook Air/Pro, iMac, Mac Mini — non-T2) | `cinnamon` / `xfce` (`lite` on 2006 32-bit EFI Macs) | Hold `Option (⌥)` at boot (`BOOTX64.EFI` or `BOOTIA32.EFI`) | Broadcom Wi-Fi (`broadcom-sta-dkms` / `brcmfmac`) and FaceTime HD webcams often need post-install drivers; USB Ethernet/tethering recommended during setup. |
| **Intel Apple Macs with T2 Chip (2018–2020)** | **Partially compatible** *(requires out-of-tree T2 kernel)* | Hold `Option (⌥)` + allow External Boot in Startup Security Utility | Stock Linux Mint/Ubuntu kernels lack Apple T2 `apple-bce` drivers for internal SSD, keyboard, and trackpad; external USB keyboard/SSD or `t2linux.org` kernel required. |
| **ARM64 UEFI PCs, Raspberry Pi 4/5 (EDK2 UEFI), Pinebook Pro & Apple Silicon VMs** | **`lite-arm64`** | ARM64 UEFI (`BOOTAA64.EFI`) | Raspberry Pi 4/5 requires flashing EDK2 RPi4/RPi5 UEFI firmware onto SD/USB; Apple Silicon M1–M4 Macs work inside **UTM / Parallels / QEMU `aarch64` VMs** (bare-metal M1–M4 requires Asahi `m1n1`). |
| **Qualcomm Snapdragon Laptops (Copilot+ / Surface ARM)** | **Experimental / Hardware-dependent (`lite-arm64`)** | ARM64 UEFI (`BOOTAA64.EFI`) | Generic Debian 12 `linux-image-arm64` may lack laptop-specific Snapdragon X Elite/8cx DTB & Wi-Fi/audio firmware until upstreamed into newer kernels. |
| **Gaming PCs & x86 Handhelds** (AMD Radeon RX, NVIDIA RTX, Steam Deck) | `cinnamon` / `xfce` | 64-bit UEFI | AMD `amdgpu` + RADV Vulkan works out of box; NVIDIA requires Mint **Driver Manager** (+ MOK enrollment if Secure Boot is on). Handhelds boot `x86_64` but lack dedicated TDP/gamepad overlays. |

### Computers That STILL Will NOT Work on Any NEXUS Variant (Bootloader / Silicon Limits)

Even with **`lite-arm64`** covering ARM64 UEFI PCs, Raspberry Pi 4/5 (with EDK2 UEFI), and Apple Silicon VMs, certain computers use **proprietary/locked bootloaders or non-UEFI architectures** that no generic Linux ISO can boot directly:

1. **Apple Silicon Macs on Bare Metal (M1–M4, 2020+):** Booting natively outside macOS requires Apple's 1TR + **Asahi Linux `m1n1`** stage-1/2 loader and out-of-tree Apple SoC drivers. *(Use `lite-arm64` inside **UTM**, **Parallels**, or **QEMU `aarch64`** on Apple Silicon Macs instead.)*
2. **ARM-Based Chromebooks without UEFI:** e.g., Lenovo IdeaPad Duet / Duet 3 / Duet 5 (Snapdragon / MediaTek), Acer Chromebook Spin 311, Samsung Chromebook Plus v1, Asus Flip C101PA. *(Google's Depthcharge firmware boots signed ChromeOS FIT images rather than UEFI `BOOTAA64.EFI`.)*
3. **Locked-Down Enterprise/School Chromebooks with Hardware Write-Protect:** Any x86 or ARM Chromebook where ChromeOS Enterprise Enrollment disables Developer Mode and prevents `RW_LEGACY` or MrChromebox firmware booting.
4. **Locked Consumer Mobile Devices & Consoles:** iPhone, iPad, Android phones/tablets, Nintendo Switch, Xbox, PlayStation, plus pre-Pi4/non-UEFI embedded ARM boards (`Raspberry Pi 1/Zero` ARMv6).
5. **Ultra-Old Pre-i686 / Non-SSE2 PCs & < 512 MB RAM Systems:** e.g., Intel 386 / 486 / original Pentium / Pentium II / Pentium III (without SSE2), AMD K6 / Athlon Thunderbird, or laptops with 64–256 MB RAM. *(Debian 12 `i386` userland + modern X11/Openbox/Mesa requires i686/SSE2-class CPUs and at least 512 MiB RAM.)*
6. **Legacy Non-x86 / Non-ARM64 Workstations:** PowerPC Macs (iBook/PowerBook/PowerMac G3/G4/G5), Sun SPARC, SGI MIPS, RISC-V boards, and HP/Intel Itanium (`ia64`) servers.
