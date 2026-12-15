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
  --join-parts           Reassemble split .iso.part.00/.part.01 release parts & verify SHA-256
  --flash                Flash verified ISO onto a removable USB drive

Options:
  --iso PATH             Path to NEXUS OS .iso image (or .iso.part.00 for --join-parts)
  --device /dev/sdX      Target removable whole-disk device (e.g. /dev/sdb)
  --sha256 HEX_OR_FILE   Expected 64-char SHA-256 hex digest or .sha256 / SHA256SUMS file
  --yes-erase-usb        Required confirmation to overwrite target removable USB drive
  --dry-run              Preview validation, checksum, and join/flash plan without writing
  --json                 Emit machine-readable JSON output
  --help, -h             Show this help message
USAGE
}

while (($#)); do
  case "$1" in
    --list-usb) MODE="list"; shift ;;
    --verify-iso) MODE="verify"; shift ;;
    --join-parts) MODE="join"; shift ;;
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
  if [[ ! -f "$iso" || ! -r "$iso" ]]; then
    if [[ -f "${iso}.part.00" ]]; then
      printf 'ISO file not found (%s), but split parts exist (%s.part.00+). Run:\n  nexus-usb-flash --join-parts --iso %q\n' "$iso" "$iso" "$iso" >&2
    else
      printf 'ISO file not found or unreadable: %s\n' "$iso" >&2
    fi
    return 1
  fi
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

join_iso_parts() {
  local iso_in="$1"
  local sha_in="$2"
  [[ -n "$iso_in" ]] || { echo '--join-parts requires --iso PATH' >&2; return 2; }

  local target_iso="$iso_in"
  if [[ "$target_iso" =~ ^(.+\.iso)\.part\.[0-9]+$ ]]; then
    target_iso="${BASH_REMATCH[1]}"
  fi
  local dir_path="${target_iso%/*}"
  [[ "$dir_path" != "$target_iso" ]] || dir_path="."
  if [[ -z "$sha_in" ]]; then
    if [[ -r "${dir_path}/SHA256SUMS" ]]; then
      sha_in="${dir_path}/SHA256SUMS"
    elif [[ -r "${target_iso}.sha256" ]]; then
      sha_in="${target_iso}.sha256"
    fi
  fi

  python3 - "$target_iso" "$sha_in" "$DRY_RUN" "$JSON_OUT" <<'PY'
import hashlib, json, os, re, shutil, sys
from pathlib import Path

target = Path(sys.argv[1])
sha_arg = sys.argv[2]
dry_run = sys.argv[3] == "true"
json_out = sys.argv[4] == "true"

parent = target.parent if str(target.parent) else Path(".")
prefix = target.name + ".part."
part_re = re.compile(r"^" + re.escape(prefix) + r"(\d+)$")
found = []
if parent.is_dir():
    for entry in parent.iterdir():
        m = part_re.match(entry.name)
        if m and entry.is_file():
            found.append((int(m.group(1)), entry))
found.sort(key=lambda item: item[0])

if not found:
    raise SystemExit(f"No split parts matching {parent / (prefix + '*')} found.")

expected_indices = list(range(len(found)))
actual_indices = [idx for idx, _ in found]
if actual_indices != expected_indices or found[0][0] != 0:
    raise SystemExit(
        f"Incomplete or non-contiguous split parts for {target.name}: found indices {actual_indices}, expected {expected_indices}."
    )
if len(found) < 2:
    raise SystemExit(f"Expected at least 2 split parts for {target.name}, found {len(found)}.")

parts = [p for _, p in found]
total_bytes = sum(p.stat().st_size for p in parts)

sums_map = {}
single_digest = None
if sha_arg:
    if re.fullmatch(r"[0-9A-Fa-f]{64}", sha_arg):
        sums_map[target.name] = sha_arg.lower()
    else:
        sha_path = Path(sha_arg)
        if not sha_path.is_file():
            raise SystemExit(f"Unreadable --sha256 file: {sha_arg}")
        entries = []
        for raw in sha_path.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^\s*([0-9A-Fa-f]{64})\s+\*?(.+?)\s*$", raw)
            if m:
                digest = m.group(1).lower()
                fname = Path(m.group(2)).name
                sums_map[fname] = digest
                entries.append(digest)
        if len(entries) == 1:
            single_digest = entries[0]

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()

part_results = []
for part in parts:
    exp = sums_map.get(part.name)
    act = None if dry_run else sha256_file(part)
    if exp and act and act != exp:
        raise SystemExit(f"Part checksum mismatch for {part.name}: expected {exp}, got {act}")
    part_results.append({
        "name": part.name,
        "size_bytes": part.stat().st_size,
        "expected_sha256": exp,
        "sha256": act,
    })

exp_iso = sums_map.get(target.name) or single_digest
if sha_arg and not exp_iso:
    raise SystemExit(f"No checksum entry matching {target.name} found in {sha_arg}")

if dry_run:
    payload = {
        "iso": str(target),
        "parts": [p["name"] for p in part_results],
        "parts_count": len(part_results),
        "size_bytes": total_bytes,
        "expected_sha256": exp_iso,
        "checksum_status": "dry_run",
        "verified": True,
        "dry_run": True,
    }
    if json_out:
        print(json.dumps(payload, indent=2))
    else:
        print(f"[dry-run] Would join {len(part_results)} parts ({total_bytes} bytes) -> {target}")
    sys.exit(0)

tmp_target = parent / f".{target.name}.tmp.{os.getpid()}"
try:
    h = hashlib.sha256()
    with tmp_target.open("wb") as out_fh:
        for part in parts:
            with part.open("rb") as in_fh:
                while chunk := in_fh.read(1024 * 1024):
                    out_fh.write(chunk)
                    h.update(chunk)
        out_fh.flush()
        os.fsync(out_fh.fileno())
    act_iso = h.hexdigest()
    if exp_iso and act_iso != exp_iso:
        raise SystemExit(f"Reassembled ISO SHA-256 mismatch: expected {exp_iso}, got {act_iso}")
    os.replace(tmp_target, target)
except Exception:
    if tmp_target.exists():
        tmp_target.unlink()
    raise

state = "matched" if exp_iso else "not_checked"
if json_out:
    print(json.dumps({
        "iso": str(target),
        "parts": [p["name"] for p in part_results],
        "parts_count": len(part_results),
        "size_bytes": total_bytes,
        "sha256": act_iso,
        "expected_sha256": exp_iso,
        "checksum_status": state,
        "verified": True,
    }, indent=2))
else:
    print(f"Reassembled: {target} ({total_bytes} bytes from {len(part_results)} parts)")
    print(f"SHA-256: {act_iso}")
    print(f"Status: {state}")
PY
}

if [[ "$MODE" == "list" ]]; then
  collect_usb_json
  exit 0
fi

if [[ "$MODE" == "join" ]]; then
  join_iso_parts "$ISO_PATH" "$SHA_ARG"
  exit $?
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
