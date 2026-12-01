# NEXUS OS Editions and Application Compatibility

## Are these different operating systems?

No. NEXUS Cinnamon, XFCE, Lite LXQt, and Lite Openbox are four editions of the same NEXUS OS distribution. They share the same x86_64 Linux Mint 22.3 / Ubuntu 24.04 LTS (Noble) base, Linux kernel and systemd foundation, signed APT package ecosystem, NEXUS services, installer/recovery tools, and core security approach. The editions mainly differ in their desktop environment, default applications, package selection, and minimum practical hardware resources. They are separate ISO images, not four unrelated operating systems.

| Edition | Desktop | Best fit | RAM guidance |
|---|---|---|---|
| Standard (Cinnamon) | Cinnamon / Muffin | Full-featured flagship desktop | 2 GiB minimum target; 4 GiB recommended |
| XFCE | Xfce | General-purpose desktop with a lighter desktop shell | 2 GiB minimum target; 4 GiB recommended |
| Lite LXQt | LXQt with Openbox | Lightweight desktop with Qt-native tools | 1 GiB practical minimum; 2 GiB recommended |
| Lite Openbox | Openbox with tint2 | Lowest-resource edition | 512 MiB experimental floor; 1 GiB recommended |

These are project targets, not a promise that every laptop with the stated memory will be usable. CPU, storage, graphics, firmware, drivers, cooling, and workload matter too. Lite at 512 MiB is experimental, not a recommended everyday configuration.

## Is it a fully functioning operating system?

The Linux ISO editions are intended to be bootable, installable Linux systems, not just the browser-based desktop prototype in the repository. They include a Linux base, desktop session, package management, system services, user applications, and NEXUS-specific tools. The web prototype by itself is not an operating system and does not control hardware.

CI/QEMU tests can verify ISO construction, virtual boot, virtual-disk installation, desktop/application launches, and selected reboot/persistence paths. They cannot establish that the system works on every physical laptop. Physical Wi-Fi, Bluetooth, audio, graphics acceleration, touchpads, suspend/resume, battery behavior, firmware, Secure Boot, and OEM-specific storage have to be checked on actual hardware. The repository's validation report explicitly marks physical bare-metal qualification as not tested.

The linked Actions run also reported a Cinnamon Ubiquity GUI validation failure: its process started, but the test did not detect a mapped installer window. That is a genuine unresolved validation failure; the other successful checks do not prove that this check passed or that the graphical installer is production-ready. The automated disk-installer/QEMU path and Ubiquity's interactive GUI are distinct paths. Do not treat a successful CLI installation as proof of a completed Ubiquity wizard install.

Accordingly, NEXUS should be described as an engineering/pre-beta Linux distribution until the current failing validation is resolved and representative real-laptop install, boot, networking, graphics, audio, power, and recovery testing is recorded. Do not advertise universal laptop compatibility or guaranteed installation success.

## Applications from other operating systems

Compatibility depends on the application's format, CPU architecture, dependencies, DRM, drivers, and online services. NEXUS does not make every Windows, Android, or Apple application compatible.

| Application source | NEXUS support | Important limits |
|---|---|---|
| Linux APT / Debian packages | Native | Prefer trusted, signed repositories and packages built for a compatible Ubuntu Noble/Linux Mint base and architecture. Third-party packages can have incompatible dependencies or weaken system security. |
| Linux Flatpak | Native, when Flatpak and a remote are configured | Sandboxed apps may need explicit permissions; availability and hardware integration vary by app. |
| Linux AppImage | Native format, subject to runtime requirements | Requires matching CPU architecture and compatible system libraries; some bundles require FUSE. Verify source and checksum before running. |
| Windows `.exe` / `.msi` desktop apps | Optional Wine translation | Not Windows itself. Apps may be partially compatible or fail due to APIs, drivers, DRM, launchers, or services. Use per-app compatibility evidence; do not assume an app works because Wine is installed. |
| Windows games | Optional Steam/Proton translation | GPU/Vulkan support and each game's status matter. Kernel anti-cheat, proprietary drivers, DRM, and launchers can make games unsupported. |
| Android `.apk` | Optional Waydroid container, subject to kernel and graphics support | Requires a suitable Wayland/container setup and binder support. ARM-only apps on x86_64 need translation. Google Play certification, Play Integrity, banking, and DRM-dependent apps are not guaranteed. |
| macOS `.app` / `.dmg` / `.pkg` and iOS `.ipa` | Unsupported for direct execution | They use Apple-specific formats, runtimes, frameworks, signing, or services. Use a web app or a native Linux alternative; NEXUS does not bypass Apple's protections. |

The Compatibility Centre's static file inspection is not the same as running a compatibility test. Catalog entries marked estimated are estimates, not test results. Optional runtimes are not preinstalled by default, especially in the Lite editions.

## Before installing on a laptop

1. Back up files and keep a recovery method for the existing operating system.
2. Check the target ISO checksum and confirm the edition's hardware requirements.
3. Test the live session first: Wi-Fi, sound, graphics, brightness keys, touchpad, sleep/wake, and external displays.
4. Confirm UEFI/Secure Boot requirements and the exact target disk/partition plan. Installation can erase data; never select a disk until you have verified it.
5. Prefer a disposable virtual machine or spare device for early testing. For dual boot, make a verified backup and account for Windows BitLocker and Fast Startup.
6. Record the laptop model, edition, firmware mode, and any working/non-working devices in a hardware qualification report.

Passing QEMU tests is useful evidence for virtual hardware and regression testing, but it does not replace these physical-device checks.
