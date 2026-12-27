#!/usr/bin/env bash
# nexus-bare-metal-session.sh — one-command bare-metal qualification session.
#
# Runs the Gate 1 / Gate 2 toolchain in order on a PHYSICAL NEXUS OS machine
# and collects everything into one folder with a compact SESSION-REPORT.md
# that can be pasted back for worksheet sign-off:
#
#   1. Stage A  read-only preflight   (nexus-hw-qualify --stage a)
#   2. Stage B  all-safe component set (nexus-hw-qualify --run-test all-safe)
#   3. suspend (ONLY with --include-suspend; spare hardware only)
#   4. Physical-GPU browser qual      (nexus-browser-qualify)
#
# Refuses to run inside a virtual machine unless --allow-virtual is given:
# Gate 1 is explicitly about physical hardware, and VM results do not qualify.
#
# Usage:
#   bash nexus-bare-metal-session.sh [--edition NAME] [--browsers LIST]
#        [--include-suspend] [--out DIR] [--allow-virtual] [--dry-run]
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EDITION=""
BROWSERS=""
INCLUDE_SUSPEND=false
ALLOW_VIRTUAL=false
DRY_RUN=false
OUT_DIR=""

usage() {
  cat <<'USAGE'
Usage: bash nexus-bare-metal-session.sh [OPTIONS]

Options:
  --edition NAME      Browser-qualify edition (auto, cinnamon, xfce, lite,
                      lite-lxqt, lite-i386, lite-arm64; default: auto)
  --browsers LIST     Comma-separated browsers (default: falkon,firefox)
  --include-suspend   Also run the Stage B suspend/resume test
                      (SPARE HARDWARE ONLY — never a daily driver)
  --out DIR           Output folder (default: ~/nexus-bare-metal-session-<ts>)
  --allow-virtual     Practice mode: run inside a VM (results DO NOT qualify)
  --dry-run           Print the command plan and exit without running
  -h, --help          Show this help

After the session, share SESSION-REPORT.md from the output folder to have
docs/BARE_METAL_SIGNOFF.md filled in from the results.
USAGE
}

while (($#)); do
  case "$1" in
    --edition) [[ $# -ge 2 ]] || { echo '--edition requires a value' >&2; exit 2; }; EDITION="$2"; shift 2 ;;
    --browsers) [[ $# -ge 2 ]] || { echo '--browsers requires a value' >&2; exit 2; }; BROWSERS="$2"; shift 2 ;;
    --include-suspend) INCLUDE_SUSPEND=true; shift ;;
    --allow-virtual) ALLOW_VIRTUAL=true; shift ;;
    --out) [[ $# -ge 2 ]] || { echo '--out requires a directory' >&2; exit 2; }; OUT_DIR="$2"; shift 2 ;;
    --dry-run) DRY_RUN=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

# Resolve tools: installed PATH first, then this repository checkout.
# Kept as arrays so multi-word forms (bash /path) exec correctly.
declare -a HQ_CMD BQ_CMD
if command -v nexus-hw-qualify >/dev/null 2>&1; then
  HQ_CMD=(nexus-hw-qualify)
elif [[ -x "$SCRIPT_DIR/nexus-hw-qualify.sh" ]]; then
  HQ_CMD=("$SCRIPT_DIR/nexus-hw-qualify.sh")
else
  echo "nexus-hw-qualify not found (install NEXUS OS tools or run from a repo checkout)" >&2; exit 1
fi
if command -v nexus-browser-qualify >/dev/null 2>&1; then
  BQ_CMD=(nexus-browser-qualify)
elif [[ -x "$SCRIPT_DIR/nexus-browser-qualify.sh" ]]; then
  BQ_CMD=("$SCRIPT_DIR/nexus-browser-qualify.sh")
else
  echo "nexus-browser-qualify not found (install NEXUS OS tools or run from a repo checkout)" >&2; exit 1
fi

[[ -n "$OUT_DIR" ]] || OUT_DIR="$HOME/nexus-bare-metal-session-$(date +%Y%m%d-%H%M%S)"
STAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

browser_args=(--confirm --out "$OUT_DIR/browser-gpu.json")
[[ -z "$EDITION" ]] || browser_args+=(--edition "$EDITION")
[[ -z "$BROWSERS" ]] || browser_args+=(--browsers "$BROWSERS")

echo "=== NEXUS bare-metal session plan ==="
echo "  1. Stage A preflight        -> ${HQ_CMD[*]} --stage a --export $OUT_DIR"
echo "  2. Stage B all-safe         -> ${HQ_CMD[*]} --run-test all-safe --confirm-test all-safe --export $OUT_DIR"
if $INCLUDE_SUSPEND; then
  echo "  3. Stage B suspend (spare!) -> ${HQ_CMD[*]} --run-test suspend --confirm-test suspend --export $OUT_DIR"
else
  echo "  3. suspend                  -> skipped (pass --include-suspend on spare hardware)"
fi
echo "  4. Browser GPU qualification-> ${BQ_CMD[*]} ${browser_args[*]}"
echo "  outputs: $OUT_DIR"

if $DRY_RUN; then
  echo "(dry-run: nothing executed)"
  exit 0
fi

# Never reuse a previous session directory: stale Stage A output must not
# be allowed to satisfy the physical-machine gate for a new run.
if [[ -e "$OUT_DIR" && ! -d "$OUT_DIR" ]]; then
  echo "output path exists and is not a directory: $OUT_DIR" >&2
  exit 2
fi
if [[ -d "$OUT_DIR" ]] && [[ -n "$(find "$OUT_DIR" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
  echo "output directory must be empty (refusing to reuse stale qualification results): $OUT_DIR" >&2
  exit 2
fi
mkdir -p "$OUT_DIR" || { echo "cannot create $OUT_DIR" >&2; exit 1; }
SUMMARY="$OUT_DIR/nexus-stage-a-summary.txt"
REPORT="$OUT_DIR/SESSION-REPORT.md"
declare -a STEP_LINES=()
FAILED=0

step() { # step <label> <cmd...>
  local label="$1"; shift
  echo "--- $label"
  if "$@"; then
    STEP_LINES+=("- [x] $label — PASS")
    return 0
  else
    local rc=$?
    STEP_LINES+=("- [ ] $label — **FAIL** (exit $rc)")
    FAILED=1
    return $rc
  fi
}

# 1. Stage A (required)
if ! step "Stage A read-only preflight" "${HQ_CMD[@]}" --stage a --export "$OUT_DIR"; then
  echo "Stage A failed; aborting session." >&2
  exit 1
fi

# Gate enforcement: fail closed unless a fresh Stage A report explicitly
# identifies the environment. Missing, empty, stale, or unrecognised data must
# never be treated as proof of physical hardware.
if [[ ! -s "$SUMMARY" ]]; then
  echo "REFUSED: Stage A did not produce a non-empty environment summary; no qualification tests were run." >&2
  echo "Gate 1 cannot pass without an explicit VM=False result." >&2
  exit 4
fi

VM_STATE="$(grep -Eo 'VM=(True|False)' "$SUMMARY" | head -n 1 || true)"
case "$VM_STATE" in
  VM=True)
    if ! $ALLOW_VIRTUAL; then
      {
        echo "REFUSED: this session ran inside a virtual machine (Stage A: VM=True)."
        echo "Gate 1 requires physical bare-metal hardware — VM results do not qualify."
        echo "Use --allow-virtual only for practice runs."
      } >&2
      exit 3
    fi
    STEP_LINES+=("- [ ] Stage A environment gate — VIRTUAL (practice mode; does NOT qualify)")
    ;;
  VM=False)
    STEP_LINES+=("- [x] Stage A environment gate — bare metal detected")
    ;;
  *)
    echo "REFUSED: Stage A environment summary did not contain a recognised VM=True/VM=False value." >&2
    echo "Gate 1 cannot pass when the environment classification is unknown." >&2
    exit 4
    ;;
esac

# 2. Stage B all-safe (required)
step "Stage B all-safe component tests" \
  "${HQ_CMD[@]}" --run-test all-safe --confirm-test all-safe --export "$OUT_DIR" || true

# 3. Optional suspend (explicit opt-in only; the tool itself re-checks)
if $INCLUDE_SUSPEND; then
  echo "--- Stage B suspend (SPARE HARDWARE ONLY)"
  step "Stage B suspend/resume (spare hardware)" \
    "${HQ_CMD[@]}" --run-test suspend --confirm-test suspend --export "$OUT_DIR" || true
fi

# 4. Physical-GPU browser qualification (required for Gate 2)
step "Physical-GPU browser qualification" "${BQ_CMD[@]}" "${browser_args[@]}" || true

# --- Compact report -------------------------------------------------------
{
  echo "# NEXUS bare-metal session report"
  echo
  echo "- UTC time: $STAMP"
  # Do not place the machine hostname in a report intended for sharing.
  # Hardware identification is captured separately in the reviewed local worksheet.
  echo "- kernel: $(uname -r 2>/dev/null || echo unknown)"
  echo "- session args: edition=${EDITION:-auto} browsers=${BROWSERS:-falkon,firefox} include_suspend=$INCLUDE_SUSPEND"
  echo
  echo "## Steps"
  printf '%s\n' "${STEP_LINES[@]}"
  echo
  echo "## Stage A summary"
  echo '```'
  if [[ -f "$SUMMARY" ]]; then cat "$SUMMARY"; else echo "(missing $SUMMARY)"; fi
  echo '```'
  echo
  echo "## Stage B results"
  echo '```'
  if compgen -G "$OUT_DIR/nexus-stage-b-*.json" >/dev/null; then
    for f in "$OUT_DIR"/nexus-stage-b-*.json; do
      echo "# $(basename "$f")"
      if command -v jq >/dev/null 2>&1; then
        jq -r '"environment: \\(.environment.label // "unknown") | privacy_audit: \\(.privacy_audit.passed // "unknown")",
               ((.tests_executed // .) | to_entries[] |
                 "\\(.key): \\(.value | if type == "object" then (.status // .check_result // "see local export") else tostring end)")' \\
          "$f" 2>/dev/null || echo "(summary unavailable; review the local JSON export before sharing)"
      else
        echo "(jq unavailable; raw JSON remains in the local export and is not embedded here)"
      fi
    done
  else
    echo "(no stage-b exports found)"
  fi
  echo '```'
  echo
  echo "## Browser GPU qualification"
  echo '```'
  if [[ -f "$OUT_DIR/browser-gpu.json" ]]; then
    if command -v jq >/dev/null 2>&1; then
      jq -c '{system_ram_mib, gpu_environment, browsers: [.browsers[] | {browser: (.browser // .name // "unknown"), startup_sec, webgl_probe}]}' \\
        "$OUT_DIR/browser-gpu.json" 2>/dev/null || echo "(summary unavailable; review the local JSON export before sharing)"
    else
      echo "(jq unavailable; raw JSON remains in the local export and is not embedded here)"
    fi
  else
    echo "(browser-gpu.json missing — browser step failed or not reached)"
  fi
  echo '```'
  echo
  echo "## Files"
  (cd "$OUT_DIR" && ls -1)
} > "$REPORT"

echo
echo "=== session finished: $OUT_DIR ==="
echo "report: $REPORT"
if ((FAILED)); then
  echo "ONE OR MORE STEPS FAILED — see report before submitting." >&2
  exit 1
fi
echo "Next: share SESSION-REPORT.md to fill in docs/BARE_METAL_SIGNOFF.md."
