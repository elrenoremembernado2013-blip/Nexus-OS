# NEXUS OS — Easy Download & USB Flash Guide

This step-by-step guide walks you through choosing the right NEXUS OS edition, downloading it safely, checking that the download isn't corrupted, putting it onto a USB stick without accidentally wiping your main drive, and booting your PC.

> **Important before you start:**
> - **Back up anything important first.** Flashing a USB stick erases everything on that USB stick.
> - **Physical hardware note:** All 6 NEXUS OS editions have been tested in virtual machines (QEMU), **not yet on physical bare-metal laptops/desktops** (`Wi-Fi`, `Bluetooth`, `audio`, and `hardware GPU` behaviour can vary by machine). Try the **Live USB session** first before installing to your internal hard drive!

---

## Step 1: Pick the Right Edition (30-Second Cheat Sheet)

Not sure which file to download? Match your computer below:

| Your Computer | Download This Edition | ISO File Name | Artifact Name (in CI) |
|---|---|---|---|
| **Modern 64-bit x86 PC/laptop** with **4 GB+ RAM** | **NEXUS Standard (Cinnamon)** | `nexus-os-22.3-cinnamon-amd64.iso` | `nexus-iso-cinnamon` |
| **64-bit x86 PC/laptop** with **2–4 GB RAM** | **NEXUS Desktop (Xfce)** | `nexus-os-22.3-xfce-amd64.iso` | `nexus-iso-xfce` |
| **Older 64-bit x86 PC** with **1–2 GB RAM** | **NEXUS Lite (LXQt)** | `nexus-os-22.3-lite-lxqt-amd64.iso` | `nexus-iso-lite-lxqt` |
| **Very low-RAM 64-bit x86 PC** (**512 MB–1 GB RAM**) | **NEXUS Lite (Openbox 64-bit)** | `nexus-os-22.3-lite-amd64.iso` | `nexus-iso-lite` |
| **Very old 32-bit x86 PC** (Pentium M, Core Duo, early Atom) **OR** **512 MB+ Legacy BIOS / 32-bit UEFI** | **NEXUS Lite 32-bit (`i386`)** | `nexus-os-12-lite-i386.iso` | `nexus-iso-lite-i386` |
| **ARM64 UEFI PC, Raspberry Pi 4/5 (EDK2 UEFI), Pinebook Pro UEFI, or Apple Silicon VM (UTM/Parallels)** | **NEXUS Lite ARM64 (`arm64`)** | `nexus-os-12-lite-arm64.iso` | `nexus-iso-lite-arm64` |

*Tip: You can also test your specs interactively inside the NEXUS desktop preview by opening **Welcome & Installer → Editions & USB Flash Hub** or **Hardware & Beta Centre**. Note: Bare-metal Apple Silicon Macs (needing Asahi `m1n1`), ARM Chromebooks (needing Depthcharge FIT), and locked phones/consoles remain unsupported — see [Computer Compatibility & Unsupported Devices](HARDWARE_COMPATIBILITY.md#computer-class-compatibility--unsupported-devices).*

---

## Step 2: Download the ISO

You will need a **USB flash drive that is at least 4 GB** (8 GB recommended for the Cinnamon/Xfce editions).

### Method A: From GitHub Releases (easiest when a release is published)
1. Open the project Releases page: `https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases`
2. Download the files for your chosen edition plus `SHA256SUMS`:
   - **`lite-i386` / `lite-arm64` (< 2 GB):** download the single `.iso` file directly (for example, `nexus-os-12-lite-i386.iso`).
   - **`cinnamon` / `xfce` / `lite` / `lite-lxqt` (> 2 GB):** GitHub Releases caps individual assets at 2 GiB, so these 4 editions are published as two parts (`.iso.part.00` and `.iso.part.01`). Download both parts and reassemble before verifying/flashing:
     - **NEXUS CLI (Linux, auto-verifies all parts & full ISO):** `bash linux/installer/nexus-usb-flash.sh --join-parts --iso ~/Downloads/nexus-os-22.3-<edition>-amd64.iso --sha256 ~/Downloads/SHA256SUMS`
     - **Linux / macOS (`cat`):** `cat nexus-os-22.3-<edition>-amd64.iso.part.* > nexus-os-22.3-<edition>-amd64.iso`
     - **Windows (cmd):** `copy /b nexus-os-22.3-<edition>-amd64.iso.part.00 + nexus-os-22.3-<edition>-amd64.iso.part.01 nexus-os-22.3-<edition>-amd64.iso`

### Method B: From the Latest 6-Edition CI Build (`49298126611`)
If you prefer downloading a single unsplit CI `.zip` artifact from GitHub Actions instead of the published Release, use the latest green 6-edition build:
1. Open **GitHub Actions Run `49298126611`** (6-edition ISO + QEMU validation, `17/17` PASS, merged via PR #7):
   `https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49298126611`
   *(You need to be signed into a GitHub account to download Actions artifacts. Note: CI artifacts are `.zip` bundles — not split — while the published Release `v0.3.0-beta.1` ships the same ISOs as `.part.*` chunks plus a unified `SHA256SUMS`.)*
2. Scroll down to **Artifacts** and click the artifact matching your edition (for example, `nexus-iso-lite-i386` or `nexus-iso-lite-arm64`).
3. Unzip the downloaded `.zip` file — inside you will find both the `.iso` file and its `.iso.sha256` checksum file.

*Or, if you have the GitHub CLI (`gh`) installed:*
```bash
gh run download 49298126611 -R elrenoremembernado2013-blip/Nexus-OS -n nexus-iso-lite-i386
```

---

## Step 3: Check That Your Download Isn't Corrupted (SHA-256)

Large ISO downloads can sometimes get corrupted mid-download. Checking the SHA-256 checksum takes ~10 seconds and saves hours of troubleshooting.

### On Linux:
Open Terminal in the folder where you saved/unzipped the files and run:
```bash
sha256sum -c nexus-os-*.iso.sha256
```
You should see: **`OK`**. (If you downloaded `SHA256SUMS` from a Release, run `sha256sum -c --ignore-missing SHA256SUMS`.)

### On Windows (PowerShell):
```powershell
Get-FileHash .\nexus-os-12-lite-i386.iso -Algorithm SHA256
```
Compare the printed `Hash` with the text inside the `.sha256` file (they must match character-for-character, ignoring upper/lower case).

### On macOS (Terminal):
```bash
shasum -a 256 nexus-os-12-lite-i386.iso
```
Compare the output string against the `.sha256` file.

---

## Step 4: Flash the ISO Onto Your USB Drive

### On Linux (Recommended: NEXUS's Safe USB Flasher)
NEXUS includes a safety-guarded flasher (`linux/installer/nexus-usb-flash.sh`) that **refuses to touch internal hard drives** and double-checks the SHA-256 checksum before writing.

1. **Plug in your USB stick**, then list only safe removable USB drives:
   ```bash
   bash linux/installer/nexus-usb-flash.sh --list-usb
   ```
   Look for `"path"` (for example, `/dev/sdb` — **do not** include a partition number like `/dev/sdb1`).

2. **Do a dry-run preview first** (writes nothing):
   ```bash
   bash linux/installer/nexus-usb-flash.sh --flash \
     --iso ~/Downloads/nexus-os-12-lite-i386.iso \
     --device /dev/sdb \
     --sha256 ~/Downloads/nexus-os-12-lite-i386.iso.sha256 \
     --dry-run
   ```

3. **Flash for real** (replace `/dev/sdb` and the `.iso` filename with yours):
   ```bash
   sudo bash linux/installer/nexus-usb-flash.sh --flash \
     --iso ~/Downloads/nexus-os-12-lite-i386.iso \
     --device /dev/sdb \
     --sha256 ~/Downloads/nexus-os-12-lite-i386.iso.sha256 \
     --yes-erase-usb
   ```
   Wait until it prints `Successfully flashed ...` and returns you to the prompt before unplugging the USB stick.

### On Windows (Rufus)
1. Download **Rufus** (`https://rufus.ie`) and open it.
2. Under **Device**, select your USB stick.
3. Click **SELECT** and pick your `.iso` file.
4. Click **START**. If Rufus asks about **ISO Image mode vs DD Image mode**, choose **Write in DD Image mode** (this preserves hybrid BIOS + UEFI + 32-bit `BOOTIA32.EFI` bootability reliably).

### On macOS or Windows (balenaEtcher)
1. Open **balenaEtcher** (`https://etcher.balena.io`).
2. Click **Flash from file** → select your `.iso`.
3. Click **Select target** → choose your USB drive carefully.
4. Click **Flash!** and wait for validation to finish.

---

## Step 5: Boot Your PC from the USB Stick

1. Plug the USB stick into the PC you want to test.
2. Power on (or restart) the PC and immediately tap your **Boot Menu key**:
   - **Dell:** `F12`
   - **HP:** `F9` or `Esc`
   - **Lenovo:** `F12` (or Novo button / `Fn+F12`)
   - **ASUS / Acer / MSI:** `F8`, `F12`, or `F11`
   - **Mac (Intel):** Hold `Option (⌥)` while powering on
3. Select your **USB drive** from the list:

   - **64-bit UEFI PC (most laptops made after 2012):**
     Pick the `UEFI: <Your USB Drive>` entry. *(The four 64-bit editions support Secure Boot via `shim-signed`; if anything refuses to boot, try temporarily disabling Secure Boot in BIOS/UEFI settings.)*
   - **Legacy BIOS PC (older desktops/laptops):**
     Pick your USB drive without `UEFI:` in front of it. On `lite-i386`, pick **`Live (i386 non-PAE/PAE)`** from the boot menu.
   - **32-bit IA32 UEFI PC (2013–2016 Intel Atom Bay Trail / Cherry Trail tablets & mini-PCs):**
     Use **`lite-i386`** (or `lite` / `lite-lxqt` — all embed `/EFI/BOOT/BOOTIA32.EFI`). If the tablet blocks unsigned 32-bit UEFI loaders, **turn off Secure Boot** in UEFI setup first.

4. Once the desktop appears, you can explore **Try Live Mode** safely in RAM without touching your hard drive!

---

## Quick Troubleshooting

- **The USB drive doesn't appear in the Boot Menu:**
  - Make sure you flashed in **DD mode** (not just copying the `.iso` file onto the USB stick like a normal folder).
  - On older PCs, try a USB 2.0 port instead of a blue USB 3.0 port, or turn **Fast Boot** off in BIOS.
- **Black screen or "Security Violation" on boot:**
  - Enter BIOS/UEFI Setup (`F2` / `Del`) and temporarily disable **Secure Boot** (required for `lite-i386`'s unsigned `BOOTIA32.EFI`).
- **Boots to live desktop, now I want to install it:**
  - Double-click the installer on the desktop (or run `nexus-installer-launcher --launch`), or see `docs/RECOVERY_AND_BOOT.md` if you need dual-boot or recovery help.
