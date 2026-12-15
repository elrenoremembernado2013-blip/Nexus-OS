# Copilot Instructions — NEXUS OS

You are the implementation engineer for NEXUS OS. Work directly in this repository, preserve existing features and visual identity, and make changes in small tested increments.

## Project goal
Build a lightweight, secure, customizable desktop environment designed to run smoothly on older computers. NEXUS OS ships **6 bootable live ISOs** (`cinnamon`, `xfce`, `lite-lxqt`, `lite` — Linux Mint 22.3 `x86_64`; `lite-i386` and `lite-arm64` — Debian 12 `i386`/`arm64`) plus a standalone **browser-based desktop prototype** (`index.html` + `app.js`). The prototype is a visual/integration reference, not the native desktop; keep the two clearly identified and never misrepresent one as the other.

## Linux-native desktop direction

The 4 64-bit Mint editions (`cinnamon`, `xfce`, `lite-lxqt`, `lite`) build on **Linux Mint 22.3 (Ubuntu 24.04 LTS Noble)**; the `lite-i386` / `lite-arm64` editions build on **Debian 12 Bookworm** for authentic 32-bit and ARM64 UEFI hardware. All 6 editions ship per-edition Plymouth boot splashes (installed via `install-nexus-plymouth.sh`), `zstd` ZRAM, UFW, `systemd`, and the `nexus-*` CLI tooling. Bare-metal physical hardware is **not yet qualified** — QEMU-only as of v0.3.0-beta.1. See `docs/PLATFORM_ARCHITECTURE.md`, `docs/LINUX_FOUNDATION.md`, and `docs/HARDWARE_TESTING_GUIDE.md`.

## Design
- Premium, cinematic, minimalist dark UI with glass panels, warm copper/orange accents with optional cool theme variants, real non-AI photographic wallpapers, and careful typography.
- Respect `prefers-reduced-motion` and keyboard navigation.
- Keep the UI uncluttered and responsive; a low-resource/lightweight mode for small-RAM (`512 MiB`–`1 GiB`) machines.

## Engineering
- Inspect the repository and current implementation before modifying it.
- Keep app code modular, readable, and maintainable. Avoid unnecessary dependencies.
- Make interactions genuinely functional within prototype limitations; never label simulated behavior as real.
- No arbitrary shell execution in the browser terminal. Never use eval(), Function(), or dynamic code execution to interpret user input.
- Validate URLs before opening external pages; prefer HTTPS and use safe window.open options.
- Store only appropriate user preferences locally and provide clear reset/erase actions.
- Avoid collecting personal data. Explain any external resource usage.
- Preserve existing work. Avoid destructive rewrites unless necessary and explain why.
- Add tests or manual verification steps for meaningful changes. Run available checks and report what was and was not tested.
- Boot speed is an acceptance criterion: keep per-boot cost bounded (light autostart, no blocking work in `autostart`/Plymouth, bounded first-run setup).

## Current next tasks
1. Physical bare-metal qualification for all 6 editions (Wi-Fi, Bluetooth, audio/SOF, GPU acceleration, touchpads, suspend/resume, NVMe) — gates `Stable` (see `docs/HARDWARE_TESTING_GUIDE.md`).
2. Complete interactive Ubiquity GUI install + 3-reboot persistence verification on spare hardware (QEMU coverage exists but GUI click-through is untested).
3. Maintain per-edition CI green (`iso-and-qemu-validation.yml`) and the `v0.3.0-beta.1` release discipline (`release-isos.yml`); keep docs, READMEs, and `hw-compatibility-db.json` in sync with results.

## Report format
After work, provide: summary, changed files, tests/checks run, known limitations, and suggested next task. Commit only focused, descriptive changes.
