# NEXUS Flagship 512 MiB & Application Compatibility Milestone

**Status:** Design baseline — implementation and new qualification are pending.  
**Working branch:** `feat/flagship-512mb-compatibility`  
**Base commit:** `31969ddc40c35f21dbbba7f9941810faae7e8b36`

## 1. Product decision

NEXUS Flagship is one product identity and user experience across hardware tiers, not a requirement to run the Cinnamon desktop on every machine.

The flagship experience must scale down without pretending that heavyweight workloads fit into tiny memory budgets:

- **512 MiB tier:** minimal Openbox/LXQt-class session, NEXUS launcher, settings, file manager, lightweight text tools, hardware/compatibility centre, and essential system services.
- **1 GiB tier:** lightweight desktop with a carefully selected set of optional applications.
- **2 GiB tier:** Xfce-class desktop and broader application selection.
- **4 GiB+ tier:** full Cinnamon desktop and broad desktop software ecosystem.
- **8–16 GiB+ tier:** creator/developer workloads; application-specific GPU, CPU and storage requirements still apply.

The same NEXUS visual language, app identities, settings model, Store catalogue and compatibility explanations should be shared across tiers. The 512 MiB edition is not expected to run Blender, Steam, Android containers, Wine workloads or modern multi-tab browsing comfortably.

## 2. 512 MiB acceptance budget

A 512 MiB system has less usable memory than the installed capacity after kernel and device reservations. Therefore acceptance is based on measured `MemAvailable`, not a marketing label or compressed swap size.

Initial targets for the installed x86_64 low-memory profile:

| Scenario | Initial acceptance target |
|---|---:|
| Five-minute idle after login | `MemAvailable >= 128 MiB` |
| Five-minute idle | `OOM kill delta = 0` |
| Core NEXUS shell + one lightweight utility | no OOM; report available RAM and swap |
| Bounded 96 MiB pressure test | completes; no new OOM kills |
| ZRAM | enabled and measured separately from physical RAM |
| Essential security/network services | remain enabled |

The existing project reports approximately 228 MiB live idle for Openbox and 256 MiB live idle for LXQt at 512 MiB, plus approximately 273 MiB installed idle for LXQt. These are historical QEMU measurements to reproduce, not a guarantee for physical computers. Every new result must include edition, architecture, QEMU/physical environment, RAM tier, live/installed state, probe stage, `MemAvailable`, swap, ZRAM, process RSS and OOM-kill delta.

Do not count ZRAM or disk swap as physical RAM. Do not disable UFW, unattended security updates, PolicyKit, NetworkManager, D-Bus, or other essential services to achieve a target. Optional services and applications may be deferred or omitted when their function is not required by the low-memory profile.

## 3. Adaptive desktop rules

- Keep the 512 MiB session free of Cinnamon/Muffin, desktop compositing, indexing daemons, heavy background sync, heavyweight app stores and preinstalled browsers.
- Prefer Openbox with a minimal panel and lightweight file manager; compare the existing Openbox and LXQt profiles using identical boot and idle measurement stages.
- Start only the NEXUS shell components required for login, launcher, settings, app launching and accessibility.
- Load nonessential UI modules on demand; close/unmount app windows cleanly and avoid keeping duplicate app instances in memory.
- Use reduced-motion and low-effects defaults on constrained systems. Allow visual polish through efficient SVG assets, CSS tokens and restrained effects rather than persistent blur/compositing.
- Make the desktop select a profile using detected physical RAM and architecture. The user may choose a lighter profile, but the system must not silently enable a heavier profile than the detected hardware can support.
- Browser, Wine, Steam, Waydroid, Flatpak and developer toolchains are optional, capability-gated additions. A package being available in APT does not mean it is appropriate for 512 MiB.

## 4. Application compatibility contract

The NEXUS Store and Compatibility Centre should use one shared, evidence-based application metadata model. Each application entry should expose:

- Stable application ID, name, category, description and publisher.
- Supported CPU architectures (`amd64`, `i386`, `arm64`).
- Supported NEXUS editions / desktop tiers.
- Minimum and recommended physical RAM in MiB.
- Minimum free storage in MiB, where known.
- GPU/API/driver requirements, where relevant.
- Package format and source (APT, Flatpak, AppImage, native package, web app, or compatibility runtime).
- Runtime/dependency requirements (for example Wine, Java, Vulkan, Waydroid).
- Install availability, evidence source, last verification and confidence.
- Explicit caveats and known unsupported features.

Compatibility must be a decision with an explanation, not a green badge based on a package name alone:

| Status | Meaning |
|---|---|
| **Native** | Correct architecture and native package/runtime are available; hardware requirements are met. |
| **Compatible with limits** | It can run, but documented features, performance or memory are constrained. |
| **Needs more resources** | The machine is below the known RAM, storage, CPU or GPU requirement. |
| **Compatibility layer** | Requires Wine, translation, emulation or a container; per-app testing is required. |
| **Unavailable** | Required architecture, package, runtime or platform capability is absent. |
| **Unknown / unverified** | Evidence is insufficient. Never display this as supported. |

Architecture and resource checks must happen before an install action is offered. A compatibility result is advisory; it must not claim that an app has been tested unless a reproducible test result exists. Existing safe file inspection must remain read-only and must never execute an inspected download.

## 5. Initial workload guidance

These are conservative planning bands, not benchmark guarantees. Replace them only with measured, versioned application evidence.

| Workload | 512 MiB | 1 GiB | 2 GiB | 4 GiB+ |
|---|---|---|---|---|
| NEXUS minimal desktop / launcher | Target | Yes | Yes | Yes |
| Lightweight local text tools | Target | Yes | Yes | Yes |
| Basic file management | Target | Yes | Yes | Yes |
| Modern multi-tab web browsing | Not a target | Limited | Possible | Recommended |
| LibreOffice | Not a target | Constrained | Possible | Recommended |
| GIMP | Not a target | Not recommended | Limited | Recommended |
| Python / Git | Small CLI tasks only | Yes, modest projects | Yes | Yes |
| Wine applications | Not a target | Not recommended | App-dependent | App-dependent |
| Steam / modern games | Not a target | Not a target | Highly limited | GPU/RAM-dependent |
| Blender | Not a target | Not a target | Small scenes only, constrained | 8–16 GiB+ preferred; GPU-dependent |
| Waydroid / Android container | Not a target | Not a target | Not recommended | Separate kernel/device requirements |

Do not publish universal minimums for applications whose requirements vary by version, project size or GPU. Use upstream application documentation and measured NEXUS tests.

## 6. Test and qualification plan

### Repository checks

Run on the working branch:

1. `npm test` (foundation, syntax, security wiring and registered checks).
2. `npm run check:prototype` (browser desktop behavior).
3. `bash linux/test/test-installer-safety.sh`.
4. `bash linux/security/nexus-security-audit.sh --repo-only --repo . --strict`.
5. ShellCheck and documentation-link checks used by CI.

Record exact command, commit SHA, environment, exit code and test totals. A passing static test is not a boot test.

### OS / QEMU checks

Use the repository's existing ISO/QEMU workflow and disposable virtual disks only:

- Build all six editions and verify ISO checksums/manifests.
- Boot the low-memory x86_64 profile at 512, 768 and 1024 MiB, then 2 and 4 GiB comparison tiers.
- Run graphical live and installed-disk tests; verify persistence and repeated ISO-free boots.
- Capture memory after login, five-minute idle, file manager, terminal, one lightweight app, app close and bounded memory pressure.
- Check ZRAM algorithm, capacity, compression, swap activity and OOM-kill deltas.
- Verify essential services remain active.
- Run the same tests for i386 and ARM64 in their own architecture-specific VMs; do not infer cross-architecture results from x86_64.
- Run application compatibility tests only for packages/runtimes present in the image and label untested apps Unknown.

### Physical qualification

QEMU results do not prove physical Wi-Fi, Bluetooth, audio, GPU acceleration, suspend/resume, battery, touchpad, Secure Boot or storage behavior. Physical tests remain a separate, explicitly recorded gate. Do not install to a user's everyday computer as part of automated tests.

## 7. Definition of done

- One NEXUS flagship identity and consistent Store/Compatibility Centre across editions.
- A reproducible 512 MiB profile meets the idle and bounded-pressure acceptance criteria in QEMU without disabling essential security/network services.
- The 512 MiB profile remains usable for its explicitly scoped lightweight tasks; heavyweight apps are accurately marked as needing more resources or unavailable.
- The Store checks architecture, memory, storage, GPU and runtime requirements before offering installation.
- All existing repository checks and the relevant six-edition QEMU CI matrix pass.
- Docs and release notes distinguish QEMU validation from physical qualification and report exact measurements.

## 8. Existing repository assets to reuse

- `apps/hardware-centre.js` — live hardware inventory and edition recommendation.
- `apps/software-centre.js` + `apps/store-catalog.js` — Store catalogue and native package integration.
- `apps/native-services.js` — capability-based frontend/native boundary.
- `linux/mint/nexus-compat-cli.sh` — safe compatibility inspection and explicit runtime operations.
- `linux/lite/memory-audit.sh`, `linux/test/guest-mem-probe.sh`, `linux/test/test-zram-pressure.sh` — memory evidence.
- `linux/test/run-qemu-validation.sh` and `.github/workflows/iso-and-qemu-validation.yml` — virtual OS qualification.

**Important:** This document is a design/acceptance baseline. It does not claim that the new adaptive flagship or compatibility metadata engine has been implemented or that new tests have passed.
