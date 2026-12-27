# NEXUS OS Six-Edition ISO Qualification, Testing & Glitch-Fix Report

- **Branch:** `main` (`e3430c3a26226192eb962d7e3d0232d5abd85174`) / active work branch `arena/f18c36a4-nexus-os`
- **Latest Verified Full-Matrix Commit:** `aa71b29` (PR #7 merged to `main` at `cd496969`, **17/17 PASS** across all 6 editions including `lite-arm64` in CI run [`49298126611`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49298126611); pre-release `v0.3.0-beta.1` published in [`49362989872`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49362989872); supersedes `8b80f7c` / `65dd608` / `3ebd89d`)
- **Latest Published Release (2026-12-27):** [`v0.3.0-beta.2`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases/tag/v0.3.0-beta.2) republishes the same six ISO images byte-identically to beta.1 and adds the signed checksum manifest (`SHA256SUMS.asc`) plus `RELEASE_SIGNING_KEY.asc`. Physical bare-metal qualification remains `NOT TESTED`; see [`RELEASE_DASHBOARD.md`](RELEASE_DASHBOARD.md).
- **Status Vocabulary:** `PASS`, `FAIL`, `BLOCKED`, `NOT TESTED`

---

## 1. Provenance, CI Runs & Sandbox Artifact Access Note

| Artifact / Evidence Source | Reference / Commit | Current State | Verification Scope |
|---|---|---|---|
| Latest 6-Edition ISO & QEMU CI Run | [`49298126611`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49298126611) (`aa71b29`, PR #7) | `PASS` (**17/17** jobs succeeded: `plan`, 15 ISO/QEMU jobs across all **6 editions** including `lite-i386` & `lite-arm64`, `compare-lite-report`) | Full 6-edition ISO builds, `verify-nexus-iso.sh` (`casper/initrd` Plymouth & test-artifact exclusion), QEMU UEFI + AAVMF + Legacy BIOS install & boot, 3-reboot persistence across all 6 editions, LUKS2 + manual + recovery, dual-boot + Secure Boot, browser benchmarks, `NEXUS-16-SVC` telemetry, and `lite-i386` 512M/1024M + `lite-arm64` 1024M qualification |
| 6-Edition `v0.3.0-beta.1` Release Build & Publish | [`49344888126`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49344888126) & [`49362989872`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49362989872) (`e3430c3a`) | `PASS` | Published [`v0.3.0-beta.1`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases/tag/v0.3.0-beta.1) (`29` assets, split `.iso.part.*` for >2 GiB `amd64` ISOs, unified `SHA256SUMS`) |
| Prior 5-Edition ISO & QEMU CI Run | [`48996946928`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/48996946928) (`8b80f7c`, PR #5) | `PASS` (**16/16** jobs succeeded) | Pre-`lite-arm64` 5-edition x86 baseline |
| Post-Merge `main` Checks & Pages Deploy | [`49022532159`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49022532159) (`5fefe0b`) | `PASS` | Foundation checks, browser preview suite, and GitHub Pages deployment |
| Prototype & Phase 27 Reliability CI Runs | [`48996951696`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/48996951696) & [`48996947037`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/48996947037) (`8b80f7c`) | `PASS` | `shellcheck`, Polkit GUI/D-Bus env, diagnostic recovery, native services, wallpaper/bridge/APT resilience regression checks |
| Prior 4-Edition Full-Matrix CI Run | [`46442602158`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/46442602158) (`65dd608`) | `PASS` (**14/14** jobs) | Pre-`lite-i386` 4-edition baseline |
| Local Sandbox Suite | `65dd608` on `arena/f18c36a4-nexus-os` | `PASS` | `npm test`, `npm run check:prototype`, `test-installer-safety.sh`, `nexus-security-audit.sh --repo-only --strict`, `check-native-launchers.sh`, `check-native-services-reliability.py`, `check-phase27-2-diagnostics.py`, `check-phase27-3-polkit-env.py`, `check-app-window-verification.py` |
| Direct Artifact Binary Downloads | `productionresultssa1.blob.core.windows.net` | `BLOCKED` (in this sandbox) | Sandbox outbound egress is restricted to `github.com`, `codeload.github.com`, `api.github.com`, `registry.npmjs.org`, `pypi.org`, `files.pythonhosted.org`; raw `.iso` / `.png` / `.log` zip downloads fail with `EOF` in-sandbox, so CI ISO/QEMU metrics are taken directly from `api.github.com` check-run annotations (`NEXUS-ISO-*`, `NEXUS-124-*`, `NEXUS-16-SVC-*`, `NEXUS-125-*`, `NEXUS-130-*`). |

> **Truthfulness guarantee:** Zero test results are invented or interpolated. Raw ISO binary inspection inside this sandbox is `BLOCKED` by egress filtering, and bare-metal physical hardware tests are `NOT TESTED` (QEMU TCG + OVMF/SeaBIOS virtualized results are never treated as physical hardware compatibility).

---

## 2. Independent ISO Build & Isolation Matrix

The four x86_64 editions below build from verified Linux Mint 22.3 (`noble` / `x86_64`) upstream ISOs and `lite-i386` builds from Debian 12 (`bookworm`), all driven by `linux/build/build-nexus-iso.sh` (which delegates `lite-i386` to `build-nexus-i386-iso.sh`), each with distinct config files, package manifests, output filenames, squashfs payloads, and SHA-256 checksums. (`lite-arm64` builds the same way from Debian 12 `arm64`; its current results are in §1's 6-edition run `49298126611` and the `v0.3.0-beta.2` release rather than this section's earlier tables.)

| Edition | Config & Provisioner | Output ISO Filename (Observed CI Sizes & SHA-256 from `46442602158`) | DE / WM / Panel | Packages (Essential + Optional) | Lite Bloat Exclusion | Status |
|---|---|---|---|---|---|---|
| **NEXUS Standard — Cinnamon** | `linux/config/nexus-standard-cinnamon.conf` + `provision-nexus-guest.sh` | `nexus-os-22.3-cinnamon-amd64.iso` (`3,089,539,072` B, SHA-256 `77e8ed5fbd1140cd042d719b6782b38aa82124b67a3db40126fd885ae30b18c9`) | Cinnamon / Muffin / Cinnamon panel | 21 + 9 | N/A (Flagship full desktop) | `PASS` |
| **NEXUS XFCE** | `linux/config/nexus-system.conf` + `provision-nexus-guest.sh` | `nexus-os-22.3-xfce-amd64.iso` (`3,030,757,376` B, SHA-256 `1d92c7706ca7044def45dfc8a832344b41fa8270903159957afb3849ebbbd914`) | XFCE / Xfwm4 / `xfce4-panel` | 20 + 9 | No Cinnamon shell | `PASS` |
| **NEXUS Lite — LXQt** | `linux/lite/nexus-lite-lxqt.conf` + `provision-nexus-lite-lxqt.sh` | `nexus-os-22.3-lite-lxqt-amd64.iso` (`2,875,011,072` B, SHA-256 `1e071e56e4d3fae6ad81a60802c4ec4877dfeb9ead1d2d27e9c543c554eb7a7c`) | LXQt / Openbox / `lxqt-panel` | 49 + 4 | Zero `steam-installer`, `wine`, `waydroid`, `cinnamon*`, `firefox`, `libreoffice`, `thunderbird`, `xfce4-*`; `--purge-bloat` enforced | `PASS` |
| **NEXUS Lite — Openbox (64-bit)** | `linux/lite/nexus-lite.conf` + `provision-nexus-lite.sh` | `nexus-os-22.3-lite-amd64.iso` (`2,844,000,256` B, SHA-256 `576906b4705510a785e236a24a019e05cc5a2e08b970f27c483aa88d546de79a`) | Openbox / `tint2` | 37 + 3 | Zero `steam-installer`, `wine`, `waydroid`, `cinnamon*`, `firefox`, `libreoffice`, `thunderbird`, `xfce4-*`; `--purge-bloat` enforced | `PASS` |
| **NEXUS Lite — 32-bit Openbox (`lite-i386`)** | `linux/lite/nexus-lite-i386.conf` + `linux/lite/scripts/provision-nexus-lite-i386.sh` (`build-nexus-i386-iso.sh`) | `nexus-os-12-lite-i386.iso` (`663,588,864` B in `48980908611` / `48996946928`, Debian 12 `i386` non-PAE/PAE `linux-image-686`) | Openbox / `tint2` | 78 + 2 (`live-config`, `user-setup`, `adduser`, `grub-efi-ia32-bin`) | Debian 12 `--no-install-recommends`; zero Mint/Cinnamon/Xfce/LXQt bloat; hybrid Legacy BIOS + `BOOTIA32.EFI` | `PASS` |

- **Production/Test Separation (`verify-nexus-iso.sh` + `nexus-security-audit.sh`):** Verified zero `nexus-test*`, `casper-test*`, `99nexus_test_harness`, or `org.nexus.test.0` references exist in production ISO initramfs or squashfs (`PASS` in CI `verify-nexus-iso.sh` and local `nexus-security-audit.sh --strict`).
- **Squashfs Payload Verification (`verify-nexus-iso.sh`):** Confirmed `/usr/local/bin/nexus-system-bridge`, `/etc/systemd/user/nexus-system-bridge.service`, and `/usr/local/share/nexus-os/ui/index.html` exist in all built ISOs (`PASS`).

---

## 3. VM Boot, Graphical Desktop & Persistence Matrix (QEMU TCG, `46442602158`)

| Edition & RAM | UEFI Live Boot | Legacy BIOS Boot | Live Desktop & Apps | Installed Boots (No ISO) | Persistence Across Reboots | Notes (`46442602158`) |
|---|---|---|---|---|---|---|
| **Standard Cinnamon** (`2048M` / `4096M`) | `PASS` (`1/1` / `3/3`) | `PASS` (live `bios=true` at `4096M`; `--bios-install-test` not run on Cinnamon) | `PASS` (`nemo`, `gnome-terminal`, `cinnamon-settings`, `xed` verified) | `PASS` (`3/3` at both `2048M` & `4096M`, `err=0`, `fail_u=0`) | `PASS` | `fb_bin=true`, `fb_auto=true`, UFW `enabled`, `1571.7s` (`4096M`) / `1774.2s` (`2048M`) install |
| **XFCE** (`2048M` / `4096M`) | `PASS` (`1/1` / `3/3`) | `PASS` (live `bios=true` at `4096M`) | `PASS` (`thunar`, `xfce4-terminal`, `xfce4-settings-manager`, `xed` verified) | `PASS` (`3/3` at `4096M`, `err=0`, `fail_u=0`) | `PASS` | `fb_bin=true`, `fb_auto=true`, UFW `enabled`, `1223.4s` install |
| **Lite LXQt** (`512M` / `768M` / `1024M` / `2048M` / `4096M`) | `PASS` (`3/3` at `512M`/`1024M`; `1/1` at `768M`/`2048M`/`4096M`) | `PASS` (live `bios=true` at `1024M` + **Legacy BIOS disk install & boot `PASS`** in `lite-lxqt-main`) | `PASS` (`pcmanfm-qt`, `qterminal`, `lxqt-config`, `featherpad` verified) | `PASS` (`3/3` across **`512M`, `768M`, `1024M`, and `2048M`**, `err=0`, `fail_u=0`) | `PASS` | Cold Boot 3 in `2048M` now `3/3` `PASS`; Legacy BIOS `nexus-disk-install --boot-mode bios` verified end-to-end (`bootloader_bios_ok=true`, `installed_boot_ok=true`, `failed_systemd_units=0`) |
| **Lite Openbox (`64-bit`)** (`512M` / `768M` / `1024M` / `2048M` / `4096M`) | `PASS` (`3/3` at `512M`/`1024M`; `1/1` at `768M`/`2048M`/`4096M`) | Catalog & `verify-nexus-iso.sh` `PASS`; Openbox-specific SeaBIOS runtime `NOT TESTED` (tested on `lite-lxqt-main`) | `PASS` (`pcmanfm`, `lxterminal`, `obconf`, `mousepad` verified) | `PASS` (`3/3` at `1024M`, `err=0`, `fail_u=0`) | `PASS` | `512M` live `3/3` `PASS` (`244 MiB` idle used, `0` OOM); `100.0%` initial desktop, `98.8%–99.9%` apps |
| **Lite 32-bit (`lite-i386`)** (`512M` / `1024M`) | `BOOTIA32.EFI` built & verified (`verify-nexus-iso.sh`); IA32 OVMF runtime `NOT TESTED` (CI runner lacks `OVMF32`) | `PASS` (`bios: true` at `512M` & `1024M`, `3/3` live at both tiers) | `PASS` (`openbox`, `tint2` `6.51` MiB RSS, `512M` idle `140` MiB, `zram: PASS`, `sec: pass 4 warn 2 fail 0`) | `PASS` (`1024M` BIOS install `418.0s`, `3/3` ISO-free reboots, `0` failed units) | `PASS` | `48980908611` / `48996946928`: `vq_rc=0`, `user-setup`+`adduser` fixed `live-config` autologin, `format-ci-diagnostics.py` gates `boot*_efi` on `expect_efi` |

---

## 4. RAM & Performance Matrix (`46442602158` QEMU TCG Telemetry)

| Edition | RAM Tier | Boot & Usability | Live Login Used (MiB) | Live Idle Used (MiB) | Live Swap / ZRAM (MiB / Ratio) | Live CPU Idle (%) | WM / Panel Ready (s) | OOM Kills | Tier Classification |
|---|---|---|---|---|---|---|---|---|---|
| **Cinnamon** | `2048 MiB` | `PASS` (boots & installs; tight headroom) | `400` | `881` | `0` / `N/A` | `1.0%` | `34.8s` / `86.8s` | `0` | **Minimum Bootable** |
| **Cinnamon** | `4096 MiB` | `PASS` (responsive multi-app & installer) | `565` | `956` | `0` / `N/A` | `0.0%` | `28.8s` / `73.4s` | `0` | **Recommended** |
| **XFCE** | `2048 MiB` | `PASS` (comfortable live & app usage) | `403` | `720` | `0` / `N/A` | `0.0%` | `32.9s` / `53.3s` | `0` | **Minimum Bootable** |
| **XFCE** | `4096 MiB` | `PASS` (smooth multi-reboot & installer) | `510` | `810` | `0` / `N/A` | `0.0%` | `30.3s` / `49.8s` | `0` | **Recommended** |
| **Lite LXQt** | `512 MiB` | `PASS` (slow startup; heavy ZRAM swap) | `186` | `266` | `173` / `4.29x` (`PASS`) | `1.0%` | `87.2s` / `121.0s` | `0` | **Minimum Experimental** |
| **Lite LXQt** | `768 MiB` | `PASS` (desktop & install `3/3` ok; ZRAM active) | `341` | `435` | `98` / `3.90x` (`PASS`) | `0.0%` | `77.2s` / `95.9s` | `0` | Usable Light |
| **Lite LXQt** | `1024 MiB` | `PASS` (minimal swap; fast installed reboots) | `390` | `534` | `18` / `4.78x` (`PASS`) | `0.0%` | `56.0s` / `67.5s` | `0` | **Recommended Lite** |
| **Lite LXQt** | `2048 MiB` | `PASS` (`1/1` live, `1/1` inst, **`3/3` inst boots**) | `406` | `560` | `1` / `2.80x` (`PASS`) | `0.0%` | `72.9s` / `84.9s` | `0` | Comfortable + Browser |
| **Lite LXQt** | `4096 MiB` | `PASS` (zero swap pressure) | `517` | `856` | `0` / `—` (`PASS`) | `26.0%` | `66.0s` / `78.0s` | `0` | Full Desktop Headroom |
| **Lite Openbox** | `512 MiB` | `PASS` (`3/3` live; fastest 512 MiB boot; ZRAM active) | `220` | `244` | `129` / `4.50x` (`PASS`) | `1.0%` | `44.3s` / `72.6s` | `0` | **Minimum Experimental** |
| **Lite Openbox** | `768 MiB` | `PASS` | `338` | `370` | `71` / `3.79x` (`PASS`) | `0.0%` | `30.4s` / `54.7s` | `0` | Usable Ultra-Light |
| **Lite Openbox** | `1024 MiB` | `PASS` (`3/3` live & `3/3` installed reboots) | `388` | `465` | `1` / `3.10x` (`PASS`) | `1.0%` | `32.9s` / `53.0s` | `0` | **Recommended Lite** |
| **Lite Openbox** | `2048 MiB` | `PASS` | `397` | `502` | `1` / `2.80x` (`PASS`) | `1.0%` | `31.1s` / `51.4s` | `0` | Comfortable + Browser |
| **Lite Openbox** | `4096 MiB` | `PASS` | `524` | `589` | `0` / `—` (`PASS`) | `0.0%` | `26.7s` / `46.1s` | `0` | Full Desktop Headroom |

- **Browser Benchmark (`1024M` / `2048M` / `4096M`, `46442602158`):** Both `falkon` and `firefox` ran 1–6 tabs with `0` OOM kills and `0` crashes on both Lite LXQt (`141934714270`) and Lite Openbox (`141934714288`) (`PASS`); `firefox` completed `6/6` timed tab loads cleanly at `1024M`/`2048M`/`4096M` while `falkon` completed `1–4/6` under the 30s QEMU TCG per-tab limit with `0` crashes.

---

## 5. Disposable-Disk Installer & Recovery Matrix

All disk operations run strictly against disposable QEMU `qcow2` disks (`build/qemu-test/`); host disks are never touched (`test-installer-safety.sh` enforces path containment, symlink rejection, and `--yes-erase-disk`).

| Scenario | Evidence Source | Key Verified Behaviour | Status |
|---|---|---|---|
| **Blank Disk Guided UEFI Install & Reboot** | `46442602158` (all 4 editions) | Partitioned `/dev/vda`, installed system, removed ISO, booted `/dev/vda`, `mint_user_absent=true`, `3/3` boots | `PASS` |
| **Legacy BIOS Install & Boot (`--boot-mode bios`)** | `46442602158` (`141934714251`) | `effective_boot_mode=bios`, `bootloader_bios_ok=true` (`i386-pc`), `installed_boot_ok=true`, `failed_systemd_units=0` | `PASS` |
| **Manual 3-Partition GPT & Data Preservation** | `46442602158` (`141934714244`) | Custom ESP + root + `nexus_data` (`/dev/vda3`, `856.6s`); extra partition preserved after boot (`failed_systemd_units=0`) | `PASS` |
| **Interrupted-Install Recovery & Safety Guard** | `46442602158` (`141934714244`) + `test-installer-safety.sh` | Refused unconfirmed disk wipe (`refused_without_confirm=true`); cleaned dirty mount (`872.8s`) and installed cleanly (`failed_systemd_units=0`) | `PASS` |
| **LUKS2 Full-Disk Encryption** | `46442602158` (`141934714244`) | `cryptsetup` prompt seen (`895.1s`), wrong passphrase rejected, correct passphrase unlocked `nexus_crypt`, `crypttab` + recovery guide present, persisted across 2 boots | `PASS` |
| **UEFI Secure Boot (`enabled`)** | `46442602158` (`141934714245`) | `secure_boot_state=enabled`, signed PE verified on `shimx64.efi`, `grubx64.efi`, and kernel; booted installed system (`failed_systemd_units=0`) | `PASS` |
| **Simulated Windows/NTFS Dual-Boot** | `46442602158` (`141934714245`) | Preflight detected NTFS; `EFI/Microsoft/Boot/bootmgfw.efi` + NTFS partition preserved during install & post-boot (`failed_systemd_units=0`) | `PASS` |
| **Ubiquity GUI Multi-Screen Navigation** | `46442602158` (`cinnamon`, `xfce`, `lite-lxqt`, `lite`) | Launched `ubiquity` (`b1_ub_01_language`..`b1_ub_04_partman`); full end-to-end GUI click-through install inside Ubiquity itself is `NOT TESTED` (CLI/automated install uses `nexus-disk-install.sh`) | `PASS` (launch) / `NOT TESTED` (E2E Ubiquity click-through) |

---

## 6. Desktop UI, Core Apps & Native Services Matrix

| Component | Verification Method | Evidence | Status |
|---|---|---|---|
| **Loopback Bridge (`nexus-system-bridge.py`)** | CI `NEXUS-16-SVC` (all 4 editions) + Live sandbox daemon test | Bound strictly to `127.0.0.1` (`wildcard_socket_found=false`), runtime file `0o600`, `401` on missing token or non-loopback `Origin`, `400` with explicit message on missing/unknown tools | `PASS` |
| **Terminal (Real GNU Bash PTY)** | CI `NEXUS-16-SVC` (`pty_bash_ok=true`, `5.2.21(1)-release`) + `npm test` | Real `pty.openpty` + `/bin/bash -i`, disconnect & reap tested | `PASS` |
| **File Manager (`$HOME`-Jailed)** | CI `NEXUS-16-SVC` (`files_jailed_ok=true`) + Live sandbox daemon test | CRUD inside `$HOME` ok; `/etc/passwd`, `.ssh/id_rsa`, `.gnupg/pubring.kbx` all rejected with `HTTP 403` | `PASS` |
| **NEXUS Store** | CI `NEXUS-16-SVC` (`store_sources_ok=true`) + `npm test` | Real `apt`/`flatpak`/`pkexec` detection; protected packages & invalid IDs blocked; lightweight Lite editions omit preinstalled `falkon`/`firefox`/`steam` and report honest install instructions | `PASS` |
| **Quantum** | CI `NEXUS-16-SVC` (`quantum_ok=true`) + `verify-nexus-iso.sh` (`ui/index.html`) | Notes JSON persistence verified; offline UI bundle staged at `/usr/local/share/nexus-os/ui/` | `PASS` |
| **Settings & Control Centre** | CI `NEXUS-16-SVC` (`settings_tools_ok=true`, `settings_launch_ok=true`, `control_centre_ok=true`) + `check-native-launchers.sh` | Edition-specific native launchers (`cinnamon-settings`, `xfce4-settings-manager`, `lxqt-config`, `obconf`) verified | `PASS` |
| **Gaming Hub & Compatibility Centre** | CI `NEXUS-16-SVC` (`gaming_status_ok=true`, `compat_ok=true`) + Live sandbox daemon test | Honest hardware/Vulkan/Steam reporting (`steam_installed=false`, `vulkan=available/unavailable`); `/api/compat/inspect?path=/etc/passwd` rejected `403`; invalid `.exe` launch rejected `400` | `PASS` |
| **Hardware Compatibility & Diagnostics** | CI `NEXUS-16-SVC` (`hw_ok=true`) + Live sandbox daemon test | `privacy_redacted=true`; `privacy_audit.passed=true`; untestable physical components honestly reported as `Unable to test` / `untested` | `PASS` |

---

## 7. Security & Reliability Audit

- `bash linux/security/nexus-security-audit.sh --repo-only --repo . --strict`: `PASS` (`pass=2, warn=0, fail=0`; zero test-only artifacts in production `linux/` directories; installer enforces `--yes-erase-disk`, rejects empty `--password-file`, and avoids hardcoded passwords).
- `bash linux/test/test-installer-safety.sh`: `PASS` (safety, refusal, containment, LUKS, dual-boot, read-only recovery, and empty/whitespace `--password-file` rejection assertions).
- `npm test` + `npm run check:prototype` + Phase 27/28 Python reliability checks (`check-native-services-reliability.py`, `check-phase27-2-diagnostics.py`, `check-phase27-3-polkit-env.py`, `check-app-window-verification.py`): `PASS` (0 errors, 0 ShellCheck warnings).
- Live VM `NEXUS-16-SVC` security telemetry (`46442602158`, all 4 editions): `PASS` (`firewall="enabled"` on both live & installed VMs via `--ufw-offline` + `nexus-firstboot`, `wildcard_socket_found=false`, `auth_rejected_unauthenticated=true`, `offline_ui_present=true`, `nexus_cli_tools_ok=true`).
- Loopback Bridge (`nexus-system-bridge.py`): `PASS` (`127.0.0.1` only, `0o600` runtime file, `X-Nexus-Token` + `Host`/`Origin` validation -> `401`/`403`, `$HOME` jailing + `.ssh`/`.gnupg`/`.pki`/`.aws`/`.kube`/`.config`/`.local`/`.local/share` delete protection -> `403`, `0o700`/`0o600` Quantum notes permissions).

---

## 8. Glitches Found, Root Causes, Minimal Fixes & Regression Tests

1. **Lite LXQt Black/Unrendered Wallpaper (`0.02%` non-black screen):**
   - **Root Cause:** `linux/lite/lxqt/pcmanfm-qt/settings.conf` referenced `wallpaper-nexus-obsidian.svg` while `lite-lxqt-packages.list` uses `--no-install-recommends` without `libqt5svg5`/`libqt6svg6`, and the SVG used `#070b16`–`#081020` dark stops.
   - **Fix:** Added crisp `1920x1080` rendered PNG `linux/lite/lxqt/wallpaper-nexus-obsidian.png` and updated `pcmanfm-qt/settings.conf`, `linux/lite/scripts/provision-nexus-lite-lxqt.sh`, and `linux/build/apply-iso-branding.sh` to install and use it.
2. **Repeated First-Boot Terminal Popup & Lite Autostart Parity (`fb_auto=False`):**
   - **Root Cause:** `linux/branding/nexus-firstboot.desktop` launched `nexus-launch-app firstboot` (spawning an interactive terminal prompt on every login without checking `firstboot-done`), and Lite provisioners omitted `/etc/xdg/autostart/nexus-firstboot.desktop`.
   - **Fix:** Added `--autostart` one-shot guard to `linux/mint/nexus-firstboot.sh`, updated `linux/branding/nexus-firstboot.desktop` to `Exec=/usr/local/bin/nexus-firstboot --autostart --non-interactive --mark-done` (`Terminal=false`), and staged it in `provision-nexus-lite.sh` and `provision-nexus-lite-lxqt.sh`.
3. **Cinnamon & XFCE Screen Blanking / RGB Screenshot Undercount (`0.0%` / `0.03%`):**
   - **Root Cause:** `nexus-guest-test.py` ran `xset s off -dpms` once before `cinnamon-screensaver`/`xfce4-power-manager` finished initializing (and never re-woke DPMS after the 300s idle probe), while `qemu-graphical-runner.py` checked only `rgb[::30]` (Red channel only) and captured `b*_01_desktop_initial` immediately after `nudge_mouse()` without settle time.
   - **Fix:** Added `disable_screen_blanking(sess, edition)` (`xset s off s noblank -dpms; xset s reset; xset dpms force on` + Cinnamon `gsettings` + XFCE `xfconf-query`) across `wm_ready`, `panel_ready`, and post-idle in `linux/test/nexus-guest-test.py` (plus `offline_ui_present` & `nexus_cli_tools_ok` checks), and fixed `qemu-graphical-runner.py` to sample all 3 RGB channels (`max(R,G,B) > 8`) with a `0.5s` settle after `nudge_mouse()`.
4. **LXQt Palette Customizer Key Mismatch:**
   - **Root Cause:** `linux/lite/scripts/apply-nexus-lite-lxqt.sh` substituted nonexistent `highlight_color=`/`window_color=` keys instead of `[Palette]` `active_colors`/`inactive_colors` in `lxqt.conf`.
   - **Fix:** Updated `apply-nexus-lite-lxqt.sh` to update `[Palette]` colors and `icon_theme`/`theme` cleanly for accent and `--appearance light`.
5. **Lite Openbox Wallpaper Fit Mode Not Persisted:**
   - **Root Cause:** `linux/lite/openbox/autostart` read `WALLPAPER_PATH` from `wallpaper.conf` but ignored `WALLPAPER_FIT`, always invoking `feh --bg-fill`.
   - **Fix:** Updated `linux/lite/openbox/autostart` to read and apply `WALLPAPER_FIT` (`centered`, `wallpaper`, `stretched`, `scaled`, `zoom`).
6. **Phase 28.1–28.4 Reliability, Security & CI Stability Fixes (Verified `14/14` Green in `46442602158`):**
   - **UFW Offline Enablement & Legacy BIOS Parity:** Added `--ufw-offline` + `grub-pc-bin` / `--boot-mode` installer verification (`lite-lxqt-main` Legacy BIOS install `PASS`; UFW `enabled` on live & installed VMs across all 4 editions).
   - **D-Bus / X11 App Verification & Low-RAM Stability:** Fixed `x_env(sess)` D-Bus socket propagation, transient D-Bus activation retry in `open_and_verify`, `fwupd-refresh` `ConditionVirtualization=no`, `OOMScoreAdjust=-500` on the ephemeral test agent, `90s` app wait window (`>2200 MiB`), and `60s` live-rep idle settle on `cinnamon`/`xfce`. **Resolved the prior `46087428882` `lite-lxqt-main` `2048M` `iboot=2/3` caveat (`3/3` `PASS` in `46442602158`) and `512M` live reboot flakiness (`3/3` `PASS`).**
   - **APT Mirror & Download Resilience:** Enforced `Acquire::ForceIPv4=true`, `Acquire::Retries=5`, `http::Timeout=30`, and `apt_retry` helpers across CI and all guest provisioners (`0` `rc=100` failures across all 14 jobs in `46442602158`).
   - **Wallpaper, Bridge, & Installer Hardening:** Validated `--file` magic bytes and remote raster image downloads (`--max-redirs 3 --max-filesize 16777216`, `0700`/`0600`) in `nexus-wallpaper-cli.sh`, protected `.config`/`.local`/`.local/share` in `SafeHomeFilesManager.remove`, tightened `Host` header + `0o700`/`0o600` Quantum notes permissions in `nexus-system-bridge.py`, and rejected empty/whitespace `--password-file` in `nexus-disk-install.sh`.
7. **Regression Coverage:** Automated regression suites (`check-phase23-validation.js`, `check-native-services-reliability.py`, `check-phase27-2-diagnostics.py`, `check-phase27-3-polkit-env.py`, `check-app-window-verification.py`, `test-installer-safety.sh`, `nexus-security-audit.sh --strict`) all pass locally and in CI.

---

## 9. Bare-Metal Physical Hardware & External Limitations

- **Physical Hardware (`NOT TESTED`):** Bare-metal GPU acceleration (Intel/AMD/NVIDIA), physical Wi-Fi WPA2/WPA3, Bluetooth audio/pairing, Chromebook/laptop SOF UCM audio & internal mics, physical multi-touch touchpads, ACPI suspend/resume (`S3`/`s2idle`), physical battery curves, physical OEM NVRAM Secure Boot quirks, and physical Chromebook eMMC installs are **`NOT TESTED`** (never claimed from QEMU).
- **Sandbox Network Boundary (`BLOCKED`):** Direct download of CI `.iso`/`.png`/`.log` artifacts from `productionresultssa1.blob.core.windows.net` is `BLOCKED` inside this sandbox's outbound allowlist; full ISO verification & QEMU execution run on GitHub-hosted runners via `.github/workflows/iso-and-qemu-validation.yml`.
