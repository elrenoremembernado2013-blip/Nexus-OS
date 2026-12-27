#!/usr/bin/env bash
# Regression tests for the one-command hardware qualification session wrapper.
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
SESSION="$ROOT_DIR/linux/hardware/nexus-bare-metal-session.sh"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf -- "$TMP_DIR"' EXIT
FAKE_BIN="$TMP_DIR/bin"
mkdir -p "$FAKE_BIN"

cat > "$FAKE_BIN/nexus-hw-qualify" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
mode="${NEXUS_SESSION_TEST_MODE:-missing}"
out=""
if [[ "${1:-}" == "--stage" ]]; then
  shift 2
  while (($#)); do
    case "$1" in
      --export) out="$2"; shift 2 ;;
      *) shift ;;
    esac
  done
  mkdir -p "$out"
  case "$mode" in
    missing) : ;;
    vm) printf 'Environment: test (VM=True, Chromebook=False)\n' > "$out/nexus-stage-a-summary.txt" ;;
    physical) printf 'Environment: test (VM=False, Chromebook=False)\n' > "$out/nexus-stage-a-summary.txt" ;;
    unknown) printf 'Environment: test (VM=unknown, Chromebook=False)\n' > "$out/nexus-stage-a-summary.txt" ;;
    *) exit 90 ;;
  esac
  exit 0
fi
if [[ "${1:-}" == "--run-test" ]]; then
  while (($#)); do
    case "$1" in
      --export) out="$2"; shift 2 ;;
      *) shift ;;
    esac
  done
  printf 'stage-b\n' >> "$NEXUS_SESSION_TEST_MARKER"
  printf '{"environment":{"label":"test"},"privacy_audit":{"passed":true},"tests_executed":{"wifi":{"status":"pass"}},"private_marker":"DO_NOT_EMBED_RAW_JSON"}\n' > "$out/nexus-stage-b-all-safe.json"
  exit 0
fi
exit 91
MOCK
cat > "$FAKE_BIN/nexus-browser-qualify" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
out=""
while (($#)); do
  case "$1" in
    --out) out="$2"; shift 2 ;;
    *) shift ;;
  esac
done
[[ -n "$out" ]] || exit 92
printf 'browser\n' >> "$NEXUS_SESSION_TEST_MARKER"
printf '{"system_ram_mib":1024,"gpu_environment":{"mode":"test"},"browsers":[],"private_marker":"DO_NOT_EMBED_RAW_JSON"}\n' > "$out"
MOCK
cat > "$FAKE_BIN/hostname" <<'MOCK'
#!/usr/bin/env bash
printf 'TEST_HOSTNAME_MUST_NOT_BE_SHARED\n'
MOCK
chmod +x "$FAKE_BIN/nexus-hw-qualify" "$FAKE_BIN/nexus-browser-qualify" "$FAKE_BIN/hostname"

run_session() {
  local mode="$1" out="$2" marker="$3"
  shift 3
  env PATH="$FAKE_BIN:$PATH" \
    NEXUS_SESSION_TEST_MODE="$mode" \
    NEXUS_SESSION_TEST_MARKER="$marker" \
    bash "$SESSION" --out "$out" "$@" > "$TMP_DIR/stdout" 2> "$TMP_DIR/stderr"
}

# Missing or unrecognised Stage A output must fail closed before Stage B.
for mode in missing unknown; do
  out="$TMP_DIR/out-$mode"
  marker="$TMP_DIR/marker-$mode"
  if run_session "$mode" "$out" "$marker"; then
    echo "FAIL: $mode Stage A report was incorrectly accepted" >&2
    exit 1
  else
    rc=$?
  fi
  [[ "$rc" -eq 4 ]] || { echo "FAIL: $mode report returned $rc, expected 4" >&2; exit 1; }
  [[ ! -e "$marker" ]] || { echo "FAIL: qualification continued after $mode Stage A report" >&2; exit 1; }
  echo "PASS: $mode Stage A report is rejected before qualification"
done

# A VM must be refused unless practice mode is explicitly requested.
out="$TMP_DIR/out-vm"
marker="$TMP_DIR/marker-vm"
if run_session vm "$out" "$marker"; then
  echo "FAIL: VM was incorrectly accepted as physical hardware" >&2
  exit 1
else
  rc=$?
fi
[[ "$rc" -eq 3 ]] || { echo "FAIL: VM refusal returned $rc, expected 3" >&2; exit 1; }
[[ ! -e "$marker" ]] || { echo "FAIL: tests ran after VM refusal" >&2; exit 1; }
echo "PASS: VM is refused by default"

# Physical classification proceeds; shareable report must omit host identity.
out="$TMP_DIR/out-physical"
marker="$TMP_DIR/marker-physical"
run_session physical "$out" "$marker"
grep -Fq 'Stage A environment gate — bare metal detected' "$out/SESSION-REPORT.md"
if grep -Fq 'TEST_HOSTNAME_MUST_NOT_BE_SHARED' "$out/SESSION-REPORT.md"; then
  echo "FAIL: shareable report contains the machine hostname" >&2
  exit 1
fi
if grep -Fq -- '- host:' "$out/SESSION-REPORT.md"; then
  echo "FAIL: shareable report contains a host-identifying field" >&2
  exit 1
fi
if grep -Fq 'DO_NOT_EMBED_RAW_JSON' "$out/SESSION-REPORT.md"; then
  echo "FAIL: shareable report embeds a raw JSON export" >&2
  exit 1
fi
grep -Fq 'stage-b' "$marker"
grep -Fq 'browser' "$marker"
echo "PASS: physical session report omits hostname and raw JSON"

# Explicit virtual practice must stay visibly non-qualifying.
out="$TMP_DIR/out-practice"
marker="$TMP_DIR/marker-practice"
run_session vm "$out" "$marker" --allow-virtual
grep -Fq 'VIRTUAL (practice mode; does NOT qualify)' "$out/SESSION-REPORT.md"
echo "PASS: virtual practice is explicitly non-qualifying"

# Reusing a populated output directory must be refused to prevent stale results.
if run_session physical "$TMP_DIR/out-physical" "$marker"; then
  echo "FAIL: reused output directory was accepted" >&2
  exit 1
else
  rc=$?
fi
[[ "$rc" -eq 2 ]] || { echo "FAIL: reused output directory returned $rc, expected 2" >&2; exit 1; }
echo "PASS: non-empty output directory is refused"

printf 'PASS all bare-metal session regression checks\n'
