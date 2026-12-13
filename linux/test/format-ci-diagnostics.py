#!/usr/bin/env python3
"""Format bounded, redacted GitHub Actions annotations from QEMU validation JSON.

Keeps NEXUS-124-* and NEXUS-16-SVC-* summaries intact while emitting separate
NEXUS-124-FAIL-DIAG-* annotations on failures so GitHub's 4096-byte annotation
cap never truncates failed unit names, journal error samples, warm/cold-boot
failure reasons, serial tails, or Ubiquity live-process diagnostics.
"""
import json
from pathlib import Path
import re
import sys

DEFAULT_MAX_BYTES = 3500


def redact_text(text):
    if not isinstance(text, str):
        text = str(text)
    s = re.sub(r"(?i)(password|passphrase|token|secret)(\s*[:=]\s*)\S+", r"\1\2[REDACTED]", text)
    s = re.sub(r"(?i)(--password(?:-file)?|--luks-passphrase(?:-file)?)\s+\S+", r"\1 [REDACTED]", s)
    return s


def redact_obj(obj):
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, list):
        return [redact_obj(v) for v in obj]
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if any(sec in kl for sec in ("password", "passphrase", "secret", "token")) and v not in (None, False, True):
                out[k] = "[REDACTED]"
            else:
                out[k] = redact_obj(v)
        return out
    return obj


def _trim_lines(lines, max_lines=12, max_chars=220):
    if not isinstance(lines, list):
        return []
    out = []
    for item in lines[-max_lines:]:
        s = redact_text(str(item)).strip()
        if len(s) > max_chars:
            s = s[: max_chars - 3] + "..."
        if s:
            out.append(s)
    return out


def _trim_serial_diag(lines, max_lines=20, max_chars=180):
    if not isinstance(lines, list):
        return []
    clean = [redact_text(str(item)).strip() for item in lines if str(item).strip()]
    panic_idx = None
    for i, ln in enumerate(clean):
        if "Call Trace:" in ln or "Kernel panic - not syncing" in ln or "CPU:" in ln and "PID:" in ln:
            panic_idx = i
            break
    if panic_idx is not None and len(clean) > max_lines:
        # Preserve pre-panic context (userspace/init output before stack trace) + final panic summary
        pre_start = max(0, panic_idx - max(6, max_lines - 4))
        selected = clean[pre_start:panic_idx + 2] + clean[-2:]
        return [s[: max_chars - 3] + "..." if len(s) > max_chars else s for s in selected[:max_lines]]
    return _trim_lines(clean, max_lines=max_lines, max_chars=max_chars)


def _compact_failed_apps(apps_dict):
    if not isinstance(apps_dict, dict):
        return {}
    out = {}
    for k in ("file_manager", "terminal", "settings", "extra"):
        v = apps_dict.get(k)
        if not isinstance(v, dict):
            continue
        if not v.get("window_verified"):
            out[k] = {
                "cmd": v.get("cmd"),
                "win": v.get("window_verified"),
                "rc": v.get("returncode"),
                "sec": v.get("elapsed_sec"),
                "reason": v.get("reason"),
                "stderr": _trim_lines(v.get("stderr_tail") or [], max_lines=4, max_chars=120),
            }
    return out


def _encode_bounded_json(payload, max_bytes=DEFAULT_MAX_BYTES):
    clean = redact_obj(payload)
    encoded = json.dumps(clean, separators=(",", ":"))
    if len(encoded.encode("utf-8")) <= max_bytes:
        return encoded

    # Progressive trimming to guarantee valid JSON within max_bytes
    shrunk = json.loads(encoded)
    if isinstance(shrunk, dict):
        for list_key in (
            "serial_tail",
            "installer_debug_tail",
            "installer_syslog_tail",
            "launcher_log_tail",
            "ub_stderr_tail",
            "x11_windows_detailed",
            "x11_windows_sample",
            "process_tree",
        ):
            if isinstance(shrunk.get(list_key), list):
                while len(shrunk[list_key]) > 2 and len(json.dumps(shrunk, separators=(",", ":")).encode("utf-8")) > max_bytes:
                    shrunk[list_key] = shrunk[list_key][1:]
        if isinstance(shrunk.get("live_shots"), list) and len(json.dumps(shrunk, separators=(",", ":")).encode("utf-8")) > max_bytes:
            shrunk["live_shots"] = []
        if isinstance(shrunk.get("boots"), list):
            for b in shrunk["boots"]:
                if isinstance(b.get("shots"), list) and len(json.dumps(shrunk, separators=(",", ":")).encode("utf-8")) > max_bytes:
                    b["shots"] = []
                for lk in ("journal_err_sample", "failed_systemd_units_sample", "systemd_user_failed_sample"):
                    if isinstance(b.get(lk), list) and len(b[lk]) > 4:
                        b[lk] = b[lk][:4]
                if len(json.dumps(shrunk, separators=(",", ":")).encode("utf-8")) <= max_bytes:
                    break
        if isinstance(shrunk.get("live_mem"), dict) and len(json.dumps(shrunk, separators=(",", ":")).encode("utf-8")) > max_bytes:
            for k in list(shrunk["live_mem"].keys()):
                if k not in ("1_post_login", "3_idle", "7_post_close"):
                    shrunk["live_mem"].pop(k, None)
        encoded = json.dumps(shrunk, separators=(",", ":"))
        if len(encoded.encode("utf-8")) <= max_bytes:
            return encoded

        # Final cap: truncate longest string/list items while keeping valid JSON
        for k, v in list(shrunk.items()):
            if k == "boots":
                continue
            if isinstance(v, list) and len(v) > 2:
                shrunk[k] = v[-2:]
            elif isinstance(v, str) and len(v) > 200:
                shrunk[k] = v[-200:]
            encoded = json.dumps(shrunk, separators=(",", ":"))
            if len(encoded.encode("utf-8")) <= max_bytes:
                return encoded
        if isinstance(shrunk.get("boots"), list) and len(shrunk["boots"]) > 2:
            shrunk["boots"] = shrunk["boots"][:1] + shrunk["boots"][-1:]
            encoded = json.dumps(shrunk, separators=(",", ":"))
            if len(encoded.encode("utf-8")) <= max_bytes:
                return encoded

    return json.dumps(
        {
            "truncated_notice": True,
            "ram": shrunk.get("ram") if isinstance(shrunk, dict) else None,
            "summary": redact_text(encoded[: max(64, max_bytes - 120)]),
        },
        separators=(",", ":"),
    )


def evaluate_run_failures(data):
    bad = []
    per_run_reasons = {}
    runs = data.get("runs") or []
    if not runs:
        bad.append("no_runs_recorded")
        return bad, per_run_reasons

    for r in runs:
        ram = r.get("ram_mib")
        reasons = []
        if r.get("uefi_boot_tested", True) and not r.get("uefi_boot_success"):
            reasons.append("uefi_boot")
        if r.get("bios_boot_tested") and not r.get("bios_boot_success"):
            reasons.append("bios_boot")
        if r.get("live_attempts", 0) == 0 or r.get("live_successes", 0) < r.get("live_attempts", 0):
            reasons.append(f"live:{r.get('live_successes')}/{r.get('live_attempts')}")
        if r.get("install_attempts", 0) > 0:
            if r.get("install_successes", 0) < r.get("install_attempts", 0):
                reasons.append(f"inst:{r.get('install_successes')}/{r.get('install_attempts')}")
            if r.get("installed_boot_successes", 0) < r.get("installed_boot_attempts", 0):
                reasons.append(f"iboot:{r.get('installed_boot_successes')}/{r.get('installed_boot_attempts')}")
            if r.get("installed_boot_attempts", 0) >= 2 and not r.get("persistence_verified"):
                reasons.append("persistence")
            ir0 = ((r.get("live_reps") or [{}])[0]).get("install_report") or {}
            expect_efi = r.get("uefi_boot_tested", True) and str(ir0.get("effective_boot_mode") or "uefi").lower() != "bios"
            for b in r.get("installed_boots") or []:
                bnum = b.get("boot_num")
                fu = (b.get("installed_checks") or {}).get("failed_systemd_units", 0)
                if fu:
                    reasons.append(f"boot{bnum}_failed_units:{fu}")
                if b.get("application_test_success") is False:
                    reasons.append(f"boot{bnum}_apps")
                if expect_efi and b.get("efi_boot_ok") is False:
                    reasons.append(f"boot{bnum}_efi")
                if b.get("grub_cfg_ok") is False:
                    reasons.append(f"boot{bnum}_grub")
        bi = r.get("bios_install_test")
        if bi and not (bi.get("install_success") and bi.get("installed_boot_ok")):
            reasons.append(f"bios_install(inst={bi.get('install_success')},boot={bi.get('installed_boot_ok')})")
        per_run_reasons[ram] = reasons
        if reasons:
            bad.append(f"{ram}M({','.join(reasons)})")
    return bad, per_run_reasons


def build_annotations(data, slug, vq_rc=0, max_bytes=DEFAULT_MAX_BYTES):
    lines = []
    bad, per_run_reasons = evaluate_run_failures(data)

    for r in data.get("runs") or []:
        ram = r.get("ram_mib")
        l0 = (r.get("live_reps") or [{}])[0]
        d0 = l0.get("desktop") or {}
        zp0 = l0.get("zram_pressure") or {}
        ir0 = l0.get("install_report") or {}
        st0 = l0.get("stages") or {}
        iboot = r.get("installed_boots") or []
        ub = l0.get("ubiquity_ui") or {}
        ub_mapped = ub.get("real_window_mapped") if "real_window_mapped" in ub else ub.get("window_verified")

        live_mem = {
            k: {
                "u": v.get("used_ram_mib"),
                "a": v.get("available_ram_mib") if "available_ram_mib" in v else v.get("avail_ram_mib"),
                "c": v.get("cached_mib"),
                "sw": v.get("swap_used_mib"),
                "cpu": v.get("cpu_usage_pct"),
                "oom": v.get("oom_kill_count"),
                "zr": (v.get("zram") or [{}])[0].get("compression_ratio") if v.get("zram") else None,
            }
            for k, v in st0.items()
        }
        compact_boots = [
            {
                "b": b.get("boot_num"),
                "vda": b.get("booted_from_vda"),
                "no_iso": b.get("live_iso_absent"),
                "efi": b.get("efi_boot_ok"),
                "fw": ((b.get("installed_checks") or {}).get("hw_summary") or {}).get("firmware"),
                "login": b.get("login_success"),
                "desk": b.get("graphical_session_success"),
                "wm_s": b.get("wm_ready_sec"),
                "pnl_s": b.get("panel_ready_sec"),
                "apps": b.get("application_test_success"),
                "persist": (b.get("persistence") or {}).get("persistence_verified"),
                "net": (b.get("network") or {}).get("nmcli_state"),
                "err": (b.get("installed_checks") or {}).get("journal_err_count"),
                "fail_u": (b.get("installed_checks") or {}).get("failed_systemd_units"),
                "user_fail_u": (b.get("installed_checks") or {}).get("systemd_user_failed_units"),
                "fb_bin": (b.get("installed_checks") or {}).get("nexus_firstboot_bin"),
                "fb_auto": (b.get("installed_checks") or {}).get("nexus_firstboot_autostart"),
                "shots": [(s.get("name"), s.get("non_black_pct")) for s in (b.get("screenshots") or [])],
            }
            for b in iboot
        ]

        summary = {
            "ram": ram,
            "uefi": r.get("uefi_boot_success"),
            "bios_tested": r.get("bios_boot_tested"),
            "bios": r.get("bios_boot_success"),
            "live": f"{r.get('live_successes')}/{r.get('live_attempts')}",
            "inst": f"{r.get('install_successes')}/{r.get('install_attempts')}",
            "iboot": f"{r.get('installed_boot_successes')}/{r.get('installed_boot_attempts')}",
            "persist": r.get("persistence_verified"),
            "ub_ui": ub_mapped,
            "ub_tier": ub.get("qualification_tier"),
            "ub_method": ub.get("launch_method"),
            "ub_launcher_ok": ub.get("launcher_verified"),
            "ub_proc_started": ub.get("installer_process_started"),
            "ub_screens": ub.get("screens_observed"),
            "wm_s": d0.get("wm_ready_sec"),
            "pnl_s": d0.get("panel_ready_sec"),
            "pnl_rss": d0.get("panel_rss_mib"),
            "zram": zp0.get("status") if not zp0.get("skipped") else "N/A",
            "inst_sec": ir0.get("elapsed_sec"),
            "inst_boot_mode": ir0.get("effective_boot_mode"),
            "inst_err": ir0.get("error"),
            "bios_inst": r.get("bios_install_test"),
            "hw": (r.get("first_live_summary") or {}).get("hw_summary"),
            "sec": (r.get("first_live_summary") or {}).get("sec_summary"),
            "live_mem": live_mem,
            "live_shots": [(s.get("name"), s.get("non_black_pct")) for s in (l0.get("screenshots") or [])],
            "boots": compact_boots,
        }
        lines.append(f"::notice title=NEXUS-124-{slug}-{ram}M::" + _encode_bounded_json(summary, max_bytes=max_bytes))

        svc_payload = {
            "ram": ram,
            "live": l0.get("native_services"),
            "installed": [b.get("native_services") for b in iboot],
        }
        lines.append(f"::notice title=NEXUS-16-SVC-{slug}-{ram}M::" + _encode_bounded_json(svc_payload, max_bytes=max_bytes))

        # Separate bounded, redacted failure diagnostic annotations
        reasons = per_run_reasons.get(ram) or []
        has_boot_diag = bool(reasons) or (vq_rc != 0) or any(
            ((b.get("installed_checks") or {}).get("failed_systemd_units", 0) > 0)
            or ((b.get("installed_checks") or {}).get("journal_err_count", 0) > 0)
            for b in iboot
        )
        if has_boot_diag:
            boot_diags = []
            for b in iboot:
                ic = b.get("installed_checks") or {}
                b_entry = {
                    "b": b.get("boot_num"),
                    "source": b.get("source"),
                    "vda": b.get("booted_from_vda"),
                    "no_iso": b.get("live_iso_absent"),
                    "desk": b.get("graphical_session_success"),
                    "apps": b.get("application_test_success"),
                    "fail_u": ic.get("failed_systemd_units"),
                    "failed_systemd_units_names": (ic.get("failed_systemd_units_names") or [])[:15],
                    "failed_systemd_units_sample": _trim_lines(ic.get("failed_systemd_units_sample") or [], max_lines=10, max_chars=180),
                    "user_fail_u": ic.get("systemd_user_failed_units"),
                    "systemd_user_failed_sample": _trim_lines(ic.get("systemd_user_failed_sample") or [], max_lines=6, max_chars=180),
                    "err": ic.get("journal_err_count"),
                    "journal_err_sample": _trim_lines(ic.get("journal_err_sample") or [], max_lines=12, max_chars=200),
                }
                failed_apps = _compact_failed_apps(b.get("apps"))
                if failed_apps and not b.get("application_test_success"):
                    b_entry["apps_diag"] = failed_apps
                boot_diags.append(b_entry)
            boot_diag_payload = {
                "ram": ram,
                "live": f"{r.get('live_successes')}/{r.get('live_attempts')}",
                "iboot": f"{r.get('installed_boot_successes')}/{r.get('installed_boot_attempts')}",
                "reasons": reasons,
                "boots": boot_diags,
            }
            if r.get("uefi_boot_diag"):
                boot_diag_payload["uefi_boot_diag"] = r.get("uefi_boot_diag")
            if r.get("bios_boot_diag"):
                boot_diag_payload["bios_boot_diag"] = r.get("bios_boot_diag")
            if r.get("live_successes", 0) < r.get("live_attempts", 0):
                live_diag_list = []
                for idx, lr in enumerate(r.get("live_reps") or []):
                    lr_entry = {
                        "rep": lr.get("rep"),
                        "login": lr.get("login_success"),
                        "desk": lr.get("graphical_session_success"),
                        "apps": lr.get("application_test_success"),
                        "wm_s": lr.get("wm_ready_sec"),
                        "pnl_s": lr.get("panel_ready_sec"),
                        "desktop_failed": lr.get("desktop_failed"),
                    }
                    if lr.get("agent_error"):
                        lr_entry["agent_error"] = _trim_lines([str(lr["agent_error"])], max_lines=1, max_chars=240)[0]
                    if lr.get("failure_reason"):
                        lr_entry["failure_reason"] = str(lr["failure_reason"])[:120]
                    if lr.get("failure_category"):
                        lr_entry["failure_category"] = str(lr["failure_category"])[:120]
                    if not lr.get("login_success"):
                        if lr.get("vm_exited_cleanly") is not None:
                            lr_entry["vm_exited_cleanly"] = lr.get("vm_exited_cleanly")
                        if lr.get("qemu_stderr_tail"):
                            lr_entry["qemu_stderr_tail"] = _trim_lines(lr.get("qemu_stderr_tail") or [], max_lines=10, max_chars=200)
                        if lr.get("serial_tail"):
                            lr_entry["serial_tail"] = _trim_serial_diag(
                                lr.get("serial_tail") or [],
                                max_lines=22 if idx == 0 else 4,
                                max_chars=180,
                            )
                    failed_apps = _compact_failed_apps(lr.get("apps"))
                    if failed_apps and not lr.get("application_test_success"):
                        lr_entry["apps_diag"] = failed_apps
                    live_diag_list.append(lr_entry)
                boot_diag_payload["live_reps"] = live_diag_list
            lines.append(
                f"::notice title=NEXUS-124-FAIL-DIAG-{slug}-{ram}M-BOOT::"
                + _encode_bounded_json(boot_diag_payload, max_bytes=max_bytes)
            )

            for label, diag_key in (("WARM", "warm_diag"), ("COLD", "cold_diag")):
                diag = r.get(diag_key)
                if not isinstance(diag, dict):
                    continue
                expected = 2 if label == "WARM" else 1
                diag_needs_notice = (
                    bool(diag.get("failure_reason"))
                    or bool(diag.get("failure_category"))
                    or bool(diag.get("agent_disconnected"))
                    or bool(diag.get("desktop_failed"))
                    or (diag.get("cycles_count", 0) < expected)
                    or bool(reasons)
                )
                if diag_needs_notice:
                    diag_payload = {
                        "ram": ram,
                        "phase": label.lower(),
                        "failure_reason": diag.get("failure_reason"),
                        "failure_category": diag.get("failure_category"),
                        "vm_exited_cleanly": diag.get("vm_exited_cleanly"),
                        "agent_disconnected": diag.get("agent_disconnected"),
                        "cycles_count": diag.get("cycles_count"),
                        "expected_boots": diag.get("expected_boots", expected),
                        "desktop_failed": diag.get("desktop_failed"),
                        "screenshots": [(s.get("name"), s.get("non_black_pct")) for s in (diag.get("screenshots") or [])],
                        "serial_tail": _trim_lines(diag.get("serial_tail") or [], max_lines=15, max_chars=180),
                    }
                    lines.append(
                        f"::notice title=NEXUS-124-FAIL-DIAG-{slug}-{ram}M-{label}::"
                        + _encode_bounded_json(diag_payload, max_bytes=max_bytes)
                    )

        if ub.get("checked") and not ub_mapped:
            diag = ub.get("diagnostics") or {}
            ub_diag_payload = {
                "ram": ram,
                "launch_method": ub.get("launch_method"),
                "launcher_verified": ub.get("launcher_verified"),
                "launcher_check_ok": ub.get("launcher_check_ok"),
                "launcher_dry_run_ok": ub.get("launcher_dry_run_ok"),
                "desktop_entry_ok": ub.get("desktop_entry_ok"),
                "polkit_agent_running": ub.get("polkit_agent_running"),
                "installer_process_started": ub.get("installer_process_started"),
                "real_window_mapped": ub_mapped,
                "ub_pid": diag.get("ub_pid"),
                "ub_alive": diag.get("ub_alive"),
                "ub_returncode": diag.get("ub_returncode"),
                "process_tree": diag.get("process_tree", [])[:10],
                "x11_windows_detailed": diag.get("x11_windows_detailed", [])[:8],
                "ub_stderr_tail": _trim_lines(
                    diag.get("ub_stderr_tail") if isinstance(diag.get("ub_stderr_tail"), list)
                    else str(diag.get("ub_stderr_tail") or "").splitlines(),
                    max_lines=15,
                    max_chars=180,
                ),
                "installer_debug_tail": _trim_lines(diag.get("installer_debug_tail") or [], max_lines=15, max_chars=180),
                "installer_syslog_tail": _trim_lines(diag.get("installer_syslog_tail") or [], max_lines=10, max_chars=180),
                "launcher_log_tail": _trim_lines(diag.get("launcher_log_tail") or [], max_lines=10, max_chars=180),
            }
            lines.append(
                f"::notice title=NEXUS-124-FAIL-DIAG-{slug}-{ram}M-UBIQUITY::"
                + _encode_bounded_json(ub_diag_payload, max_bytes=max_bytes)
            )

    exit_rc = 0
    if bad:
        lines.append(f"::error title=NEXUS-124-FAIL-{slug}::QEMU validation failure(s): {bad}")
        exit_rc = 1
    elif vq_rc != 0:
        lines.append(f"::error title=NEXUS-124-VQ-FAIL-{slug}::run-virtual-qualification.sh exited rc={vq_rc}")
        exit_rc = int(vq_rc)

    return lines, exit_rc


def main():
    if len(sys.argv) < 3:
        print("Usage: format-ci-diagnostics.py <qemu-results.json> <slug> [vq_rc]", file=sys.stderr)
        return 2
    res_path = Path(sys.argv[1])
    slug = sys.argv[2]
    vq_rc = int(sys.argv[3]) if len(sys.argv) >= 4 else 0
    data = json.loads(res_path.read_text(encoding="utf-8"))
    lines, exit_rc = build_annotations(data, slug, vq_rc=vq_rc)
    for ln in lines:
        print(ln)
    return exit_rc


if __name__ == "__main__":
    sys.exit(main())
