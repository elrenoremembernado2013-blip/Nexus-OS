# NEXUS OS Branding & Launcher Layer

Additive NEXUS branding, the unified app launcher, and desktop entries for all **6 NEXUS OS editions** — the four Linux Mint 22.3 (`x86_64`) editions (**Cinnamon**, **Xfce**, **Lite LXQt**, **Lite Openbox**) plus the two Debian 12 (`bookworm`) editions (**Lite 32-bit `lite-i386`** and **Lite ARM64 `lite-arm64`**). Nothing in this directory overwrites `/etc/os-release` or replaces base core packages.

## Files

| File | Installed as | Purpose |
|---|---|---|
| `nexus-logo.svg` | `/usr/local/share/nexus-os/branding/nexus-logo.svg` | Vector NEXUS emblem |
| `nexus-firstboot.desktop` | Desktop-session autostart entry | Launches `/usr/local/bin/nexus-firstboot --autostart --non-interactive --mark-done` on first login |
| `nexus-launch-app.sh` | `/usr/local/bin/nexus-launch-app` | Resolves the edition-appropriate file manager, terminal, monitor, settings, store, browser, Quantum UI, and NEXUS CLI tools for a given `<role>` |
| `applications/` | Staged into `/usr/share/applications/` | `.desktop` entries for NEXUS apps and launchers |

Edition-specific desktop styling and ISO boot-menu labels (`GRUB` / `ISOLINUX` titles, `/etc/skel/Desktop/nexus-installer.desktop`, and the offline UI bundle under `/usr/local/share/nexus-os/ui/`) are applied automatically during image builds by `linux/cinnamon/apply-nexus-cinnamon.sh`, `linux/mint/apply-nexus-xfce.sh`, `linux/lite/apply-nexus-lite.sh`, `linux/lite/scripts/apply-nexus-lite-lxqt.sh`, and `linux/build/apply-iso-branding.sh`.

## Plymouth boot splash themes (`plymouth/`)

Each edition ships its own Plymouth theme with a weighted `0% → 100%` boot progress bar and a LUKS2 passphrase prompt, installed via `plymouth/install-nexus-plymouth.sh`:

| Edition | Theme |
|---|---|
| `cinnamon` (`standard`) | `nexus-horizon-dawn` |
| `xfce` | `nexus-single-stroke` |
| `lite-lxqt` | `nexus-obsidian-prism` |
| `lite` | `nexus-lite-telemetry` |
| `lite-i386` | `nexus-amber-phosphor` |
| `lite-arm64` | `nexus-silicon-pulse` |

The build pipeline verifies that the expected theme is packed into each ISO's `casper/initrd` (see `linux/build/verify-nexus-iso.sh`), and the live-ISO builder rebuilds the initramfs after staging the theme (see `linux/build/build-nexus-iso.sh`).
