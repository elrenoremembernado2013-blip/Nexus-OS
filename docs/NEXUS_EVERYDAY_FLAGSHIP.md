# NEXUS Everyday Flagship — Product and Engineering Blueprint

**Status:** Product architecture and implementation plan. Existing desktop prototype features are not automatically equivalent to native Linux desktop features. Each capability below is labelled by its implementation state.

## Product promise

NEXUS should feel like a complete, dependable everyday computer: easy to learn, fast to navigate, productive for school and work, customisable, secure, and usable on older hardware. It should have one coherent NEXUS identity across editions rather than presenting six unrelated desktops.

Use Windows 11 as a reference for familiar workflows (Start/search, taskbar, window snapping, notifications, settings and virtual desktops), FlowOS as a reference for adaptive resource tiers and integrated cross-platform ambitions, Linux Mint for a mature Linux foundation, and ChromeOS for simplicity. Do not copy proprietary artwork, branding, icons, source code or exact interface layouts. NEXUS owns its visual system, names, icons and interaction design.

## Hardware promise: one product, adaptive tiers

The 512 MiB goal applies to a deliberately scoped low-memory edition, not every application or the full Cinnamon experience. Installed RAM is not the same as memory available to applications; kernel reservations and system services consume some of it. ZRAM and disk swap are not physical RAM and must be reported separately.

| Installed RAM | Desktop foundation | Everyday scope |
|---|---|---|
| 512 MiB | Openbox minimal session; compare minimal LXQt | File management, launcher, settings essentials, terminal, calculator, notes, lightweight local tools. No promise of modern multi-tab browsing or heavyweight runtimes. |
| 768 MiB–1 GiB | Openbox / LXQt | Lightweight desktop, limited background services, optional lightweight browser subject to measurement. |
| 2 GiB | Xfce / LXQt | General desktop, documents and modest browsing with constrained multitasking. |
| 4 GiB | Cinnamon or Xfce | Full everyday experience, broader app catalogue and normal multitasking. |
| 8–16 GiB+ | Cinnamon | Development, larger creative projects and gaming where CPU/GPU/storage support them. |

Edition choice must also consider CPU architecture, graphics driver, storage capacity, firmware and app-specific requirements. A 512 MiB x86_64 machine must not be assigned a heavier desktop merely because its CPU is fast.

### 512 MiB acceptance gate

- Boot and reach a usable graphical session at 512 MiB in a reproducible QEMU test.
- Target at least 128 MiB `MemAvailable` after five minutes idle; report actual results, do not hide failures.
- No new OOM kills during the idle test or a bounded 96 MiB pressure test.
- Measure live and installed boots separately; test app launch, app close and repeated boots.
- Record `MemAvailable`, physical RAM, swap, ZRAM, process RSS, kernel, edition, architecture and VM configuration.
- Keep firewall, package signature verification, security updates, PolicyKit, D-Bus and network services needed by the selected configuration enabled.
- No heavy blur, desktop compositing, indexing, automatic cloud sync, AI services or heavyweight Store process in the 512 MiB session.
- Do not claim that a browser, office suite, Steam, Wine, Android container, Blender or modern game is suitable for 512 MiB without per-app evidence.

Existing historical measurements in the repository show low idle figures for Openbox and LXQt at 512 MiB. They are baselines to reproduce, not proof that this new flagship profile passes its acceptance gate. The new pull-request QEMU matrix was cancelled before the ISO test stages; it did not produce new 512 MiB qualification evidence.

A dedicated manual GitHub Actions workflow now builds the Lite ISO, boots it in QEMU with exactly 512 MiB, runs the graphical guest checks with a 300-second idle window, and uploads the evidence. The follow-up acceptance checker requires a real five-minute idle sample, at least 128 MiB of physical `MemAvailable`, zero OOM kills across the recorded stages, and a passing bounded ZRAM pressure test. Swap and ZRAM remain separate measurements and cannot be counted toward the 128 MiB physical-memory target.

Run **Actions → NEXUS Lite 512 MiB QEMU qualification → Run workflow** on the branch containing the workflow. The workflow is intentionally manual because a full ISO build and QEMU run are resource-intensive. A green result is QEMU qualification evidence for this build, not a substitute for testing on physical 512 MiB hardware.

## Everyday experience: feature map

The desktop should expose a consistent set of system-level experiences. The browser prototype already contains several of these interactions; native Linux integration must be tested separately.

| Capability | Expected behaviour | Current evidence/state |
|---|---|---|
| Start / app launcher | Search apps, pin favourites, browse categories, launch apps | Browser prototype has launcher and search |
| Taskbar / dock | Pinned apps, running indicators, restore/minimise | Browser prototype has dock indicators |
| Window management | Drag, resize, maximise, minimise, close, left/right snap | Browser prototype has window manager and snap shortcuts |
| Snap layouts | Left/right now; add balanced grids and saved groups later | Prototype supports left/right snap; multi-layout groups are planned |
| Notifications | One notification centre, clear and manage notifications | Browser prototype has local notification centre |
| Quick Settings | Network, Bluetooth, sound, brightness, battery and focus controls | Preview controls exist; device controls require native services |
| Settings | Display, sound, network, Bluetooth, power, accounts, privacy, updates | Settings shell exists; each device setting needs its native service |
| File manager | Tabs, search, favourites, recent files, safe file operations | Files app exists; verify native filesystem integration |
| Search | Apps, settings and local files; web results are optional and privacy-controlled | Launcher search exists; system-wide index/search is planned |
| Virtual desktops | Separate workspaces for school, personal, creative tasks | Planned; do not label as implemented |
| Task Manager | Process list, CPU/RAM, startup apps, safe process controls | System Monitor exists; native telemetry required |
| Screenshot / capture | Region/window/full-screen capture, annotation, save | Planned native app; use platform capture APIs |
| Software centre | Search, install, update, uninstall, permissions, source and architecture details | Store UI and native package bridge exist; verify on each edition |
| Backup and recovery | Simple user-data backup, restore point/recovery guidance | Existing recovery tooling; user-facing backup workflow planned |
| Accessibility | Keyboard navigation, screen reader semantics, scaling, contrast, reduced motion | Partial prototype support; formal audit required |
| Privacy and security | Firewall, signed updates, app permissions, encryption status, transparent telemetry | Native security tools exist; user-facing end-to-end validation required |

### Interaction rules

- Keyboard-first and touchpad-friendly; predictable shortcuts; clear focus indicators.
- Search should work even if optional online services are disabled.
- Every unavailable native control must explain why it is unavailable instead of pretending to change the real machine.
- Do not use fake performance meters or invented hardware data.
- Keep user data local by default; cloud sync and analytics are opt-in and explain what leaves the device.
- Offer a clear safe update and recovery path before adding experimental cross-platform runtimes.
- Use one coherent design language: NEXUS glass surfaces on capable hardware, reduced transparency and static surfaces on constrained hardware.

## NEXUS core application suite

The everyday system should ship with a small, reliable first-party set:

1. **NEXUS Files** — file browsing, tabs, search, favourites, removable storage and safe file operations.
2. **NEXUS Browser** — a maintained browser selected for the architecture; browser availability and minimum RAM must be labelled honestly.
3. **NEXUS Notes** — fast local notes with export and optional sync.
4. **NEXUS Calendar** — local calendar first, optional account integration.
5. **NEXUS Calculator** — lightweight desktop utility.
6. **NEXUS Settings** — device settings and personalisation.
7. **NEXUS Control Centre** — network, audio, brightness, power, notifications and focus.
8. **NEXUS System Monitor** — actual CPU, memory, storage, processes, battery and temperature data when sensors/services exist.
9. **NEXUS Store** — trusted package sources, clear provenance, architecture and RAM checks, update/uninstall controls.
10. **NEXUS Hardware Centre** — hardware inventory, drivers and compatibility guidance.
11. **NEXUS Compatibility Centre** — evidence-based Linux, Windows and Android runtime compatibility; unknown means unverified.
12. **NEXUS Quantum** — optional learning/research workspace, never a mandatory background service and never part of the 512 MiB baseline.

On 512 MiB, keep the default installation to the shell and truly lightweight local tools. Offer larger apps as optional installs with clear hardware warnings. A web app or catalogue entry is not proof of a native application.

## Architecture

- **Linux base:** retain the existing per-architecture Mint/Debian foundations until a tested migration is justified.
- **Native desktop:** desktop environment/window manager, systemd services, portals, PolicyKit and device services own real system state.
- **NEXUS Shell:** launcher, taskbar/dock, window UX, notifications, quick settings, search and accessibility.
- **NEXUS services:** narrow, typed interfaces for hardware, packages, telemetry, power, network, sound and privacy/security. Enforce authorization and validate inputs.
- **Application layer:** first-party apps and third-party packages. Each app declares architecture, package source, runtime, minimum/recommended RAM, disk, graphics/API requirements, evidence and known limitations.
- **Adaptive policy:** hardware profile chooses a suitable session and optional service set. It may reduce effects and defer optional tasks, but it must not disable security controls or misrepresent the device.
- **Cross-platform runtimes:** Wine/Proton/Android containers are optional capability-gated layers, not a promise that every Windows, Android or Apple app works.

## Delivery sequence

### Phase A — Trust and 512 MiB foundation
- Reproduce the existing Openbox and LXQt RAM baselines with the current toolchain.
- Add a dedicated 512 MiB QEMU gate to the ISO pipeline; capture logs and memory metrics.
- Confirm installed-session and pressure-test results, then select the default 512 MiB desktop.
- Ensure security services and package verification stay enabled.

### Phase B — Everyday shell
- Finish the launcher, taskbar, notifications, quick settings and system search.
- Add virtual desktops, snap layout presets and restoreable snap groups.
- Ensure all controls connect to native services or are clearly marked unavailable.
- Test keyboard, touchpad, display scaling and accessibility.

### Phase C — Core apps and Store
- Finish Files, Browser, Notes, Calendar, Calculator, Settings and System Monitor.
- Add trustworthy app metadata and pre-install compatibility checks.
- Add safe update, rollback/recovery and backup UX.
- Run app-level tests on each architecture and memory tier.

### Phase D — Ecosystem and polish
- Add optional Wine/Proton and Android support only after platform-specific qualification.
- Add per-user profiles such as Everyday, School, Creator and Gaming; these tune UI and services, not magically improve hardware.
- Add optional sync, widgets and AI features with privacy controls and no low-memory background footprint.
- Run physical hardware qualification for Wi-Fi, Bluetooth, audio, GPU acceleration, suspend/resume, battery and touchpad.

## Release gates

A feature is **implemented** only when its code exists; **integrated** only when connected to its real native service; **tested** only when reproducible test evidence exists; and **qualified** only when tested on the declared hardware/architecture tier. Keep these labels separate in the Store, docs and release notes.

The flagship cannot be called a finished everyday replacement until the native desktop, essential device services, update/recovery flow, core apps, accessibility and security gates have passed. The browser prototype is a design and interaction testbed, not the operating system itself.
