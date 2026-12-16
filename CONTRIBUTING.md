# Contributing to NEXUS OS

Thanks for helping improve NEXUS OS. This repository ships **6 bootable live
ISO editions** (`cinnamon`, `xfce`, `lite-lxqt`, `lite` on Linux Mint 22.3
`x86_64`; `lite-i386`, `lite-arm64` on Debian 12) **plus a separate
browser-based desktop prototype** (`index.html` + `apps/*`). Keep those two
clearly distinguished in everything you write or build.

## Ground rules

- **Never fabricate test results.** Use `PASS` / `FAIL` / `BLOCKED` /
  `NOT TESTED` honestly. Bare-metal physical hardware is **`NOT TESTED`**
  until `nexus-hw-qualify` submissions say otherwise — QEMU results are never
  presented as physical proof.
- **Cite CI runs correctly.** When referencing workflow runs, pair build and
  publish runs accurately (see `docs/RELEASE_DASHBOARD.md` for the current
  citation chain) and never describe a failed publish as successful.
- **The prototype is not the OS.** Browser-prototype changes must not claim
  native Linux capability, and native changes must not be described as
  prototype features.
- **No `eval()` / `Function()`** or dynamic code execution in prototype code,
  and no fake telemetry, shell access, or OS-level controls in the browser.

## Development setup

Requirements: `bash`, `python3`, `node`/`npm` (no extra npm dependencies).

```sh
npm run dev        # serve the browser prototype at http://localhost:4173
```

## Checks to run before pushing

```sh
npm test           # = bash scripts/check-foundation.sh — the full gate:
                   #   bash -n on all foundation scripts, ShellCheck when
                   #   installed, JSON/theme validation, bridge + launcher +
                   #   prototype test suites, and scripts/check-docs.py
                   #   (markdown links, anchors, duplicate headings)

bash linux/test/test-installer-safety.sh
bash linux/security/nexus-security-audit.sh --repo-only --repo . --strict
```

`npm test` must exit 0. If `shellcheck` or `desktop-file-validate` are not
installed locally, those steps are skipped (CI installs them) — do not claim
you ran them.

## Documentation

- All `*.md` files are validated by `scripts/check-docs.py`: relative links
  must resolve, `#anchors` must match GitHub heading slugs, and headings must
  be unique per file. External links are not fetched.
- Update the docs that describe what you changed — especially
  `docs/RELEASE_DASHBOARD.md`, `README.md`, and the relevant feature doc under
  `docs/`. Status claims need evidence (a CI run ID, a script output, or a
  `NOT TESTED` marker).
- Start from `docs/README.md` for the documentation index.

## Pull requests

- Work on a branch; open a PR against `main`. Keep commits focused and
  descriptive.
- In the PR description, list: what changed, checks run with their results,
  known limitations, and anything deliberately left `NOT TESTED`.
- Hardware-affecting or installer-affecting changes should note whether they
  were exercised in QEMU (`scripts/launch-qemu.sh`,
  `linux/test/run-qemu-validation.sh`) and never claim bare-metal verification.

## Testing on real hardware

Follow `docs/HARDWARE_TESTING_GUIDE.md`: use spare, backed-up machines only.
Stage A (`nexus-hw-qualify --stage a --export ~/nexus-hw-report`) is read-only
and safe to run anywhere; Stage B tests require explicit `--confirm-test`.
Bare-metal results are what gate the `Stable` release.
