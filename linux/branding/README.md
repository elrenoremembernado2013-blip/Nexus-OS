# NEXUS OS Branding & Launcher Layer

Files in this directory supply additive NEXUS branding, unified app launching, and desktop entries for all four Linux Mint 22.3-based editions (**Cinnamon**, **Xfce**, **Lite LXQt**, and **Lite Openbox**). They do not overwrite `/etc/os-release` or replace Mint core packages:

- `nexus-logo.svg`: vector emblem installed to `/usr/local/share/nexus-os/branding/nexus-logo.svg`.
- `nexus-firstboot.desktop`: desktop-session autostart entry pointing to `/usr/local/bin/nexus-firstboot`.
- `nexus-launch-app.sh`: installed as `/usr/local/bin/nexus-launch-app`; resolves edition-appropriate file manager, terminal, monitor, settings, store, browser, Quantum UI, and NEXUS CLI tools.
- `applications/`: `.desktop` entries for NEXUS apps and launchers staged into `/usr/share/applications/` across editions.

Edition-specific desktop styling and ISO boot menu labels (`GRUB` / `ISOLINUX` titles, `/etc/skel/Desktop/nexus-installer.desktop`, and offline UI bundle under `/usr/local/share/nexus-os/ui/`) are applied by `linux/cinnamon/apply-nexus-cinnamon.sh`, `linux/mint/apply-nexus-xfce.sh`, `linux/lite/apply-nexus-lite.sh`, `linux/lite/scripts/apply-nexus-lite-lxqt.sh`, and `linux/build/apply-iso-branding.sh`. Custom Plymouth boot splash and LightDM login artwork are not currently overridden (Mint defaults remain in place).
