#!/usr/bin/env bash
# Safe NEXUS OS USB ISO Flasher & Checksum Verifier.
# Strictly targets removable USB/SD whole-disk devices, verifies SHA-256 checksums,
# refuses internal/OS/live-media disks, and requires explicit --yes-erase-usb.
set -euo pipefail

MODE=""
ISO_PATH=""
TARGET_DEV=""
SHA_ARG=""
YES_ERASE=false
DRY_RUN=false
JSON_OUT=false

usage() {
  cat <<'USAGE'
Usage: nexus-usb-flash [MODE] [OPTIONS]

Modes:
  --list-usb             List removable USB/SD drives safely (read-only JSON)
  --verify-iso           Verify ISO file readability & SHA-256 checksum
  --flash                Flash verified ISO onto a removable USB drive

Options:
  --iso PATH             Path to NEXUS OS .iso image
  --device /dev/sdX      Target removable whole-disk device (e.g. /dev/sdb)
  --sha256 HEX_OR_FILE   Expected 64-char SHA-256 hex digest or .sha256 / SHA256SUMS file
  --yes-erase-usb        Required confirmation to overwrite target removable USB drive
  --dry-run              Preview validation, checksum, and flash plan without writing
  --json                 Emit machine-readable JSON output
  --help, -h             Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --list-usb) MODE="list"; shift ;;
    --verify-iso) MODE="verify"; shift ;;
    --flash) MODE="flash"; shift ;;
    --iso) [[ $# -ge 2 ]] || { echo '--iso requires a path' >&2; exit 2; }; ISO_PATH="$2"; shift 2 ;;
    --device) [[ $# -ge 2 ]] || { echo '--device requires a block device path' >&2; exit 2; }; TARGET_DEV="$2"; shift 2 ;;
    --sha256) [[ $# -ge 2 ]] || { echo '--sha256 requires a digest or file path' >&2; exit 2; }; SHA_ARG="$2"; shift 2 ;;
    --yes-erase-usb) YES_ERASE=true; shift ;;
    --dry-run) DRY_RUN=true; shift ;;
    --json) JSON_OUT=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -n "$MODE" ]] || { usage >&2; exit 2; }

collect_usb_json() {
  python3 - <<'PY'
import json
import subprocess

protected_mounts = {"/", "/boot", "/boot/efi", "/home", "/cdrom", "/rofs", "/run/live/medium", "/lib/live/mount"}

def has_protected_mount(node):
    mps = node.get("mountpoints") or ([node.get("mountpoint")] if node.get("mountpoint") else [])
    for mp in mps:
        if not mp:
            continue
        for pm in protected_mounts:
            if mp == pm or mp.startswith(pm + "/"):
                return True
    for ch in node.get("children") or []:
        if has_protected_mount(ch):
            return True
    return False

removable = []
excluded = 0
note = "OK"
try:
    res = subprocess.run(
        ["lsblk", "-J", "-b", "-o", "NAME,PATH,SIZE,RM,TRAN,TYPE,MODEL,VENDOR,MOUNTPOINT,MOUNTPOINTS"],
        capture_output=True,
        text=True,
        timeout=8,
    )
    if res.returncode != 0:
        note = res.stderr.strip() or "lsblk unavailable"
    else:
        data = json.loads(res.stdout or "{}")
        for dev in data.get("blockdevices") or []:
            if dev.get("type") != "disk":
                continue
            rm = str(dev.get("rm") or "").lower() in ("1", "true")
            tran = str(dev.get("tran") or "").lower()
            is_usb = rm or tran in ("usb", "mmc")
            if not is_usb or has_protected_mount(dev):
                excluded += 1
                continue
            size_b = int(dev.get("size") or 0)
            removable.append({
                "name": dev.get("name"),
                "path": dev.get("path") or f"/dev/{dev.get('name')}",
                "size_bytes": size_b,
                "size_gib": round(size_b / (1024 ** 3), 2),
                "transport": tran or "removable",
                "vendor": (dev.get("vendor") or "").strip(),
                "model": (dev.get("model") or "").strip(),
                "mounted_children": [
                    ch.get("path") for ch in (dev.get("children") or [])
                    if (ch.get("mountpoints") and any(ch.get("mountpoints"))) or ch.get("mountpoint")
                ],
            })
except Exception as exc:
    note = str(exc)

print(json.dumps({
    "removable_devices": removable,
    "excluded_internal_or_live": excluded,
    "note": note,
}, indent=2))
PY
}

resolve_expected_sha() {
  local iso="$1"
  local sha_in="$2"
  local base="${iso##*/}"
  if [[ -z "$sha_in" && -r "${iso}.sha256" ]]; then
    sha_in="${iso}.sha256"
  fi
  if [[ -z "$sha_in" ]]; then
    printf ''
    return 0
  fi
  if [[ "$sha_in" =~ ^[0-9A-Fa-f]{64}$ ]]; then
    printf '%s' "${sha_in,,}"
    return 0
  fi
  if [[ -r "$sha_in" ]]; then
    local line matched="" single_candidate="" entry_count=0
    while IFS= read -r line; do
      if [[ "$line" =~ ^([0-9A-Fa-f]{64})[[:space:]]+\*?(.+)$ ]]; then
        local digest="${BASH_REMATCH[1],,}"
        local fname="${BASH_REMATCH[2]##*/}"
        entry_count=$(( entry_count + 1 ))
        if [[ "$entry_count" -eq 1 ]]; then
          single_candidate="$digest"
        fi
        if [[ "$fname" == "$base" ]]; then
          matched="$digest"
          break
        fi
      fi
    done < "$sha_in"
    if [[ -n "$matched" ]]; then
      printf '%s' "$matched"
      return 0
    fi
    if [[ "$entry_count" -eq 1 && -n "$single_candidate" ]]; then
      printf '%s' "$single_candidate"
      return 0
    fi
    printf 'No checksum entry matching %s found in %s\n' "$base" "$sha_in" >&2
    return 2
  fi
  echo "Invalid --sha256 digest or unreadable checksum file: $sha_in" >&2
  return 2
}

verify_iso_checksum() {
  local iso="$1"
  local expected="$2"
  [[ -n "$iso" ]] || { echo '--iso PATH is required' >&2; return 2; }
  [[ -f "$iso" && -r "$iso" ]] || { printf 'ISO file not found or unreadable: %s\n' "$iso" >&2; return 1; }
  local actual size_bytes match_state="not_checked"
  actual="$(sha256sum "$iso" | awk '{print tolower($1)}')"
  size_bytes="$(stat -c %s "$iso" 2>/dev/null || wc -c < "$iso")"
  if [[ -n "$expected" ]]; then
    if [[ "$actual" == "$expected" ]]; then
      match_state="matched"
    else
      match_state="mismatch"
    fi
  fi
  if [[ "$JSON_OUT" == true ]]; then
    python3 - "$iso" "$size_bytes" "$actual" "$expected" "$match_state" <<'PY'
import json, sys
iso, sz, act, exp, state = sys.argv[1:]
print(json.dumps({
    "iso": iso,
    "size_bytes": int(sz),
    "sha256": act,
    "expected_sha256": exp or None,
    "checksum_status": state,
    "verified": state != "mismatch",
}, indent=2))
PY
  else
    printf 'ISO: %s (%s bytes)\nSHA-256: %s\nStatus: %s\n' "$iso" "$size_bytes" "$actual" "$match_state"
  fi
  [[ "$match_state" != "mismatch" ]]
}

if [[ "$MODE" == "list" ]]; then
  collect_usb_json
  exit 0
fi

if [[ "$MODE" == "verify" ]]; then
  expected_sha="$(resolve_expected_sha "$ISO_PATH" "$SHA_ARG")"
  verify_iso_checksum "$ISO_PATH" "$expected_sha"
  exit $?
fi

# MODE == flash
[[ -n "$ISO_PATH" ]] || { echo '--flash requires --iso PATH' >&2; exit 2; }
[[ -n "$TARGET_DEV" ]] || { echo '--flash requires --device /dev/sdX' >&2; exit 2; }
[[ -f "$ISO_PATH" && -r "$ISO_PATH" ]] || { printf 'ISO file not found: %s\n' "$ISO_PATH" >&2; exit 1; }

if [[ ! "$TARGET_DEV" =~ ^/dev/[a-zA-Z0-9._-]+$ ]]; then
  printf 'Refusing invalid device path: %s\n' "$TARGET_DEV" >&2
  exit 2
fi

expected_sha="$(resolve_expected_sha "$ISO_PATH" "$SHA_ARG")"

if [[ "$DRY_RUN" == true ]]; then
  if [[ "$JSON_OUT" == true ]]; then
    verify_iso_checksum "$ISO_PATH" "$expected_sha"
  else
    verify_iso_checksum "$ISO_PATH" "$expected_sha"
    printf '[dry-run] Would validate removable USB whole-disk %s, unmount child partitions, and run:\n' "$TARGET_DEV"
    printf '  sudo dd if=%q of=%q bs=4M oflag=sync status=progress && sync\n' "$ISO_PATH" "$TARGET_DEV"
  fi
  exit 0
fi

if [[ "$YES_ERASE" != true ]]; then
  echo 'Refusing destructive USB overwrite without --yes-erase-usb (pass --dry-run to preview).' >&2
  exit 2
fi

[[ "$(id -u)" -eq 0 ]] || { echo 'Flashing a block device requires root privileges (sudo).' >&2; exit 1; }
[[ -b "$TARGET_DEV" ]] || { printf 'Target is not a block device: %s\n' "$TARGET_DEV" >&2; exit 1; }

# Verify target device is in the safe removable USB list (excludes internal OS/live disks)
python3 - "$TARGET_DEV" <<'PY'
import json
import os
import subprocess
import sys

target = os.path.realpath(sys.argv[1])
protected_mounts = {"/", "/boot", "/boot/efi", "/home", "/cdrom", "/rofs", "/run/live/medium", "/lib/live/mount"}

def has_protected(node):
    mps = node.get("mountpoints") or ([node.get("mountpoint")] if node.get("mountpoint") else [])
    for mp in mps:
        if mp and any(mp == pm or mp.startswith(pm + "/") for pm in protected_mounts):
            return True
    return any(has_protected(ch) for ch in (node.get("children") or []))

res = subprocess.run(["lsblk", "-J", "-o", "NAME,PATH,RM,TRAN,TYPE,MOUNTPOINT,MOUNTPOINTS"], capture_output=True, text=True, check=True)
data = json.loads(res.stdout or "{}")
for dev in data.get("blockdevices") or []:
    p = os.path.realpath(dev.get("path") or f"/dev/{dev.get('name')}")
    if p == target:
        if dev.get("type") != "disk":
            raise SystemExit(f"Refusing partition or non-disk target {target}; pass whole disk (e.g. /dev/sdb).")
        rm = str(dev.get("rm") or "").lower() in ("1", "true")
        tran = str(dev.get("tran") or "").lower()
        if not (rm or tran in ("usb", "mmc")):
            raise SystemExit(f"Refusing non-removable internal disk {target} (rm={dev.get('rm')}, tran={tran}).")
        if has_protected(dev):
            raise SystemExit(f"Refusing disk {target} because it hosts a protected OS/live mountpoint.")
        sys.exit(0)
raise SystemExit(f"Could not verify target device {target} in lsblk.")
PY

if ! verify_iso_checksum "$ISO_PATH" "$expected_sha"; then
  echo 'ABORT: ISO SHA-256 checksum verification failed; refusing to flash.' >&2
  exit 1
fi

# Unmount any mounted child partitions on target USB drive before flashing
while IFS= read -r child_part; do
  [[ -n "$child_part" ]] || continue
  umount "$child_part" >/dev/null 2>&1 || true
done < <(lsblk -ln -o PATH "$TARGET_DEV" | tail -n +2)

dd if="$ISO_PATH" of="$TARGET_DEV" bs=4M oflag=sync status=progress
sync
printf 'Successfully flashed %s to %s\n' "$ISO_PATH" "$TARGET_DEV"
