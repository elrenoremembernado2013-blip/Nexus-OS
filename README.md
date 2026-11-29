# NEXUS OS — Linux Distribution & Desktop Prototype

NEXUS OS includes a lightweight browser-based desktop prototype and an engineering-stage Linux Mint 22.3 (Ubuntu 24.04 LTS) ISO build. The browser prototype does not control host hardware; the Linux editions are separate native builds and are not yet a publicly released beta or stable OS.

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
- Quantum Learning Studio with offline lessons (quantum concepts, Spanish, French, Python), a real single-qubit state-vector lab (`H`, `X`, `Z`, measurement), local XP progress, and an offline lesson guide (not a connected AI service)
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
Run `bash scripts/check-foundation.sh` (or `npm test`) from the repository root. This checks the Linux Mint helper scripts and configuration, runs `--dry-run` / `--help` smoke checks, validates JavaScript syntax with Node.js, runs unit tests for the app registry, window manager, native-service boundary, calculator parser, browser URL validator, store catalog, file helpers, calendar, and terminal preview, verifies local scripts/styles/icons referenced by `index.html` and the Store catalog, and rejects unsafe `eval()`/`Function()` execution patterns. Node.js and Python 3 are required for the prototype checks.

## Prototype limitations
The File Manager uses browser file-system permissions only after the user explicitly chooses a folder. Browsers without the File System Access API can open selected files for read-only preview; folder mutations remain unavailable there. File operations are confined to the browser-granted folder. Package installation, hardware controls, system monitoring and Steam/Proton support are not native Linux integrations. Wi-Fi, Bluetooth and system volume controls are unavailable here; no host metrics are fabricated. Notes and desktop preferences use local browser storage. The Browser opens websites in separate tabs.

## Linux foundation & ISO validation status
NEXUS OS is an engineering-stage Linux Mint 22.3 (Ubuntu 24.04 LTS "Noble") distribution build across four editions (Standard Cinnamon, XFCE, Lite LXQt, and Lite Openbox) with reproducible ISO remastering, disposable-disk installation, and QEMU CI validation. **It is not yet a publicly released beta/stable OS, and bare-metal physical hardware (GPU acceleration, Wi-Fi, Bluetooth, audio, suspend/resume) has not yet been qualified.** See [Phase 23: Bootable ISO, Installation & Real-World Validation](docs/PHASE_23_BOOTABLE_ISO_VALIDATION.md) and the [MADOO Chromebook qualification plan](docs/MADOO_CHROMEBOOK_QUALIFICATION.md) for verified results, host prerequisites, and remaining hardware checks.

## Next validation priorities
1. Complete the current four-edition ISO/QEMU matrix and resolve any reproducible failures before treating an image as a beta candidate.
2. Verify full graphical installation, first boot, persistence, updates, and recovery on disposable virtual disks; distinguish launcher visibility from a completed installation.
3. Run Stage B/C hardware qualification on representative physical devices before making hardware compatibility claims.
4. Review wallpaper source authenticity, licence, and attribution image by image; catalogue metadata alone is not proof that an image is a photograph.
5. Complete release signing, checksums, provenance, and recovery documentation before public distribution.

The native bridge, PTY-backed Bash terminal, app integrations, and four edition build paths already exist in the repository; their implementation and runtime coverage still require continued testing.
