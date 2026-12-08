# NEXUS OS — Linux Distribution & Desktop Prototype

NEXUS OS includes a **four-edition Linux Mint 22.3 (Ubuntu 24.04 LTS "Noble") distribution** with reproducible ISO builds, plus a lightweight **browser-based desktop prototype**. The browser prototype does not control host hardware; the Linux editions are separate native OS builds.

> **Engineering-stage notice:** All four Linux editions are validated in QEMU (live boot, graphical desktop, Ubiquity installation, LUKS2, dual-boot, Secure Boot, and multi-reboot persistence), but **bare-metal physical hardware (GPU acceleration, Wi-Fi, Bluetooth, audio, suspend/resume) has not yet been qualified**, and signed public releases are not yet published. Test in a VM or on spare/backed-up hardware first.

---

## 1. NEXUS OS Editions (Which Version Should I Use?)

| Edition | ISO Filename | Desktop Environment | Preinstalled Browser | Tested RAM (QEMU) | Best For |
|---|---|---|---|---|---|
| **Cinnamon** | `nexus-os-22.3-cinnamon-amd64.iso` | Cinnamon | Firefox | **2 GiB min / 4 GiB+ rec.** | Full modern desktop experience |
| **Xfce** | `nexus-os-22.3-xfce-amd64.iso` | Xfce | Firefox | **2 GiB min / 4 GiB+ rec.** | Classic lightweight desktop with full Mint app suite |
| **Lite LXQt** | `nexus-os-22.3-lite-lxqt-amd64.iso` | LXQt + Openbox | None *(install via Store)* | **512 MiB min / 1–2 GiB+ rec.** | Older PCs & Chromebooks wanting a modern panel/menu UX |
| **Lite Openbox** | `nexus-os-22.3-lite-amd64.iso` | Openbox + tint2 | None *(install via Store)* | **512 MiB min / 1–2 GiB+ rec.** | Ultra-minimal RAM footprint (`zram` + minimal session) |

All four editions include `zramswap` compressed swap, UFW firewall, `nexus-system-bridge`, the offline NEXUS UI / Quantum Learning Studio bundle, and the NEXUS CLI suite. See [Standard vs. Lite Editions](docs/STANDARD_VS_LITE_EDITIONS.md) and [NEXUS Lite](docs/NEXUS_LITE.md) for architecture details.

---

## 2. How to Get a NEXUS OS ISO

### Option A — Download CI-built ISOs
From a passing **Build NEXUS ISOs and QEMU RAM Matrix** run in GitHub Actions, download the edition artifact you want (`nexus-iso-cinnamon`, `nexus-iso-xfce`, `nexus-iso-lite-lxqt`, or `nexus-iso-lite`), unzip it, and verify the checksum:

```sh
sha256sum -c nexus-os-22.3-<edition>-amd64.iso.sha256
```

### Option B — Build an ISO from source (Ubuntu/Debian Linux host)
```sh
# 1. Check build dependencies and download + GPG-verify the Linux Mint 22.3 base ISO
bash linux/build/check-build-prereqs.sh
bash scripts/download-linux-mint.sh --edition xfce       # use for xfce, lite, or lite-lxqt
# or:
bash scripts/download-linux-mint.sh --edition cinnamon   # use for cinnamon

# 2. Build the edition ISO (output placed in build/iso/out/)
sudo bash linux/build/build-nexus-iso.sh --edition cinnamon
# or:
sudo bash linux/build/build-nexus-iso.sh --edition xfce
# or:
sudo bash linux/lite/scripts/build-nexus-lite-lxqt-iso.sh
# or:
sudo bash linux/lite/build-nexus-lite-iso.sh

# 3. Verify the generated ISO and SHA-256 manifest
bash linux/build/verify-nexus-iso.sh --edition <edition>
```

See [ISO Build Guide](docs/ISO_BUILD.md) for host dependencies and build options.

---

## 3. Try NEXUS OS Safely in a VM (QEMU)

You can test any built ISO using disposable UEFI virtual disks under `build/qemu/` (host disks are never touched):

```sh
# Boot the live installer ISO (4096 MiB RAM, 30G disposable qcow2 disk)
bash scripts/launch-qemu.sh --edition lite-lxqt --profile minimum --installer-first

# After completing installation inside the VM, boot from the installed disk
bash scripts/launch-qemu.sh --edition lite-lxqt --profile minimum --disk-only
```

Set `NEXUS_RAM_MB=2048 NEXUS_CPUS=2 NEXUS_QEMU_ACCEL=kvm` on Linux hosts with KVM support for near-native speed.

---

## 4. Install NEXUS OS on a PC

### Step 1: Write the ISO to a USB flash drive
Identify your USB device (`lsblk -d -o NAME,SIZE,MODEL`) and write the verified ISO (**warning: replaces all data on `/dev/sdX`**):

```sh
sudo dd if=build/iso/out/nexus-os-22.3-<edition>-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

*(Alternatively, flash with Balena Etcher, Fedora Media Writer, or Rufus in DD-image mode.)*

### Step 2: Boot the live session
Open your system's one-time boot menu (`F12`, `F10`, `Esc`, or `Del` depending on hardware), choose the USB drive (**UEFI** recommended; Legacy BIOS is also supported), and wait for the live desktop to load.

### Step 3: Run preflight & launch the installer
Click the **Install NEXUS OS** desktop launcher, or run from a terminal:

```sh
# Check hardware, RAM, firmware, Secure Boot, and existing partitions
nexus-install-preflight --json

# Run preflight summary and open the Ubiquity installer
nexus-installer-launcher --launch
```

*(On systems with `< 850 MiB` RAM, pass `--force-low-ram` if prompted.)*

### Step 4: Choose your installation mode in Ubiquity
1. **Erase disk and install NEXUS OS** — clean install on a dedicated drive.
2. **Encrypt the new NEXUS OS installation for security (LUKS2)** — full-disk encryption with passphrase unlock at boot.
3. **Install alongside existing OS** — preserves existing EFI System Partition (`ESP`) and Windows/other OS partitions for dual-boot.
4. **Something else (Manual partitioning)** — custom partition layout while preserving chosen data partitions.

When installation finishes, click **Restart Now**, remove the USB drive when prompted, and boot into NEXUS OS.

---

## 5. Using NEXUS OS

### Edition App Mapping
Desktop shortcuts and menus route through `nexus-launch-app` to the native tools installed in each edition:

| Role | Cinnamon | Xfce | Lite LXQt | Lite Openbox |
|---|---|---|---|---|
| **File Manager** | `nemo` | `thunar` | `pcmanfm-qt` | `pcmanfm` |
| **Terminal** | `gnome-terminal` | `xfce4-terminal` | `qterminal` | `lxterminal` |
| **System Monitor** | `gnome-system-monitor` | `xfce4-taskmanager` | `qps` | `lxtask` |
| **Settings** | `cinnamon-settings` | `xfce4-settings-manager` | `lxqt-config` | `obconf` / `xfce4-settings-manager` |
| **Web Browser** | `firefox` | `firefox` | Install via Store | Install via Store |
| **Software Store** | `mintinstall` / `nexus-store-cli` | `mintinstall` / `nexus-store-cli` | `mintinstall` / `nexus-store-cli` | `mintinstall` / `nexus-store-cli` |

### Post-Install Setup & Built-In NEXUS Tools
- **First-boot setup & status:**
  ```sh
  nexus-firstboot
  ```
- **Install a browser (required on Lite LXQt and Lite Openbox to stay lightweight by default):**
  ```sh
  nexus-store-cli install apt falkon    # lightweight browser
  # or:
  nexus-store-cli install apt firefox   # full Firefox
  ```
- **Offline Quantum Learning Studio:** Open **NEXUS Quantum** from the app menu (loads `file:///usr/local/share/nexus-os/ui/index.html#quantum` once a browser is installed).
- **System, Security, Performance & Recovery CLIs:**
  ```sh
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

## 6. Browser Desktop Prototype (No Linux Install Required)

You can preview the web-based NEXUS OS desktop shell on any OS:

### Prototype features
- Desktop wallpaper, top bar, dock, shortcuts, and searchable App Launcher
- Control Centre (Do Not Disturb, lightweight-mode preference, brightness preview, notifications)
- File Manager scoped to a user-selected folder (File System Access API / read-only preview fallback)
- Software Centre catalogue, Notes (browser-local autosave), Settings, Browser launcher, Gaming Hub preview, Calculator
- Quantum Learning Studio with offline lessons (quantum concepts, Spanish, French, Python) and single-qubit state-vector lab (`H`, `X`, `Z`, measurement)
- Explicit native-service boundary (no fabricated telemetry or fake Bash execution)

### Run locally
Serve over HTTP (recommended over `file://` for consistent storage and File System Access API behavior):

```sh
python3 -m http.server 4173
# or: npm run dev
```

Then open `http://localhost:4173`.

---

## 7. Validate Repository Tests

```sh
bash scripts/check-foundation.sh
# or:
npm test
```

See [Phase 23: Bootable ISO, Installation & Real-World Validation](docs/PHASE_23_BOOTABLE_ISO_VALIDATION.md) and the [MADOO Chromebook qualification plan](docs/MADOO_CHROMEBOOK_QUALIFICATION.md) for detailed validation history and hardware qualification plans.
