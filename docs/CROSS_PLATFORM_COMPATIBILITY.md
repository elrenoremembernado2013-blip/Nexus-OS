# NEXUS OS — Cross-Platform Application Compatibility (Phase 22)

NEXUS OS supports four application ecosystems transparently without claiming universal compatibility. Applications are clearly classified as **Native**, **Compatible**, **Partially compatible**, **Experimental**, **Unsupported**, or **Not tested**, and **Tested** entries are distinguished from **Estimated** compatibility.

## 1. Supported Ecosystems

### Linux (`Native` & JVM)
- **APT / `.deb`**: Primary signed system package ecosystem (`nexus-store-cli.sh`, `pkexec apt-get`, `dpkg-deb`).
- **Flatpak + Flathub**: Sandboxed desktop applications via Flathub (`nexus-compat-cli install-runtime flathub --confirm`) with inspectable portal permissions (`Settings -> Privacy & Security`).
- **AppImage**: Portable ELF + SquashFS bundles requiring matching CPU architecture, user execute permission (`+x` set only by the user after verification), and FUSE2 (`libfuse2t64` / `libfuse2`).
- **Cross-Platform Java (`.jar`)**: Inspected read-only via ZIP manifest and launched via optional OpenJDK (`nexus-compat-cli install-runtime java --confirm`).
- **Fedora/RHEL `.rpm`**: Inspected statically and guided toward native `.deb`/Flatpak/AppImage downloads (or careful `alien` conversion).

### Windows & DOS (`Translated` — Optional / Preinstalled on Full Editions)
- **Wine + `wine32:i386` + `winetricks`**: Full editions (`cinnamon` and `xfce`) configure `i386` multiarch and `wine` + `winetricks` so both 64-bit and 32-bit `.exe`/`.msi` apps run inside isolated user prefixes (`~/.local/share/nexus-os/wine-prefixes/<name>`).
- **Bottles (Flatpak · DXVK/VKD3D)**: Optional one-click prefix & dependency manager (`nexus-compat-cli install-runtime bottles --confirm`) for modern Windows productivity software and installers needing VC++/`.NET`/DXVK.
- **Proton (Steam Play)**: Runs compatible Windows games via Steam/Lutris/Heroic with Vulkan/DXVK. Games relying on kernel-level anti-cheat (e.g. Vanguard, Ricochet, Faceit) or Windows kernel drivers remain **Unsupported**.
- **DOSBox (MS-DOS / Win16)**: Optional runtime (`nexus-compat-cli install-runtime dosbox --confirm`) for legacy 16-bit MZ `.exe`/`.com` programs.
- **Windows Store (`.msix` / `.appx`)**: Inspected read-only and reported honestly as **Unsupported** (UWP/AppContainer APIs are not supported by Wine).

### Android (`Containerised` — Optional)
- **Waydroid**: Optional LXC Android container requiring Linux kernel `binder_linux` support and a Wayland compositor (or nested `weston`/`cage` on X11 Cinnamon/Xfce/Openbox/LXQt).
- **Google Play Services**: Not included by default. Apps requiring Google Play Integrity / SafetyNet attestation remain **Unsupported** unless the user independently deploys compatible services.
- **ARM vs x86_64**: Pure ARM APKs (`arm64-v8a` / `armeabi-v7a`) on `x86_64` require binary translation (`libndk_translation` / `houdini`).
- **Low-RAM & Lite Editions**: Waydroid is optional and explicitly discouraged on `< 3.5 GiB` RAM and Lite editions.

### Apple (`Unsupported` — Honest Alternatives)
- Direct execution of macOS (`.dmg`, `.pkg`, `.app`, Mach-O) and iOS (`.ipa`, FairPlay/UIKit) applications is **Unsupported** on Linux due to Darwin/XNU ABI differences, proprietary Apple frameworks, code signing/FairPlay DRM, and Apple licensing terms.
- NEXUS OS never attempts to circumvent Apple licensing or security protections. Users are guided to official Web Apps (iCloud Web, Apple Music Web) or native open-source Linux alternatives (LibreOffice, GIMP, Kdenlive, Ardour, VS Code, Thunderbird).

## 2. Security & Least-Privilege Guarantees
- **Read-only inspection**: `nexus-compat-cli.sh inspect` and `NexusCompatibilityClassifier.classifyBuffer()` read only magic bytes/headers and **never execute** downloaded `.exe`, `.msi`, `.AppImage`, or `.apk` files.
- **Explicit user confirmation**: Launching external binaries (`nexus-compat-cli launch`) and installing optional runtimes (`nexus-compat-cli install-runtime`) require explicit confirmation and PolicyKit (`pkexec`) authentication where privileged.
- **Preserved Linux security**: UFW firewall, APT GPG signature verification, PolicyKit, and Flatpak sandboxes are never weakened for compatibility.
- **6-Edition Parity**: Cinnamon, Xfce, Lite LXQt, Lite Openbox (`x86_64`), Lite 32-bit (`lite-i386`), and Lite ARM64 (`lite-arm64`) all ship `nexus-compat-cli` and `nexus-compatibility.desktop`, while Wine, Bottles, Proton, and Waydroid remain strictly optional and excluded from Lite package manifests (with Wine/x86 Windows translation restricted to x86 architectures unless user-installed binary translation is configured on ARM64).
