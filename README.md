# NEXUS OS — Linux Distribution & Desktop Prototype

NEXUS OS includes a lightweight browser-based desktop prototype and an engineering-stage Linux Mint 22.3 (Ubuntu 24.04 LTS) ISO build. The browser prototype does not control host hardware; the Linux editions are separate bootable ISO images based on the same Linux distribution foundation.

## Prototype features
- Desktop wallpaper, top bar, dock and shortcuts
- App launcher with search
- Control Centre with local Do Not Disturb and lightweight-mode preferences, plus a desktop-only brightness preview
- Notifications entry integrated into Control Centre
- File Manager with an explicit user-selected folder, browsing, search, preview, create, rename, copy, move and delete where supported by the browser
- Software Centre catalogue with search and categories
- System Monitor interface that clearly reports unavailable native telemetry
- Explicit native-service capability boundary that rejects unavailable integrations instead of fabricating values
- Notes with browser-local autosave
- Settings: appearance, wallpaper, accent, glass, performance, notifications, accessibility, system information and native-integration status pages
- Browser launcher (opens valid HTTP/HTTPS links in a new tab)
- Terminal preview with an explicit unavailable-native-Bash state; no fake commands are executed
- Quantum Learning Studio with offline lessons (quantum concepts, Spanish, French, Python), a real single-qubit state-vector lab (`H`, `X`, `Z`, measurement), local XP progress, and an offline lesson library
- Gaming Hub preview
- Basic calculator

## Run
Serve the repository over HTTP (recommended over `file://` so the File System Access API, local storage, and canvas colour sampling behave consistently):

```sh
python3 -m http.server 4173
# or: npm run dev
```

Then open `http://localhost:4173` in a modern browser.

## Validate
Run `bash scripts/check-foundation.sh` (or `npm test`) from the repository root. This checks the Linux Mint helper scripts and configuration, runs `--dry-run` / `--help` smoke checks, validates JavaScript, and exercises the prototype checks.

## Prototype limitations
The File Manager uses browser file-system permissions only after the user explicitly chooses a folder. Browsers without the File System Access API can open selected files for read-only preview; folder write access is unavailable in that mode. The terminal preview does not execute commands. Native OS integrations are available only in the Linux guest when its local NEXUS system bridge is installed and active.

## Linux foundation & ISO validation status
NEXUS OS is an engineering-stage Linux Mint 22.3 (Ubuntu 24.04 LTS "Noble") distribution build across four editions (Standard Cinnamon, XFCE, Lite LXQt, and Lite Openbox) with reproducible ISO remastering and QEMU validation. All editions share the Linux base and NEXUS integration; desktop environments, package manifests, resource use, and default applications vary. This is not a public release or a guarantee of compatibility with every laptop. See [NEXUS editions, hardware qualification, and application compatibility](docs/NEXUS_EDITIONS_AND_COMPATIBILITY.md) for what is shared, what differs, supported app formats, and known limitations.

The latest referenced full-matrix report is historical and does not supersede the current Actions run. That run detected a Cinnamon Ubiquity GUI validation failure (installer process started, but the test did not detect its window). The issue remains unresolved until corrected and rerun. QEMU validation does not test physical Wi-Fi, Bluetooth, audio, GPU acceleration, suspend/resume, battery life, or OEM firmware behavior; representative bare-metal laptop testing is still required.

## Next validation priorities
1. Resolve the current Ubiquity installer-window validation failure and rerun the complete edition matrix.
2. Verify graphical installation, first boot, persistence, updates, and recovery on disposable virtual disks; distinguish launcher visibility from a completed installation.
3. Run Stage B/C hardware qualification on representative physical devices before making hardware compatibility claims.
4. Review wallpaper source authenticity, licence, and attribution image by image; catalogue metadata alone is not proof that an image is a photograph.
5. Complete release signing, checksums, provenance, and recovery documentation before public distribution.

The native bridge, PTY-backed Bash terminal, app integrations, and four edition build paths exist in the repository; implementation and runtime coverage still require continued testing. Cross-OS compatibility is limited and app-specific: Linux apps are the native target, Windows apps may work through optional Wine/Proton, Android apps may work through optional Waydroid, and macOS/iOS applications are not supported for direct execution. See the compatibility guide before relying on an app.
