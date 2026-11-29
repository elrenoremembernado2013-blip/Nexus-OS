# NEXUS OS Branding Layer

Files in this directory supply additive NEXUS branding for the Linux Mint 22.3 based editions (Standard Cinnamon, XFCE, Lite LXQt, and Lite Openbox). They do not overwrite `/etc/os-release` or replace Mint core packages:

- `nexus-logo.svg`: vector emblem installed to `/usr/local/share/nexus-os/branding/nexus-logo.svg`.
- `nexus-firstboot.desktop`: desktop-session autostart entry pointing to `/usr/local/bin/nexus-firstboot`; each provisioner installs the shared launcher.
- Panel, Whisker Menu, and GTK3 CSS overrides live in `linux/xfce/nexus-dark.css` and are applied per-user by `linux/mint/apply-nexus-xfce.sh`.

Boot (Plymouth/GRUB) and login (LightDM) branding assets remain future work and
should be packaged cleanly as additive configuration overrides once live guest testing
begins.
