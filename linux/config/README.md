# NEXUS Linux Configuration Directory

This directory holds host/guest defaults and package manifests for the standard Linux Mint 22.3 editions:

- `nexus-standard-cinnamon.conf`: **NEXUS Cinnamon** defaults (`cinnamon` / Muffin, `>= 2048 MiB` min / `4096 MiB` recommended).
- `cinnamon-packages.list`: categorized APT manifest for the Cinnamon ISO (`build-nexus-iso.sh --edition cinnamon`).
- `nexus-system.conf`: **NEXUS Xfce** defaults and 4 GiB / 32 GiB baseline (`xfce` / Xfwm4, consumed by `build-nexus-iso.sh --edition xfce` and `scripts/launch-qemu.sh`).
- `mint-packages.list`: categorized APT manifest for the Xfce edition.

The two Lite editions live separately under `linux/lite/` so edition configs and package lists remain isolated:
- **Lite Openbox:** `linux/lite/nexus-lite.conf`, `linux/lite/lite-packages.list`, `linux/lite/manifests/lite-openbox-packages.list`
- **Lite LXQt:** `linux/lite/nexus-lite-lxqt.conf`, `linux/lite/manifests/lite-lxqt-packages.list`

Do not store credentials, private keys, tokens, or machine-specific secrets here.
