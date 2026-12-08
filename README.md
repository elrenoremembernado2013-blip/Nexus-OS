# NEXUS OS — Editions, Architecture, Specs & Installation Guide

NEXUS OS is a **four-edition Linux distribution** built on **Linux Mint 22.3 (Ubuntu 24.04 LTS "Noble", `x86_64`)**, paired with a standalone **browser-based desktop prototype**. The browser prototype runs in any web browser and does not manage host hardware; the four Linux editions are full bootable/installable native operating systems.

> **Current validation status:** All four Linux editions are built reproducibly and validated end-to-end in QEMU (`47092748540` — UEFI & BIOS boot, live desktop, Ubiquity installation, 3-reboot persistence, ZRAM pressure, LUKS2 encryption, dual-boot preservation, and UEFI Secure Boot). **Bare-metal physical hardware (Wi-Fi, Bluetooth, audio, hardware GPU acceleration, suspend/resume) has not yet been qualified**, and public signed releases are not yet published. Test in a VM or on spare/backed-up hardware first.

---

## 1. NEXUS OS Versions & Technical Specs

### Linux Edition Comparison

| Spec | **Cinnamon** (`cinnamon`) | **Xfce** (`xfce`) | **Lite LXQt** (`lite-lxqt`) | **Lite Openbox** (`lite`) |
|---|---|---|---|---|
| **ISO Filename** | `nexus-os-22.3-cinnamon-amd64.iso` | `nexus-os-22.3-xfce-amd64.iso` | `nexus-os-22.3-lite-lxqt-amd64.iso` | `nexus-os-22.3-lite-amd64.iso` |
| **ISO Size (CI)** | ~2.88 GiB (`3,089,698,816 B`) | ~2.82 GiB (`3,030,921,216 B`) | ~2.68 GiB (`2,875,232,256 B`) | ~2.65 GiB (`2,844,176,384 B`) |
| **Base OS** | Linux Mint 22.3 Cinnamon (Ubuntu 24.04) | Linux Mint 22.3 Xfce (Ubuntu 24.04) | Mint 22.3 Xfce base + LXQt | Mint 22.3 Xfce base + Openbox |
| **Architecture / Init** | `x86_64`, `systemd`, GRUB (UEFI + BIOS) | `x86_64`, `systemd`, GRUB (UEFI + BIOS) | `x86_64`, `systemd`, GRUB (UEFI + BIOS) | `x86_64`, `systemd`, GRUB (UEFI + BIOS) |
| **Display / WM / Compositor** | X11 · Cinnamon + Muffin (GTK3) | X11 · Xfce + Xfwm4 (GTK3) | X11 · LXQt + Openbox (Qt, no compositor) | X11 · Openbox + `tint2` (no compositor) |
| **File Manager** | `nemo` | `thunar` | `pcmanfm-qt` | `pcmanfm` |
| **Terminal** | `gnome-terminal` | `xfce4-terminal` | `qterminal` | `lxterminal` |
| **System Monitor** | `gnome-system-monitor` | `xfce4-taskmanager` | `qps` | `lxtask` |
| **Settings UI** | `cinnamon-settings` | `xfce4-settings-manager` | `lxqt-config` | `obconf` / `xfce4-settings-manager` |
| **Preinstalled Browser** | Firefox | Firefox | None *(install via Store)* | None *(install via Store)* |
| **Minimum RAM** | **2048 MiB** | **2048 MiB** | **512 MiB** (experimental) | **512 MiB** (experimental) |
| **Recommended RAM** | **4096 MiB+** | **4096 MiB+** | **1024 MiB+** | **1024 MiB+** |
| **Target Disk Space** | `>= 20 GiB` min (`32 GiB` target) | `>= 20 GiB` min (`32 GiB` target) | `>= 20 GiB` min (`32 GiB` target) | `>= 20 GiB` min (`32 GiB` target) |
| **Measured Idle RAM (Live)** | 890 MiB @ 2G · 969 MiB @ 4G | 695 MiB @ 2G · 816 MiB @ 4G | 256 MiB @ 512M · 428 MiB @ 768M · 548 MiB @ 1G · 566 MiB @ 2G · 649 MiB @ 4G | 228 MiB @ 512M · 387 MiB @ 768M · 461 MiB @ 1G · 493 MiB @ 2G · 570 MiB @ 4G |
| **Measured Idle RAM (Installed)** | Validated @ 2G & 4G | Validated @ 4G | 273 MiB @ 512M · 459 MiB @ 768M · 573 MiB @ 1G · 584 MiB @ 2G | 501 MiB @ 1G · 508 MiB @ 2G · 606 MiB @ 4G |
| **Best For** | Full modern desktop on >= 2–4 GiB RAM | Classic lightweight desktop with full Mint apps | Low-RAM PCs & Chromebooks wanting a full desktop bar/menu | Lowest possible RAM footprint (`openbox` + `tint2`) |

### Browser Prototype (`index.html` + `app.js`)
- Runs locally in any modern browser (`http://localhost:4173`) with zero installation.
- Includes desktop shell, window manager, Control Centre, File Manager (via browser File System Access API on a user-chosen folder), local-autosave Notes, Software Centre catalog, offline **Quantum Learning Studio** (lessons + single-qubit state-vector simulator), and strict native-capability boundaries (never fabricates hardware telemetry or fake Bash execution).

---

## 2. How NEXUS OS Works (Architecture & Key Facts)

1. **ZRAM & Low-RAM Optimization (`zramswap` + `configure-zram.sh`):**
   - Configured with `zstd` compression at 50% of physical RAM (`~2.8x–4.8x` compression ratio observed across `512–4096 MiB` QEMU tiers, `0` OOM kills).
   - Both Lite editions purge heavy preinstalled bloat (`libreoffice`, `snapd`, `sddm`, `connman`, default browser) and disable compositing by default.
   - `fwupd` background metadata refreshes are guarded off on VMs and `< 1024 MiB` systems (`ConditionVirtualization=no`, `ConditionMemory=>=1024M`) to prevent background RAM spikes on 512 MiB machines.

2. **Unified App Dispatcher (`nexus-launch-app`):**
   - Desktop shortcuts and menus across all 4 editions call `nexus-launch-app <role>` (`files`, `browser`, `terminal`, `monitor`, `settings`, `store`, `firstboot`, `gaming`, `security`, `wallpaper`, `performance`, `compatibility`, `quantum`), automatically launching the native tool installed in that edition.
   - On Lite editions (which ship without a preinstalled browser to save RAM/disk), launching `browser` or `quantum` prompts the user to install `falkon` or `firefox` via `nexus-store-cli`.

3. **Native System Bridge (`nexus-system-bridge.service`):**
   - Local loopback-only HTTP service (`127.0.0.1`) using a per-user `0o600` runtime token.
   - Provides real `/proc`/`/sys` telemetry, real GNU Bash PTY sessions, `$HOME`-jailed file APIs, `apt` / `flatpak` / `mintupdate` store status, UFW/LUKS/Secure Boot security status, magic-byte file inspection (`.deb`, `.exe`, `.apk`, `.ipa`), Gaming Hub checks, and hardware diagnostics.

4. **Browser Choice on Lite Editions (Measured 6-Tab QEMU Benchmark):**
   - **Falkon:** Fastest cold launch (`0.65–1.24s`) and lowest 6-tab RAM delta at 1024 MiB (`154.7 MiB` LXQt / `175.3 MiB` Openbox).
   - **Firefox:** `1.16–1.80s` start, `334–355 MiB` delta at 1024 MiB, reliably maps all 6 heavy tabs at `1024 / 2048 / 4096 MiB`.

5. **Verified CI Test Coverage (Run `47092748540` — 15/15 Jobs Passed):**
   - **Boot & Install:** UEFI (`OVMF`) and Legacy BIOS installs, 3-reboot persistence verification, `0` failed systemd units, `0` journal errors.
   - **Partitioning & Security:** Guided erase, Manual GPT preserving extra data partitions, Stale-mount Recovery, **Dual-boot** preserving existing ESP + NTFS partitions, **LUKS2** encrypted install + wrong/correct passphrase unlock + 2-boot persistence, and **UEFI Secure Boot** (`shimx64.efi` + `grubx64.efi` + signed kernel PE verification).

See [Standard vs. Lite Editions](docs/STANDARD_VS_LITE_EDITIONS.md), [NEXUS Lite](docs/NEXUS_LITE.md), [ISO Build Guide](docs/ISO_BUILD.md), and [Phase 23 Validation](docs/PHASE_23_BOOTABLE_ISO_VALIDATION.md) for deep dives.

---

## 3. How to Get a NEXUS OS ISO

### Option A — Download CI-built ISOs
From a passing **Build NEXUS ISOs and QEMU RAM Matrix** workflow run in GitHub Actions, download the artifact you want (`nexus-iso-cinnamon`, `nexus-iso-xfce`, `nexus-iso-lite-lxqt`, or `nexus-iso-lite`), extract it, and verify its checksum:

```sh
sha256sum -c nexus-os-22.3-<edition>-amd64.iso.sha256
```

### Option B — Build an ISO from source (Ubuntu/Debian Linux host)
```sh
# 1. Verify host build prerequisites & download + GPG-verify Linux Mint 22.3 base ISO
bash linux/build/check-build-prereqs.sh
bash scripts/download-linux-mint.sh --edition xfce       # base for xfce, lite, or lite-lxqt
# or:
bash scripts/download-linux-mint.sh --edition cinnamon   # base for cinnamon

# 2. Build the chosen edition (output in build/iso/out/)
sudo bash linux/build/build-nexus-iso.sh --edition cinnamon
# or:
sudo bash linux/build/build-nexus-iso.sh --edition xfce
# or:
sudo bash linux/lite/scripts/build-nexus-lite-lxqt-iso.sh
# or:
sudo bash linux/lite/build-nexus-lite-iso.sh

# 3. Verify ISO integrity & SHA-256
bash linux/build/verify-nexus-iso.sh --edition <edition>
```

---

## 4. Try NEXUS OS Safely in a VM (QEMU)

The included QEMU launcher boots disposable UEFI virtual disks under `build/qemu/` without touching host storage:

```sh
# Boot the live installer ISO (4096 MiB RAM, 30G disposable qcow2 disk)
bash scripts/launch-qemu.sh --edition lite-lxqt --profile minimum --installer-first

# Boot directly from the installed virtual disk after installation
bash scripts/launch-qemu.sh --edition lite-lxqt --profile minimum --disk-only
```

*(Override VM settings with `NEXUS_RAM_MB=2048 NEXUS_CPUS=2 NEXUS_QEMU_ACCEL=kvm` on Linux hosts with KVM.)*

---

## 5. Install NEXUS OS on a PC

1. **Create a bootable USB drive** (**warning: replaces all data on `/dev/sdX`**):
   ```sh
   lsblk -d -o NAME,SIZE,MODEL
   sudo dd if=build/iso/out/nexus-os-22.3-<edition>-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
   ```
   *(Or use Balena Etcher, Fedora Media Writer, or Rufus in DD-image mode.)*
2. **Boot the live session:** Open your boot menu (`F12`, `F10`, `Esc`, or `Del`), select the USB drive (**UEFI** recommended; Legacy BIOS also supported), and wait for the live desktop.
3. **Run preflight & launch the installer** via the desktop **Install NEXUS OS** shortcut or terminal:
   ```sh
   nexus-install-preflight --json
   nexus-installer-launcher --launch
   ```
   *(Pass `--force-low-ram` on `< 850 MiB` RAM machines if prompted.)*
4. **Choose your partitioning mode in Ubiquity:**
   - **Erase disk and install NEXUS OS** (dedicated disk)
   - **Encrypt with LUKS2** (full-disk encryption)
   - **Install alongside existing OS** (dual-boot; preserves existing ESP + OS partitions)
   - **Something else** (manual partitioning)
5. **Restart & remove USB** when installation completes.

---

## 6. Post-Install Usage & CLI Tools

```sh
# First-boot summary & setup
nexus-firstboot

# Install a web browser on Lite LXQt / Lite Openbox
nexus-store-cli install apt falkon     # lightweight
# or:
nexus-store-cli install apt firefox    # full Firefox

# Offline Quantum Learning Studio (requires a browser installed)
nexus-launch-app quantum

# Built-in system, security, performance, hardware & recovery tools
nexus-control-centre-cli --help
nexus-wallpaper list
nexus-performance-cli overview
nexus-security-cli status
nexus-gaming-cli status
nexus-compat-cli status
nexus-hw-inventory --json
nexus-hw-diagnostics --json
nexus-recovery --diagnose
```

---

## 7. Run the Browser Prototype & Validate Tests

```sh
# Launch browser prototype
python3 -m http.server 4173   # or: npm run dev
# Open http://localhost:4173

# Run repository validation suite
bash scripts/check-foundation.sh   # or: npm test
```
