# NEXUS OS v0.3.0 Bare-Metal Sign-Off Worksheet (Fill-In)

> **Current status: `NOT TESTED` on physical hardware.** This worksheet starts blank by design — it is the tracking artifact for the **Remaining Gates Before `Stable`** listed in [`RELEASE_DASHBOARD.md`](RELEASE_DASHBOARD.md). Ticking boxes here does not change release status until the dashboard is updated with reviewed results.
>
> **Procedures & tools:** see [`HARDWARE_TESTING_GUIDE.md`](HARDWARE_TESTING_GUIDE.md) for full Stage A/B, browser-qualification, and installer walkthrough documentation. Make **one copy of this worksheet per physical test machine**.

## ⚡ Recommended: one-command session

On the **physical machine** — booted from a NEXUS USB or installed system — open a terminal **inside the graphical session** (the browser step needs a display) and run:

```bash
git clone https://github.com/elrenoremembernado2013-blip/Nexus-OS.git
cd Nexus-OS
bash linux/hardware/nexus-bare-metal-session.sh --edition <your-edition>
# optional, spare hardware only: --include-suspend
```

The wrapper ([`nexus-bare-metal-session.sh`](../linux/hardware/nexus-bare-metal-session.sh)) runs Stage A → Stage B `all-safe` → physical-GPU browser qualification in order. It **refuses VMs by default**, requires a fresh Stage A summary that explicitly says `VM=False` before treating a machine as physical, and refuses to reuse a non-empty output directory. It writes exports plus a compact `SESSION-REPORT.md` to `~/nexus-bare-metal-session-<timestamp>/`. The shareable summary omits the machine hostname and does not embed raw JSON as a fallback; the separate JSON exports still require the privacy review in [`HARDWARE_TESTING_GUIDE.md`](HARDWARE_TESTING_GUIDE.md) before sharing. Share only reviewed material. The individual tools also ship on the ISOs — the manual per-test commands are in [`HARDWARE_TESTING_GUIDE.md`](HARDWARE_TESTING_GUIDE.md).

## 0. Test machine inventory

| Field | Value |
|---|---|
| Manufacturer / model | |
| CPU (vendor / model) | |
| GPU(s) (integrated + discrete) | |
| Wi-Fi / Bluetooth chip | |
| Audio codec (SOF capable?) | |
| Storage (NVMe / eMMC / SATA) | |
| Firmware (UEFI / Legacy BIOS, Secure Boot state) | |
| NEXUS OS edition(s) tested | |
| Tester | |
| Test date range | |

## Gate 1 — Stage A: read-only preflight (every machine)

- [ ] Live NEXUS OS USB booted (record edition: `____________`, write-protected where possible)
- [ ] `nexus-hw-qualify --stage a --export ~/nexus-hw-report` completed with `privacy_audit` clean
- [ ] Report classifies the machine as `bare_metal_or_host` (not `virtual_machine`)
- [ ] `~/nexus-hw-report` archived (path / attachment: `____________`)

## Gate 1 — Stage B: authorized component tests (per machine, as hardware allows)

Preview any test first with `--dry-run`; each requires `--confirm-test <name>`.

- [ ] `nexus-hw-qualify --run-test gpu --confirm-test gpu` — hardware driver bound (not llvmpipe)
- [ ] `nexus-hw-qualify --run-test wifi --confirm-test wifi` — scan + connect
- [ ] `nexus-hw-qualify --run-test bluetooth --confirm-test bluetooth` — scan + pair
- [ ] `nexus-hw-qualify --run-test audio-output --confirm-test audio-output` — playback
- [ ] `nexus-hw-qualify --run-test microphone --confirm-test microphone` — capture path (no recording made)
- [ ] `nexus-hw-qualify --run-test touchpad --confirm-test touchpad`
- [ ] `nexus-hw-qualify --run-test usb --confirm-test usb`
- [ ] `nexus-hw-qualify --run-test battery --confirm-test battery` (skip if desktop without battery)
- [ ] `nexus-hw-qualify --run-test suspend --confirm-test suspend` — **spare hardware only**, never in a VM; verify resume restores session
- [ ] Failed systemd unit count: `____` (target 0) · missing-firmware warnings: `____________`

## Gate 1 — Special platforms (tick when covered or genuinely not applicable)

- [ ] **32-bit IA32 UEFI** Bay Trail class device boots `BOOTIA32.EFI` (`lite-i386`) — `n/a` if no such device: [ ]
- [ ] **Physical ARM64 UEFI** boot (`lite-arm64`, e.g. Raspberry Pi class) — `n/a`: [ ]
- [ ] **Physical OEM UEFI Secure Boot** (shim + grub chain, `sbverify`) — `n/a`: [ ]
- [ ] **Legacy BIOS / MBR** physical boot (`nexus-disk-install.sh --boot-mode bios`) — `n/a`: [ ]

## Gate 2 — Physical-GPU browser qualification (per edition)

On the physical machine, per edition (install optional `falkon` and/or `firefox` / `firefox-esr` first):

```bash
nexus-browser-qualify --dry-run
nexus-browser-qualify --edition <edition> --browsers falkon,firefox --confirm --out ~/nexus-hw-report/browser-gpu.json
```

| Edition | `acceleration_mode` = `hardware_gpu` | WebGL2 probe | Video codecs (H.264/VP9/AV1) | Result |
|---|---|---|---|---|
| `cinnamon` | [ ] | [ ] | [ ] | [ ] pass / [ ] n/a |
| `xfce` | [ ] | [ ] | [ ] | [ ] pass / [ ] n/a |
| `lite-lxqt` | [ ] | [ ] | [ ] | [ ] pass / [ ] n/a |
| `lite` | [ ] | [ ] | [ ] | [ ] pass / [ ] n/a |
| `lite-i386` | [ ] | [ ] | [ ] | [ ] pass / [ ] n/a |
| `lite-arm64` | [ ] | [ ] | [ ] | [ ] pass / [ ] n/a |

## Gate 2 — Interactive Ubiquity GUI install walkthrough (spare disks only)

- [ ] `nexus-install-preflight --summary` reviewed in live session (≥ 1024 MiB RAM; `nexus-lite-install` CLI for 512–768 MiB Openbox Lite)
- [ ] `nexus-installer-launcher --launch` — full interactive wizard completes
- [ ] "Something else" manual partition table displays correctly
- [ ] EFI system partition selection works; dual-boot `os-prober` entry detected (when applicable)
- [ ] Interactive LUKS+LVM passphrase entry (`partman-auto-crypto`) completes
- [ ] Reboot into installed system succeeds after live media removal
- [ ] `nexus-recovery --diagnose` runs clean from live session (read-only backups first, per [`RECOVERY_AND_BOOT.md`](RECOVERY_AND_BOOT.md))
- [ ] Non-UEFI physical BIOS install boot verified (or `n/a`): [ ]

## Gate 3 — Signed release checksums (repo-side)

- [x] Signing implemented in `.github/workflows/release-isos.yml` (GPG sign + verify step, attaches `SHA256SUMS.asc`)
- [x] Public key committed: [`RELEASE_SIGNING_KEY.asc`](../RELEASE_SIGNING_KEY.asc) — fingerprint `8D457ABECF1694EB29A495D9DEAB18D151222D96`
- [x] `NEXUS_RELEASE_GPG_PRIVATE_KEY`, `NEXUS_RELEASE_GPG_KEY_ID`, `NEXUS_RELEASE_GPG_PASSPHRASE` secrets configured in repository settings (verified by precheck run [`49801440077`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49801440077): import → fingerprint match → sign → verify all green)
- [x] First signed release published — [`v0.3.0-beta.2`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases/tag/v0.3.0-beta.2) (run [`49801627603`](https://github.com/elrenoremembernado2013-blip/Nexus-OS/actions/runs/49801627603)): `SHA256SUMS.asc` + `RELEASE_SIGNING_KEY.asc` attached, notes show the signed line

## Sign-off

| Date | Tester | Machine | Worksheet complete? | Notes |
|---|---|---|---|---|
| | | | [ ] yes | |

**When Gates 1–3 are complete:** update the **Stable Release Decision** in [`RELEASE_DASHBOARD.md`](RELEASE_DASHBOARD.md) with the reviewed results (hardware findings should also be contributed back to `linux/hardware/hw-compatibility-db.json` per [`HARDWARE_TESTING_GUIDE.md`](HARDWARE_TESTING_GUIDE.md) §4). Until then, every unchecked box keeps the release stage at **Beta (Virtual Only)**.
