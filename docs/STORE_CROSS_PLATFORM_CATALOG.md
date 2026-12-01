# Cross-platform software in NEXUS Store

NEXUS Store is primarily a Linux package manager interface. It can search and install native APT and Flatpak packages when the Linux host bridge is connected. Windows and Android entries describe optional compatibility runtimes; they do not mean that every Windows installer or Android app is downloadable or guaranteed to run. Apple formats are information-only because direct macOS/iOS execution is unsupported on Linux.

## Current listings

| Store listing | Package source / ID | What it provides | Limits |
|---|---|---|---|
| Steam | APT `steam-installer` | Linux Steam client; Steam Play/Proton can run some Windows games | Proton is per-game compatibility, not Windows. Vulkan/GPU support, DRM and anti-cheat determine whether a game works. |
| GameMode | APT `gamemode` | Optional Linux gaming performance service | Not a Windows compatibility layer. |
| Lutris | Flatpak `net.lutris.Lutris` | Game-library and runner manager, including optional Wine runners | Requires Flatpak/Flathub and user configuration; games are not bundled. |
| Heroic Games Launcher | Flatpak `com.heroicgameslauncher.hgl` | Launcher for supported GOG/Epic/Amazon libraries | Requires account/network setup and optional Wine/Proton runners; title support varies. |
| Bottles | Flatpak `com.usebottles.bottles` | GUI for isolated Wine environments for some Windows apps | Does not guarantee a given `.exe` or `.msi`; drivers, DRM and Windows services may be unsupported. |
| Waydroid | APT `waydroid` runtime | Optional Android container for compatible APKs | Requires compatible kernel binder support and Wayland/nested compositor; Google Play certification and Play Integrity are not included. |
| macOS / iOS guidance | Informational listing; no package | Points users to web apps and Linux alternatives | `.app`, `.dmg`, `.pkg` and `.ipa` are not installable or executable on NEXUS Linux. |

## Store behavior and safety

- A native listing is installable only when it has a real Linux package ID and the native package service is available. The operation uses APT/Flatpak and the normal PolicyKit authentication path.
- Informational compatibility entries must not be presented as downloadable packages. In particular, do not invent package IDs for individual Windows or Android applications and do not claim Apple app support.
- Wine, Proton and Waydroid are runtimes/containers. The actual application/game still needs a legitimate source, matching architecture, and its own compatibility checks.
- Compatibility classifications marked **Estimated** are not test results. Static file inspection does not execute or certify an application.
- Lite editions keep heavyweight compatibility runtimes optional; low memory, graphics hardware and kernel support can prevent them from being useful.

See `docs/CROSS_PLATFORM_COMPATIBILITY.md` for runtime requirements and unsupported cases, and `docs/NEXUS_EDITIONS_AND_COMPATIBILITY.md` for laptop qualification guidance.
