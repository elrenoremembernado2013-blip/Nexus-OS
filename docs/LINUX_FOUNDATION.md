# NEXUS OS Linux Foundation

> **Status (2026-12-14):** This is a Phase-1/Milestone-1 historical baseline. The repository **now ships 6 bootable NEXUS OS editions** (`cinnamon`, `xfce`, `lite-lxqt`, `lite`, `lite-i386`, `lite-arm64`) published as pre-release **`v0.3.0-beta.1`** (CI run [`49298126611`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49298126611), 17/17 PASS; release run [`49362989872`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49362989872)). The statements below describing a stock Mint guest or a not-yet-bootable image are **historical**, kept for provenance. See `README.md` and `docs/PLATFORM_ARCHITECTURE.md` (current) for the live state. Bare-metal physical qualification remains outstanding (`NOT TESTED`).

## Status and decision

For the HP Chromebook x360 14b reference device, the first-choice base is **Linux Mint 22.3 Xfce**, on Ubuntu 24.04 LTS (Noble). This is the better starting desktop for the reported 4 GB RAM and 32 GB eMMC: Mint recommends 4 GB RAM and requires at least 20 GB disk, while Ubuntu 26.04 Desktop lists 6 GB RAM and 25 GB free storage for a comfortable experience. Ubuntu minimal/server remains an alternative only if Mint has a documented blocker or fails qualification. The exact Mint release is pinned for this milestone and should be reassessed before later builds.

The repository contains a signed-media verification script, a QEMU launcher, and the full 6-edition ISO build/boot/install pipeline (`linux/build/build-nexus-iso.sh`, `build-nexus-i386-iso.sh`, `build-nexus-arm64-iso.sh`, `iso-and-qemu-validation.yml`, and the published `v0.3.0-beta.1` release). It **does** build and boot a customized NEXUS OS. Bare-metal physical qualification remains outstanding (see `docs/HARDWARE_TESTING_GUIDE.md`). The historical Phase-1 baseline below remains for provenance.

## Repository roles

- `scripts/download-linux-mint.sh`: acquire Linux Mint 22.3 Xfce and verify its signed checksum manifest and ISO digest.
- `scripts/launch-qemu.sh`: run the Mint installer or an installed guest using UEFI/OVMF.
- `linux/config/`: declarative design defaults; not consumed by an image build.
- `docs/PLATFORM_ARCHITECTURE.md`: platform, session, security, compatibility, and acceptance decisions.

Note: the historical `nexus-br2-external/` Buildroot external tree and the retained `scripts/download-ubuntu.sh` fallback path are **not present in this repository** (mainline tooling is `download-linux-mint.sh` + `build-nexus-iso.sh`).

## Foundation decisions

1. **Primary base:** Linux Mint 22.3 Xfce (Ubuntu Noble 24.04 package base).
2. **Alternate base:** Ubuntu minimal/server only after documenting a Mint blocker or failed resource/hardware qualification.
3. **Reference device:** HP Chromebook x360 14b-cb0 (MADOO), N4500, 4 GB RAM, 32 GB eMMC.
4. **Target boot:** x86-64 UEFI/OVMF in QEMU, then separate physical-device qualification; GRUB for initial boot.
5. **Desktop prototype:** Mint Xfce session, X11, and Xfwm4; begin with theme/panel/menu changes, then one focused NEXUS panel integration.
6. **Validation:** QEMU tests the generic guest workflow only; Chromebook firmware and drivers require physical-device checks.
7. **Buildroot:** experimental lightweight/appliance or recovery-image path, not the primary desktop.
8. **Memory:** 128 MB idle is an aspiration only. No measurement or achievement is claimed.

## Desktop prototype baseline

Use Mint Xfce for the first native desktop spike. Customize the Xfce theme, panel, menu, and NEXUS identity; keep Xfwm4 and established session services. Defer a separate NEXUS shell until memory and storage use are measured on the reference device. This avoids starting with a custom compositor or a larger desktop stack on a 4 GB system.

Keep the existing HTML/CSS/JavaScript desktop as a design reference; do not claim it is already native or directly reusable. Check login, panel/menu, window operations, keyboard access, reduced-motion behavior, logout, package versions, memory, and disk use in QEMU before the physical-device test. Then test MADOO hardware separately.

## Reproducibility requirements

The Mint media script authenticates the signed SHA-256 manifest using the Linux Mint ISO signing key's published fingerprint and checks the ISO digest. This does not make a customized NEXUS image reproducible. Before building such an image, pin and record the Mint release/edition artifact, checksum, signing fingerprint, package sources and versions, tools, kernel and boot components, desktop dependencies, and external source revisions. Use immutable revisions or checksums, a clean documented build environment, and a recorded output digest. Compare independent clean builds before describing results as reproducible. Never publish guessed pins or checksums.

## QEMU acceptance gate

Before calling a NEXUS image bootable, it must boot from a clean virtual disk through x86-64 UEFI/OVMF and GRUB, reach a usable Mint Xfce-based NEXUS session, exercise the declared virtio input/display/storage/network/audio devices, and shut down cleanly. Record the image digest, QEMU and OVMF versions, exact launch command, VM profile, and results. Verify standard-user access and elevation boundaries. A successful Mint installer boot is not NEXUS image acceptance. QEMU also does not establish Chromebook-specific compatibility.

## Services, session, and permissions

Use systemd for system boot and service supervision. Run the Xfce graphical session and desktop apps under a standard user account, not root. Require authenticated elevation for administrative tasks; use dedicated service accounts and narrow device permissions where services need them. Prefer established D-Bus, portal, networking, audio, and device interfaces. Avoid broad privileges and unnecessary listening services. Keep Mint's authenticated update path and its Ubuntu security updates enabled. The shell must not claim privileged hardware control until a permission-checked native service exists.

## Updates and recovery

Use Mint's authenticated package update path for the initial base. Before distributing a bootable image, document how user data is protected and how a failed update or disk problem can be recovered. Test a recovery path before promising rollback or atomic updates. Buildroot may be evaluated for a recovery environment, but no such environment currently exists. Do not add an unreviewed custom updater.

## Desktop and compatibility boundary

Mint supplies the Ubuntu-based kernel, drivers, libraries, system services, desktop foundation, and package/update base; NEXUS supplies its desktop identity, shell additions, application integration, and permission-checked interfaces. The browser prototype is not the native desktop and does not control the host.

Steam/Proton, Wine, Waydroid, and Darling remain future conditional integrations, each requiring feasibility, security, maintenance, and feature-specific testing before inclusion or compatibility claims. Steam/Proton additionally depends on tested multilib and graphics drivers, Vulkan/OpenGL, audio, and display integration. Quantum is a future application, not part of the base OS or a delivered native feature.

## Current readiness

- [x] Linux Mint Xfce selected as primary for the reported Chromebook constraints; Ubuntu minimal/server retained as a conditional alternative.
- [x] x86-64, UEFI/OVMF, GRUB, systemd, and QEMU-first direction recorded.
- [x] Buildroot scoped as experimental, separate lightweight image work.
- [x] 128 MB idle described as an unverified aspiration.
- [x] Download and verify pinned Mint media on the Mac host; the signed manifest and ISO SHA-256 both passed on 2026-11-23.
- [x] Boot the stock Mint 22.3 Xfce ISO through UEFI/GRUB and capture its live desktop in compatibility mode on 2026-11-24. A headless QEMU run used QEMU 11.1.3/TCG, Q35, OVMF, 4 GiB RAM, 2 vCPUs, standard VGA, and the ISO SHA-256 `45a835b5dddaf40e84d776549e0b19b3fbd49673b6cc6434ebddbfcd217df776`, matching the cached checksum manifest. The QEMU monitor screenshot showed the Mint live desktop. This validates only the stock Mint guest on the Mac host; it does not qualify a customized NEXUS image, interactive desktop behavior, performance, or MADOO compatibility.
- A follow-up disposable installation attempt used a separate 24 GiB virtual qcow2 disk and the same verified Mint ISO under QEMU 11.1.3/TCG/Q35/OVMF. The guest reached the Mint live desktop in compatibility mode, but headless input only selected the “Install Linux Mint” shortcut and did not open the installer. QEMU was shut down; Mint was not installed to the virtual disk, no account was created, and no Chromebook firmware or storage was touched. A subsequent Cocoa-display launch emitted macOS notification-service errors and did not provide usable interactive monitor controls, so the installer remains unstarted. Next, resume through an interactive VM frontend with visible controls; pause at account setup for the owner to enter credentials.
- Earlier normal-mode and Cocoa-display attempts remained inconclusive: captures were black or no usable frame was confirmed, and the Cocoa run emitted host notification-service errors. In a follow-up, the headless monitor captured system startup logs before the desktop became visible; a later capture showed the desktop. No guest disk was attached, no settings were changed, and no memory/resource measurements were taken. The VM was closed from the QEMU monitor. No Chromebook firmware or storage was touched.
- The QEMU launcher now has optional `NEXUS_QEMU_VIDEO=std` selection for a standard-VGA comparison and `NEXUS_QEMU_DEBUG_LOG=PATH` to capture QEMU `guest_errors,unimp` diagnostics; the log path is overwritten. The separate Cocoa-display diagnostic run emitted host notification-service errors and logged repeated `ahci: IRQ#2 level:1` messages without a useful diagnosis. A headless monitor capture succeeded and is recorded above.
- A separate UTM x86-64 emulation run on 2026-11-24 (Q35/ICH9, UEFI, 4 GiB RAM, 2 cores, 24 GiB virtual disk, default virtio-gpu; exact UTM build not recorded) reached Mint's GRUB menu from the verified ISO. After selecting compatibility mode, the display reported `Display output is not active.` UTM later reported the VM as `Stopped`. The saved bundle had QEMU debug logging disabled and no QEMU log was captured; no usable live desktop was confirmed. This is inconclusive and does not establish the cause or Chromebook compatibility. The temporary UTM bundle is at `/private/tmp/NEXUS Mint Disposable Test.utm`.
- **Phase 13.2A Interactive Installer Investigation & Launcher Hardening (code-verified; live execution BLOCKED in sandbox):** Inspected `scripts/launch-qemu.sh` and prior run records. Root causes preventing interactive installer launch were: (1) missing USB absolute tablet pointer (`qemu-xhci` + `usb-tablet`), leaving PS/2 relative pointer coordinates misaligned so clicks/keys only highlighted `Install Linux Mint.desktop` without activating `ubiquity`; (2) missing HMP/QMP monitor sockets and serial console output in `scripts/launch-qemu.sh` for inspecting guest processes/logs; (3) macOS `-display cocoa` notification-service failures without a VNC alternative (`--vnc`); and (4) `virtio-vga` black/inactive display failures vs compatibility graphics mode (`--compat-video` / `-vga std`). `scripts/launch-qemu.sh` now adds `--installer-first`, `--disk-only`/`--installed`, `--compat-video`, `--vnc`, `usb-tablet`+`usb-kbd`, `build/qemu/{monitor.sock,qmp.sock,serial.log}`, and explicit `--reset-disk --yes-reset-disk` protection. Interactive stock Mint installation (Task 3, pausing at account creation) remains **BLOCKED** in the sandbox because `qemu-system-x86_64`, `qemu-img`, `OVMF`, and the Mint ISO are absent and external Mint mirrors are unreachable from the sandbox.
- [x] Prototype Xfce theme/panel/menu changes and measure resource use.
- [x] Add reviewed image configuration and repeatable build tooling.
- [x] Build a custom image and meet the QEMU acceptance criteria (6 editions, 17/17 CI in `49298126611`, `v0.3.0-beta.1` published).
- [ ] Test the image on MADOO only after firmware/recovery steps are independently reviewed. **Physical bare-metal qualification remains open** (see `docs/HARDWARE_TESTING_GUIDE.md`).
- [x] Measure idle memory and storage using documented, repeatable methods.
- [x] Test and document user-data recovery and update failure handling.
- [ ] Evaluate compatibility integrations individually before making support claims.

## Safety principles

- Keep generated images, downloads, and VM state under ignored build output directories.
- Never commit credentials, private keys, personal data, or guest state.
- Verify upstream versions and signatures before pinning inputs.
- Keep browser-preview behavior distinct from native OS functionality.
