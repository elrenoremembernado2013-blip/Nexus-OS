# NEXUS OS Documentation Index

Every page here is validated by `scripts/check-docs.py` (part of `npm test`):
relative links, `#anchors`, and heading uniqueness are checked on each run.

## Start here

| Guide | What it covers |
|---|---|
| [README](../README.md) | Edition specs, Quick Start (download → verify → flash → boot), build & test commands |
| [Easy Download & USB Flash Guide](DOWNLOAD_AND_USB_FLASH_GUIDE.md) | Step-by-step edition picking, download, checksums, USB flashing, boot-menu keys, troubleshooting |
| [Standard vs. Lite Editions](STANDARD_VS_LITE_EDITIONS.md) | Which of the 6 editions fits which machine, with qualification status |
| [Hardware Compatibility Matrix](HARDWARE_COMPATIBILITY.md) | Supported / unsupported computer classes, firmware paths, component classifications |
| [Hardware Testing Guide](HARDWARE_TESTING_GUIDE.md) | Bare-metal qualification programme (Stage A/B), contribution flow — currently `NOT TESTED` |
| [Bare-Metal Sign-Off Worksheet](BARE_METAL_SIGNOFF.md) | Fill-in checklist for the three `Stable` gates: Stage A/B hardware, GPU browser + Ubiquity walkthrough, signed checksums |

## Build, test & release

| Guide | What it covers |
|---|---|
| [ISO Build Guide](ISO_BUILD.md) | Build prerequisites, unified `build-nexus-iso.sh` flow, QEMU validation, release automation |
| [Release Engineering](RELEASE_ENGINEERING.md) | Release stages, checksums/manifests, GPG signing, release checklist |
| [Release Readiness Dashboard](RELEASE_DASHBOARD.md) | **Current status:** per-edition maturity matrix, CI evidence, `Stable` gates |
| [Release Readiness Report](RELEASE_READINESS_REPORT.md) | Feature matrix snapshot with dated Phase-18 provenance |
| [Phase 23 Bootable ISO Validation](PHASE_23_BOOTABLE_ISO_VALIDATION.md) | Build/validation methodology, edition specs, acceptance criteria |
| [Six-Edition ISO Qualification](FOUR_EDITION_ISO_QUALIFICATION.md) | CI provenance and build/boot/install/security matrices per edition |

## Architecture & features

| Guide | What it covers |
|---|---|
| [Platform Architecture](PLATFORM_ARCHITECTURE.md) | Phase-1 decision record (clearly marked historical; live status is in the Dashboard) |
| [Linux Foundation](LINUX_FOUNDATION.md) / [Setup](LINUX_FOUNDATION_SETUP.md) | Phase-1 baseline records for the Mint Xfce starting point (historical) |
| [Installer Architecture](INSTALLER_ARCHITECTURE.md) | Preflight, Ubiquity GUI tiers, `nexus-disk-install` modes, LUKS2, dual-boot |
| [Recovery & Boot](RECOVERY_AND_BOOT.md) | Read-only diagnosis, GRUB/UEFI repair, fsck, LUKS2 recovery, dual-boot notes |
| [NEXUS Lite](NEXUS_LITE.md) | Lite Openbox vs LXQt evaluation, RAM matrices, browser benchmarks |
| [Adaptive Flagship & 512 MiB Compatibility](NEXUS_FLAGSHIP_512MB_COMPATIBILITY_MILESTONE.md) | Unified flagship identity, low-memory budgets, application compatibility contract and qualification plan |
| [NEXUS Everyday Flagship](NEXUS_EVERYDAY_FLAGSHIP.md) | Windows-inspired everyday workflows, FlowOS-inspired adaptive tiers, core apps, native integration and release gates |
| [Cross-Platform Compatibility](CROSS_PLATFORM_COMPATIBILITY.md) | Linux/Windows/Android/Apple ecosystem support and honest limits |
| [Native Ecosystem](NATIVE_ECOSYSTEM.md) | Native vs. local vs. browser-preview app classification, bridge security |
| [Native Terminal](NATIVE_TERMINAL.md) | Bash PTY architecture, implemented contract, validation status |
| [NEXUS Store](NEXUS_STORE.md) | Store UI + APT/Flatpak backend contract, prototype boundaries |
| [Cinnamon Desktop](CINNAMON_DESKTOP.md) | Five NEXUS themes, gsettings integration, wallpapers manifest |
| [Personalisation & Themes](PERSONALISATION_AND_THEMES.md) | Themes, photographic wallpapers, dock/effects/profiles, persistence |
| [Gaming & Proton](GAMING_AND_PROTON.md) | Steam/Proton/controller support, Gaming Mode, honesty rules |
| [Security & Privacy](SECURITY_AND_PRIVACY.md) | Audit tooling, secret hygiene, bridge auth, verified vs. untested |
| [Performance & Optimisation](PERFORMANCE_AND_OPTIMISATION.md) | Telemetry deltas, Performance Centre, low-resource mode, cleanup CLI |
| [Preinstalled Apps](PREINSTALLED_APPS.md) | Browser-prototype app milestone and capability boundaries |
| [MADOO Chromebook Qualification](MADOO_CHROMEBOOK_QUALIFICATION.md) | HP Chromebook x360 14b live-media qualification plan (not yet qualified) |

## Phase records (historical)

Dated records of specific development phases — kept for provenance; their
status claims reflect their date, not necessarily today.

- [Phase 24: Reliability & Beta Readiness](PHASE_24_RELIABILITY_AND_BETA_READINESS.md)
- [Phase 24.1: ISO Pipeline Repair](PHASE_24_1_ISO_PIPELINE_REPAIR.md)
- [Phase 25: Notification Centre](PHASE_25_NOTIFICATION_CENTRE.md)
- [Independent ISO & Installer Reliability Audit](INDEPENDENT_ISO_INSTALL_RELIABILITY_AUDIT.md)
- [superpowers/](superpowers/) — implementation plans and design specs
