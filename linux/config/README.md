# NEXUS Linux Configuration Directory

Host/guest defaults and package manifests for the standard Linux Mint 22.3 (`x86_64`) editions:

- `nexus-standard-cinnamon.conf`: **NEXUS Cinnamon** defaults (`cinnamon` / Muffin, `>= 2048 MiB` min / `4096 MiB` recommended).
- `cinnamon-packages.list`: categorized APT manifest for the Cinnamon ISO.
- `nexus-system.conf`: **NEXUS Xfce** defaults and 4 GiB / 32 GiB baseline (`xfce` / Xfwm4).
- `mint-packages.list`: categorized APT manifest for the Xfce edition.

## How these files are consumed

- **By edition selection** — `sudo bash linux/build/build-nexus-iso.sh --edition cinnamon|xfce` picks the matching `.conf` + `.list` automatically (see `linux/build/build-nexus-iso.sh`'s edition table).
- **By environment override** — point a build at different files without editing anything:
  ```sh
  sudo env NEXUS_SYSTEM_CONF=/path/to/custom.conf \
           NEXUS_PKG_MANIFEST=/path/to/custom.list \
           bash linux/build/build-nexus-iso.sh --edition xfce
  ```
- **By the QEMU launcher** — `scripts/launch-qemu.sh` reads `nexus-system.conf` for VM defaults; override per-run with `NEXUS_RAM_MB`, `NEXUS_CPUS`, `NEXUS_QEMU_ACCEL`, etc.

The four Lite editions live separately under `linux/lite/` so edition configs and package lists remain isolated:

- **Lite Openbox (`x86_64`):** `linux/lite/nexus-lite.conf`, `linux/lite/lite-packages.list`, `linux/lite/manifests/lite-openbox-packages.list`
- **Lite LXQt (`x86_64`):** `linux/lite/nexus-lite-lxqt.conf`, `linux/lite/manifests/lite-lxqt-packages.list`
- **Lite 32-bit (`i386` Debian 12):** `linux/lite/nexus-lite-i386.conf`, `linux/lite/manifests/lite-i386-packages.list`
- **Lite ARM64 (`arm64` Debian 12):** `linux/lite/nexus-lite-arm64.conf`, `linux/lite/manifests/lite-arm64-packages.list`

Do not store credentials, private keys, tokens, or machine-specific secrets here.
