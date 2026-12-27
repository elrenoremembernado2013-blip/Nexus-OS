# NEXUS OS — Release Readiness Snapshot (6-Edition Milestone)

> **Current Status (2026-12-27; latest release `v0.3.0-beta.2`):** All **6 NEXUS OS editions** (`cinnamon`, `xfce`, `lite-lxqt`, `lite`, `lite-i386`, and `lite-arm64`) have published ISO assets. The six-edition QEMU/ISO validation matrix is recorded as **17/17 PASS** in [run `49298126611`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49298126611); the latest release, [`v0.3.0-beta.2`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases/tag/v0.3.0-beta.2), additionally includes a GPG-signed checksum manifest (`SHA256SUMS.asc`) and public key (`RELEASE_SIGNING_KEY.asc`, fingerprint `8D457ABECF1694EB29A495D9DEAB18D151222D96`). Release signing is complete for this beta. **Physical bare-metal hardware qualification, physical-GPU browser qualification, and the complete interactive Ubiquity installation walkthrough remain `NOT TESTED`; Stable remains on HOLD.** Use [`RELEASE_DASHBOARD.md`](RELEASE_DASHBOARD.md) as the live source of truth for per-edition maturity and remaining gates.
>
> Below is the original Phase 18 feature matrix plus the 6-edition & release-tooling updates.

Status snapshot date: 2026-12-27  
Current branch reviewed: `main` (release commit `31969ddc40c35f21dbbba7f9941810faae7e8b36`)  
Base Linux Foundation: Linux Mint 22.3 (`linuxmint`) / Ubuntu 24.04 Noble (`ubuntu-noble`) for `amd64`; Debian 12 (`bookworm`) for `i386` and `arm64`.

The Phase 18 assessment below is retained as historical engineering context; it is not the current release verdict.

---

## 1. Executive Assessment

**Historical Phase 18 status only:** the earlier Beta / Release-Candidate Ready for Guided Testing assessment applied to the 2026-11-28 phase and is not the current release verdict. The current assessment is the `v0.3.0-beta.2` status above and the live dashboard.

The Phase 18 software architecture across the web/host shell (`app.js`, `apps/*`), authenticated loopback system bridge (`linux/mint/nexus-system-bridge.py`), per-edition desktop configurators (`cinnamon`, `xfce`, `lite-lxqt`, `lite`), installer safety & recovery tooling (`linux/installer/*`), and CI validation (`check-foundation.sh`, `check-prototype.sh`, `nexus-security-audit.sh`) is integrated, reproducible, and verified in repository/sandbox checks.

True bare-metal hardware qualification, live ISO booting across physical UEFI/Secure Boot firmware, and multi-GPU/Bluetooth/audio/Wayland/X11 integration require a real Linux Mint / QEMU KVM host and are explicitly separated from static repository checks below.

---

## 2. Verified Features (Code & Automated Checks)

| Area | Verified Capabilities | Evidence |
|---|---|---|
| **Desktop Shell & Window Manager** | 12 preinstalled apps, independent instances, resize clamping, keyboard shortcuts, corrupted-storage recovery, fault isolation | `scripts/check-desktop-integration.js`, `scripts/check-window-manager.js`, `scripts/check-app-registry.js` |
| **Native Bridge & Auth** | Loopback `127.0.0.1` HTTP server, per-session CSPRNG token (`X-Nexus-Token`), systemd user unit (`nexus-system-bridge.service`), allowlisted GUI tool launcher, all 13 `NexusNativeServices` adapters (`compatibility`, `control-centre`, `files`, `gaming`, `hardware`, `installer`, `packages`, `performance`, `personalisation`, `privacy-security`, `quantum`, `telemetry`, `terminal`) | `apps/native-services.js`, `linux/mint/nexus-system-bridge.py`, `scripts/check-phase18-integration.js` |
| **Control Centre** | Real `nmcli`, `bluetoothctl`, `wpctl`/`pactl`, `brightnessctl`, `dunst`/`xfconf-query` DND, battery/updates/UFW status strip, debounced sliders, honest preview/unavailable states | `linux/mint/nexus-control-centre-cli.sh`, `app.js` |
| **NEXUS Store** | APT & Flatpak search/info/installed/updates, dependency inspection (`packages.info`), PolicyKit (`pkexec`) auth, protected-package guardrails, cancellation & failure messages | `apps/software-centre.js`, `linux/mint/nexus-store-cli.sh`, `scripts/check-store-native.js` |
| **Gaming Hub** | GPU/kernel driver, Vulkan (`vulkaninfo`), llvmpipe warning, Wine/Proton/Steam manifest scanning, Lutris/Heroic/GameMode/MangoHud checks, Gaming Mode toggle | `apps/gaming.js`, `linux/mint/nexus-gaming-cli.sh`, `scripts/check-gaming.js` |
| **Security & Privacy** | UFW firewall status & `pkexec` toggle, listening ports (`ss`), LUKS/Secure Boot/update checks, autostart list, Flatpak permission inspect/revoke/reset, strict repo security audit | `apps/settings-sections.js`, `linux/mint/nexus-security-cli.sh`, `scripts/check-security-privacy.js`, `linux/security/nexus-security-audit.sh` |
| **Personalisation & Themes** | 5 theme presets (`Midnight`, `Nebula`, `Arctic`, `Emerald`, `Solar`), Dark/Light appearance, 18 verified photographic wallpapers across 7 categories with attribution, safe download caching (`nexus-wallpaper-cli.sh`) | `apps/personalisation-catalog.js`, `linux/mint/nexus-wallpaper-cli.sh`, `scripts/check-personalisation.js` |
| **First-Boot & Installer** | Interactive/CLI first-boot (`nexus-firstboot.sh`) forwarding `--theme` and `--appearance`; Ubiquity preflight, dual-boot (`--keep-efi`), LUKS2, recovery CLI (`nexus-recovery.sh`), safe USB flasher & SHA-256 verifier (`nexus-usb-flash.sh`), and 6-edition Hardware Advisor | `apps/welcome.js`, `linux/mint/nexus-firstboot.sh`, `linux/installer/nexus-usb-flash.sh`, `linux/test/test-installer-safety.sh` |
| **6-Edition Parity & Lite Power** | `cinnamon`, `xfce`, `lite-lxqt`, `lite` (Mint 22.3 `amd64`), plus `lite-i386` (Debian 12 Bookworm `i386` Openbox, non-PAE/PAE + `BOOTIA32.EFI`) and `lite-arm64` (Debian 12 Bookworm `arm64` Openbox + `BOOTAA64.EFI`), ZRAM tiers (`lite-512`..`lite-4g`), reduced motion & `:focus-visible` accessibility | `scripts/check-native-launchers.sh`, `linux/build/build-nexus-i386-iso.sh`, `linux/build/build-nexus-arm64-iso.sh`, `.github/workflows/release-isos.yml`, `styles.css` |

---

## 3. Incomplete / Host-Dependent Features & Known Limitations

1. **Real-Hardware Execution vs. Sandbox Preview**:
   - In the standalone browser prototype (without `nexus-system-bridge.py`), native OS operations (Wi-Fi, Bluetooth, audio hardware, UFW, APT/Flatpak, Steam/Proton, Ubiquity partitioning) remain intentionally disconnected and report honest `Preview Only` / `Unavailable` states.
2. **Offline / Live ISO Wallpapers**:
   - Wallpaper downloads in `nexus-wallpaper-cli.sh` validate HTTPS URLs against verified Unsplash photo hosts and cache locally under `~/.local/share/nexus-os/wallpapers/`. Without internet access, built-in SVG/CSS wallpaper fallbacks apply (`wallpaper-nexus-obsidian.svg`).
3. **Edition Differences**:
   - **Cinnamon & XFCE**: Full desktop visual styling, compositor effects, and native settings integration.
   - **Lite LXQt & Lite Openbox**: Intentionally omit heavy desktop animations (`animation-duration=0`, `animateIconify=no`), Picom transparency overhead, and heavy background services to support 512 MiB–1 GiB RAM hardware.
   - **Cinnamon** uses `Mint-Y`/`Cinnamon` theme overrides (`apply-nexus-cinnamon.sh`) rather than `--appearance` light/dark flags used by Xfce/LXQt/Openbox helpers.
4. **Audio / Brightness Hardware Boundaries**:
   - Hardware backlight control requires `/sys/class/backlight/*` (unavailable in VMs or desktop monitors lacking DDC/sysfs backlight); the UI dims CSS brightness only as a preview and explicitly guards native backlight calls behind `dataset.nativeBacklight === "true"`.
   - Desktop environments without PipeWire (`wpctl`) or PulseAudio (`pactl`) report audio controls as unavailable.
5. **Security Boundaries**:
   - Traditional APT packages run unsandboxed under the user account; only Flatpak applications enforce portal sandboxing and permission overrides.
   - Privileged actions (`ufw`, `apt-get`) require interactive PolicyKit (`pkexec`) authentication and cannot execute headless without polkit agent authorization.

---

## 4. Performance & Accessibility Summary

- **Lite Openbox & Lite LXQt**: Configured with ZRAM swap tiers (`linux/lite/profiles/lite-512.conf` through `lite-4g.conf`), zero panel animation delay, no desktop icon daemon bloat, and optional bloat purging (`--purge-bloat`).
- **Web / Desktop Shell UI**:
  - Added 120 ms debouncing on volume and brightness slider native calls to prevent subprocess storms during drag gestures.
  - Added global `:focus-visible` keyboard focus rings (`2px solid var(--accent)`) across buttons, inputs, tiles, and dock icons.
  - Improved Light Mode (`theme-light`) muted text contrast (`#4e484e` on warm `#f1efed` glass) and preserved `prefers-reduced-motion` / `body.reduced-motion` rules.

---

## 5. Remaining Release Blockers Before General Availability (GA)

1. **Full ISO Build + QEMU Validation Sign-Off**:
   - `iso-and-qemu-validation.yml` validates ISO assembly, boot, memory profiles, LUKS/manual install, dual-boot, and Secure Boot across editions, and since 2026-12-16 also runs its qualifying matrix on pull requests to `main` (first proven green on PR #11); final GA requires all matrix jobs green on the release commit.
2. **Bare-Metal Hardware Qualification (Stage A/B)**:
   - Run `linux/hardware/nexus-hw-qualify.sh` on target physical laptops/desktops (Intel, AMD, NVIDIA Optimus, Realtek/Intel Wi-Fi, UEFI Secure Boot, S3/S0ix suspend/resume) since sandbox/CI runners do not cover physical firmware/GPU variance. Progress is tracked in the fillable worksheet [`BARE_METAL_SIGNOFF.md`](BARE_METAL_SIGNOFF.md).
3. **Signed Release Artifacts** — **DONE (2026-12-16)**:
   - `NEXUS_RELEASE_GPG_*` secrets configured and verified (precheck run [`49801440077`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49801440077)); first signed release **[`v0.3.0-beta.2`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases/tag/v0.3.0-beta.2)** (run [`49801627603`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49801627603)) ships `SHA256SUMS.asc` + [`RELEASE_SIGNING_KEY.asc`](../RELEASE_SIGNING_KEY.asc). Local path remains `linux/build/prepare-release.sh --gpg-sign`; CI path is the `release-isos.yml` GPG sign step (passphrase-protected key, pre-verified).
