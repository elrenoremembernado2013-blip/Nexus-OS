#!/usr/bin/env python3
"""Enforce NEXUS Lite 512 MiB live-QEMU memory acceptance criteria."""
import json
import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("Usage: check-512mb-acceptance.py PATH_TO_QEMU_RESULTS_JSON")

path = Path(sys.argv[1])
data = json.loads(path.read_text(encoding="utf-8"))
runs = [r for r in data.get("runs", []) if int(r.get("ram_mib", 0)) == 512]
if not runs:
    raise SystemExit("FAIL: QEMU report contains no 512 MiB run")

failures = []
observed = []
for run in runs:
    reps = run.get("live_reps") or []
    if not reps:
        failures.append("no graphical live-guest telemetry was collected")
        continue
    for rep in reps:
        name = rep.get("rep", "unknown")
        if not rep.get("login_success"):
            failures.append(f"{name}: graphical login did not succeed")
        if not rep.get("graphical_session_success"):
            failures.append(f"{name}: desktop/window manager or panel did not become ready")
        stages = rep.get("stages") or {}
        idle = stages.get("3_idle") or {}
        if idle.get("stage") != "idle_300s":
            failures.append(f"{name}: missing five-minute idle measurement (3_idle)")
        available = idle.get("available_ram_mib")
        if not isinstance(available, (int, float)) or available < 128:
            failures.append(f"{name}: idle MemAvailable below 128 MiB (reported {available!r})")
        total = idle.get("ram_total_mib")
        if not isinstance(total, (int, float)) or not 400 <= total <= 512:
            failures.append(f"{name}: guest physical RAM report outside expected 400–512 MiB range ({total!r})")
        for stage_name, sample in stages.items():
            oom = sample.get("oom_kill_count")
            if not isinstance(oom, (int, float)) or oom != 0:
                failures.append(f"{name}/{stage_name}: OOM kill count is not zero ({oom!r})")
        zram = rep.get("zram_pressure") or {}
        if zram.get("status") != "PASS":
            failures.append(f"{name}: bounded ZRAM pressure test did not PASS")
        observed.append({
            "rep": name,
            "idle_available_ram_mib": available,
            "guest_ram_total_mib": total,
            "idle_swap_used_mib": idle.get("swap_used_mib"),
            "zram_pressure_status": zram.get("status"),
            "stages_checked": len(stages),
        })

report = {
    "qualification": "NEXUS Lite 512 MiB",
    "status": "FAIL" if failures else "PASS",
    "runs": len(runs),
    "live_repetitions": len(observed),
    "measurements": observed,
    "failures": failures,
}
print(json.dumps(report, indent=2))
if failures:
    raise SystemExit(1)
