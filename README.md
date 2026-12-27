# NEXUS OS — Editions, Architecture, Specs & Installation Guide

NEXUS OS is a multi-architecture Linux operating system suite built around three hardware families — **64-bit x86 (`x86_64` / `amd64`)** editions based on **Linux Mint 22.3 (Ubuntu 24.04 LTS "Noble")**, a pure **32-bit x86 (`i386` / `x86`)** edition based on **Debian 12 ("Bookworm")**, and a **64-bit ARM (`arm64` / `aarch64`)** edition based on **Debian 12 ("Bookworm")** — paired with a standalone **browser-based desktop prototype** (`index.html` + `app.js`).

> **Current validation status (2026-12-27):** All **6 NEXUS OS editions** (`cinnamon`, `xfce`, `lite-lxqt`, `lite`, 32-bit `lite-i386`, and ARM64 `lite-arm64`) have published beta ISOs and recorded QEMU virtual qualification. The current pre-release is **[`v0.3.0-beta.2`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases/tag/v0.3.0-beta.2)**, which includes `SHA256SUMS.asc` and `RELEASE_SIGNING_KEY.asc` for signed-checksum verification. Release signing is complete for this beta; it does **not** make the release Stable. Physical bare-metal qualification (Wi-Fi, Bluetooth, audio, hardware GPU acceleration, suspend/resume, physical firmware and interactive installation) remains **NOT TESTED**. See the [Release Readiness Dashboard](docs/RELEASE_DASHBOARD.md) for the current gate status. Test in a VM first; use spare/backed-up hardware for any physical trials.

> **Will NEXUS OS work on your computer?** Most `x86_64` and `i386` PCs, laptops, Intel Macs (2006–2017), Bay Trail 32-bit UEFI tablets, Intel/AMD Chromebooks (via MrChromebox/`RW_LEGACY`), **plus ARM64 UEFI PCs, Raspberry Pi 4/5 (with EDK2 UEFI), Pinebook Pro (UEFI), and Apple Silicon VMs (UTM/Parallels/QEMU via `lite-arm64`)** are supported. Bare-metal Apple Silicon Macs (needing Asahi `m1n1`), ARM Chromebooks (needing Depthcharge FIT), and locked phones/consoles remain unsupported. See the **[Computer Compatibility Matrix & Unsupported Devices List](docs/HARDWARE_COMPATIBILITY.md#computer-class-compatibility--unsupported-devices)**.

---

## Quick Start

**Five steps from zero to a running NEXUS OS USB stick.** The **[Easy Download & USB Flash Guide](docs/DOWNLOAD_AND_USB_FLASH_GUIDE.md)** has the full edition-by-edition walkthrough, boot-menu keys, and troubleshooting.

**1. Pick your edition** (30-second cheat sheet):

| Your computer | Edition | ISO file |
|---|---|---|
| Modern 64-bit PC/laptop, **4 GB+ RAM** | Cinnamon (flagship) | `nexus-os-22.3-cinnamon-amd64.iso` |
| 64-bit PC/laptop, **2–4 GB RAM** | Xfce | `nexus-os-22.3-xfce-amd64.iso` |
| Older 64-bit PC, **1–2 GB RAM** | Lite LXQt | `nexus-os-22.3-lite-lxqt-amd64.iso` |
| Very low-RAM 64-bit PC, **512 MB–1 GB** | Lite Openbox | `nexus-os-22.3-lite-amd64.iso` |
| **True 32-bit** PC (Pentium M, Core Duo, early Atom…) | Lite 32-bit | `nexus-os-12-lite-i386.iso` |
| **ARM64 UEFI** PC, Raspberry Pi 4/5 (EDK2 UEFI), Pinebook Pro, Apple Silicon VM | Lite ARM64 | `nexus-os-12-lite-arm64.iso` |

**2. Download** the selected ISO asset(s) from the **[`v0.3.0-beta.2` release](https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases/tag/v0.3.0-beta.2)**. Also download `SHA256SUMS`, `SHA256SUMS.asc`, and `RELEASE_SIGNING_KEY.asc`. The four `amd64` editions are split into `.iso.part.00` + `.iso.part.01` because each GitHub release asset must be smaller than 2 GiB; `lite-i386` and `lite-arm64` are single ISO files.

**3. Verify the signed checksum manifest before trusting the downloaded files** (Linux):
   ```sh
   gpg --import RELEASE_SIGNING_KEY.asc
   gpg --fingerprint 8D457ABECF1694EB29A495D9DEAB18D151222D96
   gpg --verify SHA256SUMS.asc SHA256SUMS
   sha256sum -c --ignore-missing SHA256SUMS
   ```
   Confirm that the displayed key fingerprint is `8D457ABECF1694EB29A495D9DEAB18D151222D96`. The checksum command verifies files present in the current folder; run it again after reassembling a split ISO to check the completed image where its checksum is listed.

   Reassemble a split `amd64` ISO only after verifying the downloaded parts:
   ```sh
   # Linux / macOS
   cat nexus-os-22.3-<edition>-amd64.iso.part.* > nexus-os-22.3-<edition>-amd64.iso
   # Windows (cmd)
   copy /b nexus-os-22.3-<edition>-amd64.iso.part.00 + nexus-os-22.3-<edition>-amd64.iso.part.01 nexus-os-22.3-<edition>-amd64.iso
   ```
   *(On Linux, the NEXUS USB flasher also provides `--join-parts`; see its help and pass the signed manifest's `SHA256SUMS` file.)*

**4. Flash it to a USB stick** (**≥ 4 GB — flashing erases the whole stick**):
   - **Linux (recommended):** NEXUS's flasher refuses to touch internal disks and re-checks the SHA-256 before writing:
     ```sh
     bash linux/installer/nexus-usb-flash.sh --list-usb                 # find your stick (e.g. /dev/sdb — no partition number)
     bash linux/installer/nexus-usb-flash.sh --flash \
       --iso ~/Downloads/<iso> --device /dev/sdX \
       --sha256 ~/Downloads/<iso>.sha256 --dry-run                     # preview: writes nothing
     sudo bash linux/installer/nexus-usb-flash.sh --flash \
       --iso ~/Downloads/<iso> --device /dev/sdX \
       --sha256 ~/Downloads/<iso>.sha256 --yes-erase-usb                # real flash
     ```
   - **Windows:** [Rufus](https://rufus.ie) in **DD Image mode** · **macOS / any:** [balenaEtcher](https://etcher.balena.io).

**5. Boot it:** plug the stick into the target computer, tap the boot-menu key during power-on (`F12` / `F10` / `F9` / `Esc` / `Del`, or hold `Option` on Intel Macs), pick the USB entry (**UEFI:** `UEFI: <stick>` · older PCs: the entry without `UEFI:`), and explore the **live session first** — it never touches your hard drive until you run the installer.

> ⚠️ **Safety:** all 6 editions are qualified in QEMU virtual machines only — **not yet on physical bare-metal hardware**. Try the live session before installing, and back up anything important first.

---

## Contents

1. **[NEXUS OS Versions & Independent Edition Specs](#1-nexus-os-versions--independent-edition-specs)** — [1A. 64-bit x86](#1a-64-bit-x86_64-editions) · [1B. 32-bit x86](#1b-32-bit-i386--32-bit-firmware-editions) · [1C. 64-bit ARM](#1c-64-bit-arm-arm64--aarch64-edition)
2. **[Cross-Platform Ecosystem Support](#2-cross-platform-ecosystem-support-full-editions-cinnamon--xfce)** — Linux / Windows / Android / Apple tooling in `cinnamon` & `xfce`
3. **[Architecture & Key System Components](#3-architecture--key-system-components)** — ZRAM, app dispatcher, system bridge, Plymouth themes
4. **[How to Get or Build a NEXUS OS ISO](#4-how-to-get-or-build-a-nexus-os-iso)** — download a release, or build any edition from source
5. **[Try NEXUS OS Safely in a VM (QEMU)](#5-try-nexus-os-safely-in-a-vm-qemu)**
6. **[Install NEXUS OS on a PC](#6-install-nexus-os-on-a-pc)** — USB, boot menu, installer modes
7. **[Post-Install Usage & CLI Tools](#7-post-install-usage--cli-tools)** — first boot, Store, compatibility, security, recovery
8. **[Run the Browser Prototype & Validate Tests](#8-run-the-browser-prototype--validate-tests)**
- **[Documentation & Deep Dives](#documentation--deep-dives)** — full guide index

---

## 1. NEXUS OS Versions & Independent Edition Specs

NEXUS OS editions are organized into **three architecture sections** below:
1. **[1A. 64-Bit x86 (`x86_64`) Editions](#1a-64-bit-x86_64-editions)** — Flagship Cinnamon, Xfce, Lite LXQt, and Lite Openbox (all supporting **64-bit UEFI `BOOTX64.EFI`**, **32-bit IA32 UEFI `BOOTIA32.EFI`**, and **Legacy BIOS**).
2. **[1B. 32-Bit x86 (`i386` & 32-Bit Firmware) Editions](#1b-32-bit-i386--32-bit-firmware-editions)** — Pure 32-bit **NEXUS OS Lite `i386`** for 32-bit CPUs, plus **64-bit Lite on 32-bit IA32 UEFI** hardware.
3. **[1C. 64-Bit ARM (`arm64` / `aarch64`) Edition](#1c-64-bit-arm-arm64--aarch64-edition)** — Standalone **NEXUS OS Lite ARM64 (`lite-arm64`)** for ARM64 UEFI systems, Raspberry Pi 4/5 (EDK2 UEFI), and Apple Silicon / QEMU `aarch64` VMs.

---

### 1A. 64-Bit (`x86_64`) Editions

All four 64-bit editions share the `x86_64` Linux Mint 22.3 (Ubuntu 24.04 LTS) kernel, `systemd`, UFW firewall, `zstd` ZRAM swap (50% RAM), `nexus-launch-app`, `nexus-firstboot`, `nexus-control-centre`, `nexus-store-cli`, `nexus-security-cli`, `nexus-compat-cli`, and **dual-UEFI (`BOOTX64.EFI` + `BOOTIA32.EFI`) + Legacy BIOS** boot/install support.

| Spec | **Flagship Cinnamon** (`cinnamon`) | **Xfce** (`xfce`) | **Lite LXQt** (`lite-lxqt`) | **Lite Openbox** (`lite`) |
|---|---|---|---|---|
| **ISO Filename** | `nexus-os-22.3-cinnamon-amd64.iso` | `nexus-os-22.3-xfce-amd64.iso` | `nexus-os-22.3-lite-lxqt-amd64.iso` | `nexus-os-22.3-lite-amd64.iso` |
| **ISO Size (`v0.3.0-beta.2`)** | ~3.23 GiB (`3,468,328,960 B`, split `.part.00`/`.01` on Releases) | ~3.18 GiB (`3,409,686,528 B`, split `.part.00`/`.01` on Releases) | ~2.69 GiB (`2,891,685,888 B`, split `.part.00`/`.01` on Releases) | ~2.66 GiB (`2,860,648,448 B`, split `.part.00`/`.01` on Releases) |
| **Base OS & Arch** | Linux Mint 22.3 Cinnamon (`amd64`) | Linux Mint 22.3 Xfce (`amd64`) | Mint 22.3 Xfce base + LXQt (`amd64`) | Mint 22.3 Xfce base + Openbox (`amd64`) |
| **Firmware Support** | 64-bit UEFI, 32-bit IA32 UEFI, Legacy BIOS | 64-bit UEFI, 32-bit IA32 UEFI, Legacy BIOS | 64-bit UEFI, 32-bit IA32 UEFI, Legacy BIOS | 64-bit UEFI, 32-bit IA32 UEFI, Legacy BIOS |
| **Display / WM** | X11 · Cinnamon + Muffin (GTK3) | X11 · Xfce + Xfwm4 (GTK3) | X11 · LXQt + Openbox (Qt, no compositor) | X11 · Openbox + `tint2` (no compositor) |
| **Core Apps** | `nemo`, `gnome-terminal`, `gnome-system-monitor`, Firefox | `thunar`, `xfce4-terminal`, `xfce4-taskmanager`, Firefox | `pcmanfm-qt`, `qterminal`, `qps`, `lxqt-config` | `pcmanfm`, `lxterminal`, `lxtask`, `obconf` |
| **Preinstalled Browser** | Firefox | Firefox | None *(install `falkon` or `firefox` via Store)* | None *(install `falkon` or `firefox` via Store)* |
| **Cross-Platform Ecosystems** | **Full:** Linux + Windows (`wine`/`wine32`/`winetricks`) + Android (`adb`/`weston`/Waydroid-ready) + Apple interop (`ifuse`/`libimobiledevice`/`heif`/`hfsprogs`) | **Full:** Linux + Windows (`wine`/`wine32`/`winetricks`) + Android (`adb`/`weston`/Waydroid-ready) + Apple interop (`ifuse`/`libimobiledevice`/`heif`/`hfsprogs`) | Linux native (`apt` + optional Store runtimes kept off ISO) | Linux native (`apt` + optional Store runtimes kept off ISO) |
| **Minimum / Rec. RAM** | **2048 MiB** min · **4096 MiB+** rec | **2048 MiB** min · **4096 MiB+** rec | **512 MiB** exp · **1024 MiB+** rec | **512 MiB** exp · **1024 MiB+** rec |
| **Target Disk Space** | `>= 20 GiB` min (`32 GiB` target) | `>= 20 GiB` min (`32 GiB` target) | `>= 20 GiB` min (`32 GiB` target) | `>= 20 GiB` min (`32 GiB` target) |
| **Idle RAM (Live)** | 890 MiB @ 2G · 969 MiB @ 4G | 695 MiB @ 2G · 816 MiB @ 4G | 256 MiB @ 512M · 548 MiB @ 1G · 649 MiB @ 4G | 228 MiB @ 512M · 461 MiB @ 1G · 570 MiB @ 4G |
| **Idle RAM (Installed)** | Validated @ 2G & 4G | Validated @ 4G | 273 MiB @ 512M · 573 MiB @ 1G · 584 MiB @ 2G | 501 MiB @ 1G · 508 MiB @ 2G · 606 MiB @ 4G |

#### Independent 64-Bit Edition Profiles
- **NEXUS OS Flagship Cinnamon (`cinnamon`):** Complete modern desktop featuring Cinnamon + Muffin, `nemo` file manager, Mint-Y / NEXUS Dark theming, preinstalled Firefox, Flatpak + Flathub, AppImage FUSE2 (`libfuse2t64`), 64-bit & 32-bit Windows compatibility (`wine`, `wine32:i386`, `winetricks`), Android tooling (`adb`, `weston` nested Wayland, optional Waydroid container), and Apple device/media interoperability (`libimobiledevice-utils`, `ifuse`, `heif-gdk-pixbuf`, `hfsprogs`). Designed for modern desktops, workstations, and laptops with **4 GiB+ RAM** (`2 GiB` minimum).
- **NEXUS OS Xfce (`xfce`):** Classic low-overhead desktop with Xfce + Xfwm4, `thunar`, `xfce4-terminal`, preinstalled Firefox, and the **same full cross-platform ecosystem stack** (Linux APT/Flatpak/AppImage, Windows Wine/Winetricks, Android ADB/Weston/Waydroid-ready, and Apple iPhone/HEIF/HFS+ tools) at ~150–200 MiB lower idle RAM than Cinnamon. Ideal for **2–4 GiB+ RAM** systems needing full app compatibility.
- **NEXUS OS Lite LXQt (`lite-lxqt`):** Ultra-light Qt desktop pairing `lxqt-panel` with `openbox` (compositor disabled by default) and `pcmanfm-qt` + `qterminal` + `qps`. Strips LibreOffice, Snap, SDDM, ConnMan, and heavy runtimes so idle RAM stays around **256–273 MiB** on 512 MiB machines. Boots on 64-bit UEFI, 32-bit IA32 UEFI, and Legacy BIOS.
- **NEXUS OS Lite Openbox (`lite`):** Minimum-footprint 64-bit desktop using `openbox` + `tint2` + `pcmanfm` + `lxterminal` + `lxtask` + `NEXUS-Dark` Openbox window decorations (`228 MiB` live idle @ 512 MiB). Built for **512 MiB–1 GiB** older 64-bit PCs, virtual machines, and 32-bit-UEFI Bay Trail devices.

---

### 1B. 32-Bit (`i386` & 32-Bit Firmware) Editions

NEXUS OS covers **both** classes of 32-bit hardware independently:

| Spec | **NEXUS OS Lite 32-Bit** (`lite-i386`) | **64-Bit Lite on 32-Bit IA32 UEFI** (`lite` / `lite-lxqt`) |
|---|---|---|
| **Target Hardware** | **True 32-bit x86 CPUs** (Pentium M, Core Solo/Duo, early Intel Atom N270/N450, AMD Athlon XP/Sempron, older 32-bit laptops/netbooks) | **64-bit x86_64 CPUs locked to 32-bit IA32 UEFI firmware** (2013–2016 Intel Bay Trail / Cherry Trail tablets, budget laptops, and early 64-bit Intel Macs) |
| **ISO Filename** | `nexus-os-12-lite-i386.iso` | `nexus-os-22.3-lite-amd64.iso` / `nexus-os-22.3-lite-lxqt-amd64.iso` |
| **Base OS & Kernel** | **Debian 12 ("Bookworm") `i386`** · `linux-image-686` (`live-boot` + `systemd`) | **Linux Mint 22.3 (`amd64`)** · 64-bit Ubuntu 24.04 HWE kernel (`casper` + `systemd`) |
| **Boot Firmware** | **32-bit IA32 UEFI (`BOOTIA32.EFI`) + Legacy BIOS (`i386-pc` / Isolinux)** | **32-bit IA32 UEFI (`BOOTIA32.EFI`) + 64-bit UEFI (`BOOTX64.EFI`) + Legacy BIOS** |
| **Desktop / WM** | X11 · Openbox + `tint2` + LightDM (`NEXUS-Dark` theme, no compositor) | X11 · Openbox + `tint2` (`lite`) or LXQt + Openbox (`lite-lxqt`) |
| **Core Apps** | `pcmanfm`, `lxterminal`, `lxtask`, `obconf`, `geany`, `zramswap` | `pcmanfm`/`pcmanfm-qt`, `lxterminal`/`qterminal`, `lxtask`/`qps` |
| **Preinstalled Browser** | Optional (`firefox-esr` / `falkon` via `nexus-store-cli`) | Optional (`falkon` / `firefox` via `nexus-store-cli`) |
| **Minimum / Rec. RAM** | **512 MiB** min · **1024 MiB+** rec | **512 MiB** exp · **1024 MiB+** rec |
| **Target Disk Space** | `>= 10 GiB` min (`16–32 GiB` target) | `>= 20 GiB` min (`32 GiB` target) |
| **Installer Support** | `nexus-disk-install` (UEFI IA32 GPT ESP + BIOS MBR/GPT, LUKS2, dual-boot) | `nexus-disk-install` / Ubiquity (`i386-efi` & `x86_64-efi` dual-UEFI + BIOS) |

#### Why Two 32-Bit Paths Exist
- **Pure 32-bit CPUs (`lite-i386`):** Ubuntu 24.04 and Linux Mint 22.3 no longer ship 32-bit kernels or rootfs images. `lite-i386` is built cleanly from **Debian 12 `bookworm` (`i386`)** with `linux-image-686` so authentic 32-bit processors get modern `systemd`, `zstd` ZRAM, UFW firewall, `NEXUS-Dark` Openbox UI, and all `nexus-*` CLI tools.
- **64-bit CPUs with 32-bit IA32 UEFI (`lite` & `lite-lxqt`):** Many 2013–2016 Intel Atom Z37xx/x5 tablets, mini-PCs, and early Intel Macs have 64-bit CPUs paired with a 32-bit UEFI ROM that ignores `BOOTX64.EFI`. Every 64-bit NEXUS OS ISO now embeds `EFI/BOOT/BOOTIA32.EFI` (both in ISO9660 and inside `efi.img`), and `nexus-disk-install` installs `grub-efi-ia32` automatically when it detects 32-bit UEFI firmware.

---

### 1C. 64-Bit ARM (`arm64` / `aarch64`) Edition

| Spec | **NEXUS OS Lite ARM64** (`lite-arm64`) |
|---|---|
| **ISO Filename** | `nexus-os-12-lite-arm64.iso` |
| **Base OS & Kernel** | **Debian 12 ("Bookworm") `arm64`** · `linux-image-arm64` (`live-boot` + `systemd`) |
| **Boot Firmware** | **64-bit ARM64 UEFI (`EFI/BOOT/BOOTAA64.EFI`)** + hybrid GPT ESP |
| **Desktop / WM** | X11 · Openbox + `tint2` + LightDM (`NEXUS-Dark` theme, no compositor) |
| **Core Apps** | `pcmanfm`, `lxterminal`, `lxtask`, `obconf`, `zramswap`, `ufw`, `nexus-*` CLI tools |
| **Preinstalled Browser** | Optional (`firefox-esr` via `--with-browser` or `nexus-store-cli`) |
| **Minimum / Rec. RAM** | **512 MiB** min · **1024 MiB+** rec |
| **Target Disk Space** | `>= 10 GiB` min (`16–32 GiB` target) |
| **Supported ARM64 Targets** | ARM64 SystemReady/UEFI PCs & servers, Raspberry Pi 4 / 5 / 400 (with EDK2 UEFI), Pinebook Pro (U-Boot UEFI), Apple Silicon M1–M4 **VMs** (UTM / Parallels / QEMU `aarch64`) |
| **Not Supported Bare-Metal** | Bare-metal Apple Silicon (needs Asahi `m1n1`), ARM Chromebooks (needs Depthcharge FIT), locked phones/tablets/consoles; Snapdragon Copilot+ laptops need SoC-specific DTB/firmware |

---

### Browser Prototype (`index.html` + `app.js`)
- Runs locally in any modern browser (`http://localhost:4173`) with zero installation.
- Includes desktop shell, window manager, Control Centre, File Manager (via browser File System Access API on a user-chosen folder), local-autosave Notes, Software Centre catalog, **Cross-Platform Compatibility Centre**, offline **Quantum Learning Studio** (lessons + single-qubit state-vector simulator), and strict native-capability boundaries (never fabricates hardware telemetry or fake Bash execution).

---

## 2. Cross-Platform Ecosystem Support (Full Editions: `cinnamon` & `xfce`)

Full 64-bit NEXUS OS editions (`cinnamon` and `xfce`) provide integrated tooling across **all four desktop/mobile ecosystems**, while reporting ABI and licensing limits honestly via `nexus-compat-cli`:

| Ecosystem | Formats & Protocols | Preinstalled / Integrated in `cinnamon` & `xfce` | Optional / Honest Boundaries |
|---|---|---|---|
| **Linux** | `.deb`, Flatpak, `.AppImage`, ELF, `.jar` | `apt`, `flatpak` (+ Flathub remote), `libfuse2t64` (AppImage FUSE2), native ELF, optional `default-jre` (`.jar`) | Snap excluded by default; `.rpm` packages inspected read-only with Flatpak/`.deb` (`alien`) guidance |
| **Windows / DOS** | `.exe` (32/64-bit), `.msi`, legacy DOS `.com`/MZ | `wine`, `wine32:i386` (via `i386` multiarch), `winetricks`, isolated prefixes | Optional **Bottles** (DXVK/VKD3D + VC++/.NET), **DOSBox** (DOS/Win16), Steam Proton / Lutris; `.msix`/`.appx` UWP and kernel anti-cheat remain **Unsupported** |
| **Android** | `.apk`, ADB USB/Wi-Fi | `adb` (Android Debug Bridge), `weston` (nested Wayland on X11) | Optional Waydroid LXC container (`nexus-compat-cli install-runtime waydroid`, requires 3.5+ GiB RAM & `binder_linux`); Google Play Services / Play Integrity are **not** bundled |
| **Apple (macOS / iOS)** | iPhone/iPad USB, `.heic`/`.heif`, HFS+, Intel Mac hardware | `libimobiledevice-utils` + `ifuse` (iOS USB file mount), `heif-gdk-pixbuf` (HEIC photos), `hfsprogs` (macOS HFS+ volumes), Intel Mac dual-UEFI (`BOOTX64.EFI` + `BOOTIA32.EFI`) | **Direct execution of `.dmg`, `.pkg`, `.app`, and `.ipa` binaries is Unsupported** on Linux (Darwin Mach-O ABI, FairPlay DRM, Apple licensing); Compatibility Centre directs users to iCloud/Apple Web Apps or native Linux equivalents |

*(Lite editions — `lite`, `lite-lxqt`, `lite-i386`, and `lite-arm64` — intentionally omit `wine`, `weston`, and `waydroid` from default ISO manifests to keep memory footprints around `140–273 MiB`, while preserving `nexus-compat-cli` for hardware/binary inspection and optional on-demand runtime installation.)*

---

## 3. Architecture & Key System Components

1. **ZRAM & Low-RAM Optimization (`zram-tools` / `zramswap` + `linux/lite/configure-zram.sh`):**
   - Configured with `zstd` compression at 50% of physical RAM (`~2.8x–4.8x` compression ratio observed across `512–4096 MiB` QEMU tiers, `0` OOM kills).
   - Lite editions purge heavy preinstalled bloat (`libreoffice`, `snapd`, `sddm`, `connman`, default browser) and disable compositing by default.
   - `fwupd` background metadata refreshes are guarded off on VMs and `< 1024 MiB` systems (`ConditionVirtualization=no`, `ConditionMemory=>=1024M`).

2. **Unified App Dispatcher (`nexus-launch-app`):**
   - Desktop shortcuts and menus across all 6 editions (`cinnamon`, `xfce`, `lite-lxqt`, `lite`, `lite-i386`, `lite-arm64`) call `nexus-launch-app <role>` (`files`, `browser`, `terminal`, `monitor`, `settings`, `store`, `firstboot`, `installer`, `usb-flash`, `gaming`, `security`, `wallpaper`, `performance`, `compatibility`, `quantum`), automatically launching the native tool installed in that edition.
   - On Lite editions without a preinstalled browser, launching `browser` or `quantum` prompts to install `falkon`, `firefox-esr`, or `firefox` via `nexus-store-cli`.

3. **Native System Bridge (`nexus-system-bridge.service`):**
   - Local loopback-only HTTP service (`127.0.0.1`) using a per-user `0o600` runtime token.
   - Provides real `/proc`/`/sys` telemetry, real GNU Bash PTY sessions, `$HOME`-jailed file APIs, `apt` / `flatpak` / `mintupdate` store status, UFW/LUKS/Secure Boot security status, magic-byte file inspection (`.deb`, `.exe`, `.msi`, `.AppImage`, `.apk`, `.ipa`, `.dmg`, `.pkg`), Gaming Hub checks, and hardware diagnostics.

4. **Browser Choice on Lite Editions (Measured 6-Tab QEMU Benchmark):**
   - **Falkon:** Fastest cold launch (`0.65–1.24s`) and lowest 6-tab RAM delta at 1024 MiB (`154.7 MiB` LXQt / `175.3 MiB` Openbox).
   - **Firefox / Firefox ESR:** Full web compatibility across modern web apps on `1024+ MiB` systems (`334–355 MiB` 6-tab delta on 64-bit).

5. **6-Edition Plymouth Boot Splash Themes (`linux/branding/plymouth/`):**
   - Each NEXUS OS edition ships its own dedicated Plymouth theme (`nexus-horizon-dawn` for `cinnamon`, `nexus-single-stroke` for `xfce`, `nexus-obsidian-prism` for `lite-lxqt`, `nexus-lite-telemetry` for `lite`, `nexus-amber-phosphor` for `lite-i386`, and `nexus-silicon-pulse` for `lite-arm64`) with weighted `0%–100%` boot progress and LUKS2 unlock prompts installed via `install-nexus-plymouth.sh`.

→ Full guide index: **[Documentation & Deep Dives](#documentation--deep-dives)**.

---

## 4. How to Get or Build a NEXUS OS ISO

### Option A — Download a Pre-Built ISO (Recommended)

1. Open the **[`v0.3.0-beta.2` release](https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases/tag/v0.3.0-beta.2)** and download the file(s) for your edition plus the unified `SHA256SUMS`:
   - **`lite-i386` / `lite-arm64` (< 2 GiB):** a single `.iso` file.
   - **`cinnamon` / `xfce` / `lite` / `lite-lxqt` (> 2 GiB):** two parts, `.iso.part.00` + `.iso.part.01` — reassemble them first (see [Quick Start step 2](#quick-start), or use `nexus-usb-flash --join-parts`).
2. Verify what you downloaded:
   ```sh
   sha256sum -c --ignore-missing SHA256SUMS
   ```
3. Continue with the **[Easy Download & USB Flash Guide](docs/DOWNLOAD_AND_USB_FLASH_GUIDE.md)** for flashing and booting, or jump to **[§6 Install NEXUS OS on a PC](#6-install-nexus-os-on-a-pc)**.

*Prefer CI artifacts?* Single-file, unsplit `.zip` artifacts for every edition are available from the green **[`49298126611`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49298126611)** run (`17/17` PASS — see the guide's Method B).

### Option B — Build Any Edition from Source (Ubuntu/Debian Linux host)

All seven edition names go through **one entry point** — `linux/build/build-nexus-iso.sh` automatically selects the right config, package manifest, and work directory, and delegates `lite-i386` / `lite-arm64` to their Debian debootstrap builders:

```sh
# 1. Check host prerequisites for your edition
#    (cinnamon | xfce | lite | lite-lxqt | lite-i386 | lite-arm64)
bash linux/build/check-build-prereqs.sh --edition xfce

# 2. Fetch + GPG-verify the Linux Mint 22.3 base ISO — ONLY for the four Mint editions.
#    (lite-i386 and lite-arm64 skip this step: they bootstrap Debian 12 automatically.)
bash scripts/download-linux-mint.sh --edition xfce       # base for xfce, lite, lite-lxqt
bash scripts/download-linux-mint.sh --edition cinnamon   # base for cinnamon

# 3. Build the ISO (output lands in build/iso/out/)
sudo bash linux/build/build-nexus-iso.sh --edition xfce

# 4. Verify: ISO integrity, boot entries (BOOTX64.EFI + BOOTIA32.EFI / BOOTAA64.EFI),
#    per-edition Plymouth theme in casper/initrd, and SHA-256
bash linux/build/verify-nexus-iso.sh --edition xfce
```

Useful `build-nexus-iso.sh` flags: `--dry-run` (validate the plan without root), `--check` (prerequisites only), `--with-gaming` / `--with-dev` (extra package sets, `cinnamon`/`xfce` only). The Debian editions additionally need `debootstrap`, `xorriso`, `squashfs-tools`, `grub-pc-bin` + `grub-efi-ia32-bin` (`lite-i386`), and `qemu-user-binfmt` or `qemu-user-static` when cross-building `lite-arm64` from an x86_64 host.

Dedicated per-edition entry points with identical defaults (kept for CI and narrower scopes):

```sh
sudo bash linux/lite/build-nexus-lite-iso.sh            # = --edition lite
sudo bash linux/lite/scripts/build-nexus-lite-lxqt-iso.sh   # = --edition lite-lxqt
sudo bash linux/build/build-nexus-i386-iso.sh           # = --edition lite-i386 (auto-delegated)
sudo bash linux/build/build-nexus-arm64-iso.sh          # = --edition lite-arm64 (auto-delegated)
```

Full pipeline details (CI automation, release publishing, asset splitting): **[ISO Build Guide](docs/ISO_BUILD.md)**.

---

## 5. Try NEXUS OS Safely in a VM (QEMU)

The included QEMU launcher boots disposable virtual disks under `build/qemu/` without touching host storage:

```sh
# 64-bit UEFI VM (e.g. lite-lxqt, cinnamon, xfce, or lite)
bash scripts/launch-qemu.sh --edition lite-lxqt --profile minimum --installer-first

# 32-bit i386 VM (uses qemu-system-i386 automatically)
bash scripts/launch-qemu.sh --edition lite-i386 --profile minimum --installer-first

# 64-bit ARM64 UEFI VM (uses qemu-system-aarch64 + AAVMF automatically)
bash scripts/launch-qemu.sh --edition lite-arm64 --profile minimum --installer-first

# Boot directly from the installed virtual disk after installation
bash scripts/launch-qemu.sh --edition lite-lxqt --profile minimum --disk-only
```

*(Override VM settings with `NEXUS_RAM_MB=2048 NEXUS_CPUS=2 NEXUS_QEMU_ACCEL=kvm` on Linux hosts with KVM. `--profile minimum` = 2 vCPUs / 4096 MiB / 30 G disk; `--profile recommended` = 4 vCPUs / 8192 MiB / 50 G disk.)*

---

## 6. Install NEXUS OS on a PC

1. **Create a bootable USB drive** (**warning: replaces all data on your USB stick**):
   - Follow the **[Easy Download & USB Flash Guide](docs/DOWNLOAD_AND_USB_FLASH_GUIDE.md)**, use the **Editions & USB Flash Hub** inside the Welcome app (Polkit-authenticated), or run NEXUS's safety-guarded CLI flasher (refuses internal disks; reassembles split release parts with `--join-parts`):
     ```sh
     bash linux/installer/nexus-usb-flash.sh --list-usb
     sudo bash linux/installer/nexus-usb-flash.sh --flash \
       --iso build/iso/out/nexus-os-22.3-xfce-amd64.iso \
       --device /dev/sdX --sha256 build/iso/out/nexus-os-22.3-xfce-amd64.iso.sha256 --yes-erase-usb
     ```
   - *(On Windows, use **Rufus in DD Image mode** or **balenaEtcher**.)*
2. **Boot the live session:** Open your boot menu (`F12`, `F10`, `F9`, `Esc`, `Del`, or `Option/Alt` on Intel Macs), select the USB drive (**64-bit UEFI**, **32-bit IA32 UEFI**, or **Legacy BIOS**), and wait for the live desktop.
3. **Run preflight & launch the installer** via the desktop **Install NEXUS OS** shortcut or terminal:
   ```sh
   nexus-install-preflight --json
   nexus-installer-launcher --launch
   ```
   *(On `lite-i386` or `< 850 MiB` RAM systems where Ubiquity GTK is omitted/heavy, `nexus-installer-launcher --launch` automatically launches the guided **`nexus-lite-wizard`** wrapping `nexus-disk-install`.)*
4. **Choose your partitioning mode:**
   - **Erase disk and install NEXUS OS** (dedicated disk)
   - **Encrypt with LUKS2** (full-disk encryption)
   - **Install alongside existing OS** (dual-boot; preserves existing ESP + OS partitions)
   - **Something else** (manual partitioning)
5. **Restart & remove USB** when installation completes.

---

## 7. Post-Install Usage & CLI Tools

```sh
# First-boot summary & setup
nexus-firstboot

# Install a web browser on Lite editions
nexus-store-cli install apt falkon       # lightweight (64-bit & i386)
nexus-store-cli install apt firefox-esr  # 32-bit & 64-bit ESR
nexus-store-cli install apt firefox      # 64-bit Mint standard Firefox

# Reassemble a split >2 GiB release download and verify every part + the full ISO
nexus-usb-flash --join-parts --iso ~/Downloads/nexus-os-22.3-xfce-amd64.iso --sha256 ~/Downloads/SHA256SUMS

# Cross-platform compatibility inspection & runtime setup
nexus-compat-cli status
nexus-compat-cli inspect /path/to/app.exe
nexus-compat-cli install-runtime bottles --confirm    # Windows apps via Bottles + DXVK (Flatpak)
nexus-compat-cli install-runtime dosbox --confirm     # MS-DOS / Win16 apps
nexus-compat-cli install-runtime java --confirm       # Cross-platform .jar apps
nexus-compat-cli install-runtime waydroid --confirm   # Optional Android container (4+ GiB RAM)

# Built-in system, security, performance, hardware, Chromebook & recovery tools
nexus-control-centre status
nexus-wallpaper list
nexus-performance-cli overview
nexus-security-cli status
nexus-gaming-cli status
nexus-hw-inventory --json
nexus-hw-diagnostics --json
nexus-chromebook-setup --status --json
nexus-usb-flash --list-usb
nexus-recovery --diagnose
```

---

## 8. Run the Browser Prototype & Validate Tests

```sh
# Launch the browser prototype (any static file server works)
python3 -m http.server 4173   # or: npm run dev  (same command)
# Open http://localhost:4173

# Run the full repository validation suite (the same gate CI runs)
npm test                      # = bash scripts/check-foundation.sh

# Individual validation suites
node scripts/check-phase22-compatibility.js
node scripts/check-phase23-validation.js
bash linux/security/nexus-security-audit.sh --repo-only --repo . --strict
```

---

## Documentation & Deep Dives

| Guide | What's inside |
|---|---|
| **[Easy Download & USB Flash Guide](docs/DOWNLOAD_AND_USB_FLASH_GUIDE.md)** | Step-by-step edition picking, download, checksum verification, USB flashing, boot-menu keys, troubleshooting |
| **[ISO Build Guide](docs/ISO_BUILD.md)** | Full build pipeline, host prerequisites, CI automation, release publishing & 2 GiB asset splitting |
| **[Standard vs. Lite Editions](docs/STANDARD_VS_LITE_EDITIONS.md)** | When to choose which edition, qualification summary, maturity matrix |
| **[NEXUS Lite](docs/NEXUS_LITE.md)** | Lite editions' design goals, RAM targets, and profiles |
| **[Hardware Compatibility Matrix](docs/HARDWARE_COMPATIBILITY.md)** | Supported / unsupported machines, compatibility database, firmware notes |
| **[Phase 23 Bootable ISO Validation](docs/PHASE_23_BOOTABLE_ISO_VALIDATION.md)** | QEMU validation methodology, acceptance criteria, and results |
| **[Recovery & Boot](docs/RECOVERY_AND_BOOT.md)** | LUKS2 unlock, initramfs rebuild, dual-boot preservation, recovery modes |
| **[Branding & Plymouth Guide](linux/branding/README.md)** | Edition branding, unified launcher, desktop entries, boot-splash themes |
| **[Release Readiness Dashboard](docs/RELEASE_DASHBOARD.md)** | Per-edition maturity status and the bare-metal `HOLD` decision |
| **[Hardware Testing Guide](docs/HARDWARE_TESTING_GUIDE.md)** | Bare-metal qualification programme (Stage A/B) — currently `NOT TESTED` |

Additional reference material lives under [`docs/`](docs/) — including release readiness ([`RELEASE_READINESS_REPORT.md`](docs/RELEASE_READINESS_REPORT.md)), installer architecture ([`INSTALLER_ARCHITECTURE.md`](docs/INSTALLER_ARCHITECTURE.md)), and the preinstalled-apps milestone ([`PREINSTALLED_APPS.md`](docs/PREINSTALLED_APPS.md)).
