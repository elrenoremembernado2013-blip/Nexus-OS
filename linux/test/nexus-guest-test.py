#!/usr/bin/env python3
"""Ephemeral in-guest graphical, installation, persistence, memory, and ZRAM validator.
Runs ONLY inside test VMs when QEMU attaches /dev/virtio-ports/org.nexus.test.0.
Supports both live ISO testing/installation and installed-disk multi-reboot testing.
"""
import json
import os
from pathlib import Path
import pwd
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

VSERIAL_PATH = "/dev/virtio-ports/org.nexus.test.0"
PROBE_SH = "/usr/local/libexec/nexus-test/guest-mem-probe.sh"
ZRAM_SH = "/usr/local/libexec/nexus-test/test-zram-pressure.sh"
BOOT_COUNTER_FILE = Path("/var/lib/nexus-test/boot_counter")


def send_event(port, event_type, payload=None):
    msg = {"event": event_type, "ts_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if payload is not None:
        msg["data"] = payload
    line = (json.dumps(msg, separators=(",", ":")) + "\n").encode("utf-8")
    os.write(port, line)


def wait_for_cmd(port_file, expected_cmd, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        line = port_file.readline()
        if line:
            try:
                obj = json.loads(line.strip())
                if not expected_cmd or obj.get("cmd") == expected_cmd:
                    return obj
            except json.JSONDecodeError:
                pass
        else:
            time.sleep(0.2)
    return {}


def detect_edition():
    rel = Path("/etc/nexus-os-release")
    if rel.is_file():
        txt = rel.read_text(encoding="utf-8", errors="replace")
        if 'NEXUS_EDITION="lite-lxqt"' in txt or 'NEXUS_DESKTOP="lxqt"' in txt:
            return "lite-lxqt"
        if 'NEXUS_EDITION="lite"' in txt or "openbox" in txt.lower():
            return "lite"
        if "cinnamon" in txt.lower():
            return "cinnamon"
    if shutil.which("cinnamon-session"):
        return "cinnamon"
    if shutil.which("lxqt-session"):
        return "lite-lxqt"
    if shutil.which("openbox") and not shutil.which("xfce4-session"):
        return "lite"
    return "xfce"


def detect_mode():
    if (
        Path("/rofs").is_dir()
        or Path("/run/live/rootfs").is_dir()
        or Path("/lib/live/mount/rootfs").is_dir()
        or Path("/cdrom/casper/filesystem.squashfs").is_file()
        or Path("/cdrom/live/filesystem.squashfs").is_file()
        or Path("/run/live/medium/live/filesystem.squashfs").is_file()
        or Path("/lib/live/mount/medium/live/filesystem.squashfs").is_file()
    ):
        return "live"
    return "installed"


def find_session_proc(targets):
    for proc_dir in Path("/proc").iterdir():
        if not proc_dir.name.isdigit():
            continue
        try:
            comm = (proc_dir / "comm").read_text(encoding="utf-8", errors="replace").strip()
            if comm not in targets:
                continue
            status = (proc_dir / "status").read_text(encoding="utf-8", errors="replace")
            uid = None
            for line in status.splitlines():
                if line.startswith("Uid:"):
                    uid = int(line.split()[1])
                    break
            env_raw = (proc_dir / "environ").read_bytes().split(b"\x00")
            env = {}
            for item in env_raw:
                if b"=" in item:
                    k, v = item.split(b"=", 1)
                    env[k.decode("utf-8", "replace")] = v.decode("utf-8", "replace")
            if uid is not None and uid >= 1000 and env.get("DISPLAY"):
                safe_keys = (
                    "LANG",
                    "LC_ALL",
                    "XDG_DATA_DIRS",
                    "XDG_CONFIG_DIRS",
                    "XDG_CURRENT_DESKTOP",
                    "XDG_SESSION_TYPE",
                    "QT_QPA_PLATFORMTHEME",
                    "PATH",
                )
                return {
                    "pid": int(proc_dir.name),
                    "comm": comm,
                    "uid": uid,
                    "user": pwd.getpwuid(uid).pw_name,
                    "home": pwd.getpwuid(uid).pw_dir,
                    "display": env["DISPLAY"],
                    "xauthority": env.get("XAUTHORITY", f"/home/{pwd.getpwuid(uid).pw_name}/.Xauthority"),
                    "dbus": env.get("DBUS_SESSION_BUS_ADDRESS", ""),
                    "session_env": {k: env[k] for k in safe_keys if env.get(k)},
                }
        except Exception:
            continue
    return None


def x_env(sess):
    env = dict(os.environ)
    env["DISPLAY"] = sess["display"]
    env["XAUTHORITY"] = sess["xauthority"]
    uid = sess.get("uid")
    if uid is not None:
        # Never inherit the test agent/root runtime directory into the desktop user's GUI.
        env["XDG_RUNTIME_DIR"] = f"/run/user/{uid}"
    if sess.get("dbus"):
        env["DBUS_SESSION_BUS_ADDRESS"] = sess["dbus"]
    else:
        # The guest test agent may itself have a root D-Bus address. Leaving it
        # in place makes desktop applications (notably GNOME Terminal) try to
        # activate their services on the wrong user's bus.
        env.pop("DBUS_SESSION_BUS_ADDRESS", None)
    return env


def run_as_user(sess, cmd_list, stderr_path=None):
    def preexec():
        pw = pwd.getpwuid(sess["uid"])
        os.setgid(pw.pw_gid)
        os.setuid(pw.pw_uid)

    env = user_systemd_env(sess)
    if stderr_path:
        with open(stderr_path, "w", encoding="utf-8") as err_fh:
            return subprocess.Popen(
                cmd_list,
                env=env,
                preexec_fn=preexec,
                stdout=subprocess.DEVNULL,
                stderr=err_fh,
                start_new_session=True,
            )

    return subprocess.Popen(
        cmd_list,
        env=env,
        preexec_fn=preexec,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def x11_windows(sess):
    if not shutil.which("xwininfo"):
        return []
    try:
        res = subprocess.run(
            ["xwininfo", "-root", "-tree"],
            env=x_env(sess),
            capture_output=True,
            text=True,
            timeout=15,
        )
    except Exception:
        return []
    wins = []
    for line in res.stdout.splitlines():
        s = line.strip()
        if s.startswith("0x") and '"' in s:
            wins.append(s)
    return wins


def win_id_of(line):
    return line.split(None, 1)[0] if line else ""


def parse_xwininfo_tree_line(line):
    wid = win_id_of(line)
    m = re.search(r"\b(\d+)x(\d+)\+-?\d+\+-?\d+", line)
    width = int(m.group(1)) if m else 0
    height = int(m.group(2)) if m else 0
    return {"id": wid, "line": line, "width": width, "height": height}


def app_window_candidate(line, metadata, keywords):
    """Return true only for a substantial window whose title/class identifies the requested app."""
    details = parse_xwininfo_tree_line(line)
    if details["width"] < 240 or details["height"] < 120:
        return False
    identity = (str(line) + "\n" + str(metadata or "")).lower()
    if "selection owner" in identity:
        return False
    return any(str(keyword).lower() in identity for keyword in keywords)


def is_real_app_window(sess, line, keywords):
    details = parse_xwininfo_tree_line(line)
    wid = details["id"]
    if not wid or details["width"] < 240 or details["height"] < 120:
        return False
    if "selection owner" in str(line).lower():
        return False
    if not is_window_viewable(sess, wid):
        return False
    metadata = ""
    if shutil.which("xprop"):
        try:
            result = subprocess.run(
                ["xprop", "-id", wid, "WM_CLASS", "WM_NAME", "_NET_WM_PID"],
                env=x_env(sess),
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                metadata = result.stdout
        except Exception:
            pass
    return app_window_candidate(line, metadata, keywords)


def compute_app_wait_seconds(mode, ram_total_mib, override_sec=None, boot_num=None):
    if override_sec is not None:
        return max(10, int(override_sec))
    if mode == "live" and ram_total_mib and (int(ram_total_mib) <= 700 or int(ram_total_mib) > 2200):
        return 90
    if mode == "installed" and boot_num == 1:
        return 90
    if mode == "live" or (ram_total_mib and int(ram_total_mib) <= 2200):
        return 60
    return 45


def get_window_map_state(sess, wid):
    if not wid or not shutil.which("xwininfo"):
        return "unknown"
    try:
        res = subprocess.run(
            ["xwininfo", "-id", wid],
            env=x_env(sess),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode != 0:
            return "unknown"
        m = re.search(r"Map State:\s*(\S+)", res.stdout)
        return m.group(1) if m else "unknown"
    except Exception:
        return "unknown"


def is_window_viewable(sess, wid):
    return get_window_map_state(sess, wid) == "IsViewable"


DEFAULT_WINDOW_EXCLUDE_KEYWORDS = (
    "installer crashed",
    "bootloader install failed",
    "quit the installation",
    "abort the installation",
    "error",
)


def find_viewable_windows(
    sess,
    lines,
    keywords=("ubiquity", "install"),
    min_width=400,
    min_height=300,
    check_viewable_fn=None,
    exclude_keywords=DEFAULT_WINDOW_EXCLUDE_KEYWORDS,
):
    checker = check_viewable_fn or is_window_viewable
    matched = []
    for line in lines:
        low = line.lower()
        if keywords and not any(k in low for k in keywords):
            continue
        if exclude_keywords and any(ek in low for ek in exclude_keywords):
            continue
        info = parse_xwininfo_tree_line(line)
        if not info["id"] or info["width"] < min_width or info["height"] < min_height:
            continue
        if checker(sess, info["id"]):
            matched.append(line)
    return matched


def terminate_user_cmd(uid, cmd_name, proc_root="/proc"):
    if not cmd_name:
        return []
    target_base = os.path.basename(str(cmd_name))
    target_comm = target_base[:15]
    pids = []
    for proc_dir in Path(proc_root).iterdir():
        if not proc_dir.name.isdigit():
            continue
        try:
            status = (proc_dir / "status").read_text(encoding="utf-8", errors="replace")
            proc_uid = None
            for line in status.splitlines():
                if line.startswith("Uid:"):
                    proc_uid = int(line.split()[1])
                    break
            if proc_uid != uid:
                continue
            comm = (proc_dir / "comm").read_text(encoding="utf-8", errors="replace").strip()
            cmdline_raw = (proc_dir / "cmdline").read_bytes()
            argv = [a.decode("utf-8", "replace") for a in cmdline_raw.split(b"\x00") if a]
            argv0_base = os.path.basename(argv[0]) if argv else ""
            if comm == target_comm or argv0_base == target_base or target_base in argv:
                pids.append(int(proc_dir.name))
        except Exception:
            continue
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    if pids:
        deadline = time.time() + 2.0
        while time.time() < deadline:
            alive = []
            for pid in pids:
                try:
                    os.kill(pid, 0)
                    alive.append(pid)
                except OSError:
                    pass
            if not alive:
                break
            time.sleep(0.1)
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
    return pids


def redact_log_lines(lines):
    redacted = []
    for line in lines:
        s = re.sub(r"(?i)(password|passphrase|token|secret)(\s*[:=]\s*)\S+", r"\1\2[REDACTED]", line)
        s = re.sub(r"(?i)(--password(?:-file)?|--luks-passphrase(?:-file)?)\s+\S+", r"\1 [REDACTED]", s)
        redacted.append(s)
    return redacted


def capture_log_tail(log_path, max_lines=60):
    p = Path(log_path)
    if not p.is_file():
        return []
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        return redact_log_lines(lines[-max_lines:])
    except OSError:
        return []


def parse_failed_systemd_units(stdout_text, max_units=15):
    lines = [ln.strip() for ln in (stdout_text or "").splitlines() if ln.strip()]
    names = []
    for ln in lines:
        cleaned = ln.lstrip("●*• ").strip()
        if not cleaned:
            continue
        unit = cleaned.split()[0]
        if unit and unit not in names:
            names.append(unit)
    return {
        "count": len(lines),
        "names": names[:max_units],
        "sample": redact_log_lines(lines[:max_units]),
    }


def build_ubiquity_env(sess, runtime_dir="/tmp/nexus-ub-runtime"):
    env = dict(x_env(sess))
    for k, v in (sess.get("session_env") or {}).items():
        if k not in env and v:
            env[k] = v
    for drop_key in ("DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR", "XDG_SESSION_ID"):
        env.pop(drop_key, None)
    rt = Path(runtime_dir)
    rt.mkdir(parents=True, exist_ok=True)
    os.chmod(rt, 0o700)
    env["HOME"] = "/root"
    env["USER"] = "root"
    env["LOGNAME"] = "root"
    env["XDG_RUNTIME_DIR"] = str(rt)
    env["NO_AT_BRIDGE"] = "1"
    env["UBIQUITY_FRONTEND"] = "gtk_ui"
    return env


def collect_process_tree_diagnostics(root_pid=None, proc_root="/proc", max_procs=25):
    proc_path = Path(proc_root)
    if not proc_path.is_dir():
        return []
    table = {}
    children = {}
    interest_tokens = ("ubiquity", "debconf", "parted", "os-prober", "dbus-run-session", "pkexec")
    for pdir in proc_path.iterdir():
        if not pdir.name.isdigit():
            continue
        pid = int(pdir.name)
        try:
            comm = (pdir / "comm").read_text(encoding="utf-8", errors="replace").strip()
            status = (pdir / "status").read_text(encoding="utf-8", errors="replace")
            ppid = 0
            state = ""
            for ln in status.splitlines():
                if ln.startswith("PPid:"):
                    ppid = int(ln.split()[1])
                elif ln.startswith("State:"):
                    state = ln.split(":", 1)[1].strip()
            wchan = ""
            try:
                wchan = (pdir / "wchan").read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                pass
            cmdline_raw = (pdir / "cmdline").read_bytes()
            argv = [a.decode("utf-8", "replace") for a in cmdline_raw.split(b"\x00") if a]
            cmd_str = " ".join(argv) if argv else comm
            cmd_redacted = redact_log_lines([cmd_str])[0][:200]
            table[pid] = {
                "pid": pid,
                "ppid": ppid,
                "comm": comm,
                "state": state,
                "wchan": wchan,
                "cmdline": cmd_redacted,
            }
            children.setdefault(ppid, []).append(pid)
        except Exception:
            continue

    selected = []
    seen = set()
    if root_pid is not None and root_pid in table:
        queue = [root_pid]
        while queue and len(selected) < max_procs:
            cur = queue.pop(0)
            if cur in seen or cur not in table:
                continue
            seen.add(cur)
            selected.append(table[cur])
            queue.extend(sorted(children.get(cur, [])))

    for pid in sorted(table):
        if len(selected) >= max_procs:
            break
        if pid in seen:
            continue
        info = table[pid]
        hay = f"{info['comm']} {info['cmdline']}".lower()
        if any(tok in hay for tok in interest_tokens):
            seen.add(pid)
            selected.append(info)
    return selected


def detect_polkit_agent(sess, proc_root="/proc"):
    uid = sess.get("uid")
    proc_path = Path(proc_root)
    if not proc_path.is_dir():
        return False
    for pdir in proc_path.iterdir():
        if not pdir.name.isdigit():
            continue
        try:
            status = (pdir / "status").read_text(encoding="utf-8", errors="replace")
            proc_uid = None
            for ln in status.splitlines():
                if ln.startswith("Uid:"):
                    proc_uid = int(ln.split()[1])
                    break
            if uid is not None and proc_uid != uid:
                continue
            comm = (pdir / "comm").read_text(encoding="utf-8", errors="replace").strip().lower()
            cmd_raw = (pdir / "cmdline").read_bytes()
            cmd = cmd_raw.replace(b"\x00", b" ").decode("utf-8", "replace").lower()
            if "polkit" in comm or "policykit" in comm or "polkit" in cmd or "policykit" in cmd:
                return True
        except Exception:
            continue
    return False


def collect_ubiquity_diagnostics(
    sess,
    before_ub,
    ub_proc,
    ub_stderr_path,
    proc_root="/proc",
    x11_windows_fn=None,
    map_state_fn=None,
):
    win_fn = x11_windows_fn or x11_windows
    state_fn = map_state_fn or get_window_map_state
    before_ids = {win_id_of(w) for w in before_ub}
    new_wins = [w for w in win_fn(sess) if win_id_of(w) not in before_ids]
    detailed_wins = []
    for w in new_wins[:15]:
        info = parse_xwininfo_tree_line(w)
        detailed_wins.append({
            "id": info["id"],
            "width": info["width"],
            "height": info["height"],
            "map_state": state_fn(sess, info["id"]),
            "line": w[:180],
        })

    rc = ub_proc.poll() if ub_proc is not None else None
    ub_pid = ub_proc.pid if ub_proc is not None else None
    ps_sample = []
    if proc_root == "/proc" and shutil.which("ps"):
        try:
            pres = subprocess.run(
                ["ps", "-eo", "pid,ppid,stat,wchan:24,pcpu,pmem,etime,comm,args"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            for ln in pres.stdout.splitlines():
                low = ln.lower()
                if any(tok in low for tok in ("ubiquity", "debconf", "parted", "dbus-run-session", "pkexec")):
                    ps_sample.append(redact_log_lines([ln])[0][:200])
        except Exception:
            pass

    return {
        "ub_pid": ub_pid,
        "ub_alive": bool(ub_proc is not None and rc is None),
        "ub_returncode": rc,
        "process_tree": collect_process_tree_diagnostics(ub_pid, proc_root=proc_root),
        "ps_sample": ps_sample[:15],
        "x11_windows_detailed": detailed_wins,
        "x11_windows_sample": new_wins[:10],
        "ub_stderr_tail": capture_log_tail(ub_stderr_path, max_lines=40),
        "installer_debug_tail": capture_log_tail("/var/log/installer/debug", max_lines=40),
        "installer_syslog_tail": capture_log_tail("/var/log/installer/syslog", max_lines=30),
        "launcher_log_tail": capture_log_tail(Path(sess["home"]) / ".local/state/nexus-os/installer.log", max_lines=20),
    }


def read_installed_metadata(mnt_path):
    meta_path = Path(mnt_path) / "etc/nexus-installed.json"
    if not meta_path.is_file():
        return {}
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def probe_partition_fstype(part_dev):
    if not part_dev or not Path(part_dev).exists():
        return ""
    try:
        res = subprocess.run(["blkid", "-o", "value", "-s", "TYPE", part_dev], capture_output=True, text=True, timeout=10)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip().lower()
    except Exception:
        pass
    return ""


def safe_unmount(mount_point, retries=5, delay=0.5):
    mp = str(mount_point)
    subprocess.run(["sync"], check=False, timeout=15)
    for attempt in range(max(1, retries)):
        res = subprocess.run(["umount", mp], capture_output=True, text=True)
        if res.returncode == 0:
            return True
        if not Path(mp).is_mount():
            return True
        if attempt + 1 < retries:
            time.sleep(delay)
    res_lazy = subprocess.run(["umount", "-lf", mp], capture_output=True, text=True)
    return res_lazy.returncode == 0 or not Path(mp).is_mount()


def mount_with_retry(device, mount_point, retries=5, delay=1.0):
    dev = str(device)
    mp = str(mount_point)
    last_err = None
    for attempt in range(max(1, retries)):
        subprocess.run(["udevadm", "settle"], capture_output=True, check=False)
        res = subprocess.run(["mount", dev, mp], capture_output=True, text=True)
        if res.returncode == 0:
            return
        last_err = res
        if attempt + 1 < retries:
            time.sleep(delay)
    raise RuntimeError(
        f"Command '['mount', {dev!r}, {mp!r}]' returned non-zero exit status {last_err.returncode}: {(last_err.stderr or '').strip()}"
    )


def x11_resolution(sess):
    if not shutil.which("xdpyinfo"):
        return None
    try:
        res = subprocess.run(["xdpyinfo"], env=x_env(sess), capture_output=True, text=True, timeout=10)
        for line in res.stdout.splitlines():
            if "dimensions:" in line:
                return line.strip()
    except Exception:
        pass
    return None


def collect_glx_diag(sess):
    diag = {}
    if shutil.which("glxinfo"):
        try:
            res = subprocess.run(["glxinfo", "-B"], env=x_env(sess), capture_output=True, text=True, timeout=10)
            diag["glxinfo"] = res.stdout.strip().splitlines()[:12]
        except Exception:
            pass
    xs_err = Path(sess["home"]) / ".xsession-errors"
    if xs_err.is_file():
        try:
            lines = xs_err.read_text(encoding="utf-8", errors="replace").splitlines()
            diag["xsession_errors_tail"] = lines[-20:]
        except OSError:
            pass
    return diag


def run_probe(stage):
    try:
        res = subprocess.run(["bash", PROBE_SH, "--stage", stage], capture_output=True, text=True, timeout=30)
        if res.returncode == 0 and res.stdout.strip():
            return json.loads(res.stdout)
        return {"stage": stage, "error": res.stderr.strip()}
    except Exception as exc:
        return {"stage": stage, "error": str(exc)}


def user_systemd_env(sess):
    env = x_env(sess)
    for k, v in (sess.get("session_env") or {}).items():
        if v:
            if k == "PATH":
                existing = env.get("PATH", "")
                merged = v
                for base_dir in ("/usr/local/bin", "/usr/bin", "/bin"):
                    if base_dir not in merged.split(":") and base_dir in existing.split(":"):
                        merged = f"{merged}:{base_dir}"
                env["PATH"] = merged
            else:
                env[k] = v
    uid = sess["uid"]
    rt = f"/run/user/{uid}"
    env["HOME"] = sess["home"]
    env["USER"] = sess["user"]
    env["LOGNAME"] = sess["user"]
    env["XDG_RUNTIME_DIR"] = rt
    env.setdefault("LANG", "C.UTF-8")
    if not env.get("DBUS_SESSION_BUS_ADDRESS"):
        env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={rt}/bus"
    return env


def run_as_user_capture(sess, cmd_list, timeout=15):
    def preexec():
        pw = pwd.getpwuid(sess["uid"])
        os.setgid(pw.pw_gid)
        os.setuid(pw.pw_uid)

    return subprocess.run(
        cmd_list,
        env=user_systemd_env(sess),
        preexec_fn=preexec,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def http_json(url, method="GET", token=None, body=None, timeout=10):
    headers = {}
    if token is not None:
        headers["X-Nexus-Token"] = token
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return err.code, parsed
    except Exception as exc:
        return 0, {"error": str(exc)}


def check_port_loopback_only(port):
    hex_port = f"{int(port):04X}"
    loopback_found = False
    wildcard_found = False
    for proc_file, is_v6 in (("/proc/net/tcp", False), ("/proc/net/tcp6", True)):
        p = Path(proc_file)
        if not p.is_file():
            continue
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines()[1:]:
            cols = line.split()
            if len(cols) < 4:
                continue
            local_addr = cols[1]
            st = cols[3]
            if st != "0A" or ":" not in local_addr:
                continue
            addr_hex, port_hex = local_addr.split(":", 1)
            if port_hex.upper() != hex_port:
                continue
            if not is_v6 and addr_hex.upper() == "0100007F":
                loopback_found = True
            elif is_v6 and addr_hex.upper() == "00000000000000000000000001000000":
                loopback_found = True
            else:
                wildcard_found = True
    return loopback_found and not wildcard_found, loopback_found, wildcard_found


PREINSTALLED_EDITION_APPS = {
    "cinnamon": {
        "required_bins": [
            ("nemo",),
            ("gnome-terminal",),
            ("cinnamon-settings",),
            ("xed",),
            ("gnome-system-monitor",),
            ("gnome-calculator", "galculator"),
            ("firefox",),
            ("mintinstall",),
        ],
        "extra_gui": [
            ("system_monitor", ["gnome-system-monitor"], ("system monitor", "gnome-system-monitor", "systemmonitor", "processes", "resources")),
            ("calculator", ["gnome-calculator", "galculator"], ("calculator", "gnome-calculator", "galculator")),
            ("browser", ["firefox", "--no-remote", "about:blank"], ("firefox", "mozilla", "navigator")),
        ],
    },
    "xfce": {
        "required_bins": [
            ("thunar",),
            ("xfce4-terminal",),
            ("xfce4-settings-manager",),
            ("xed", "mousepad"),
            ("xfce4-taskmanager", "gnome-system-monitor"),
            ("gnome-calculator", "galculator"),
            ("ristretto", "pix"),
            ("firefox",),
            ("mintinstall",),
        ],
        "extra_gui": [
            ("system_monitor", ["xfce4-taskmanager", "gnome-system-monitor"], ("task manager", "xfce4-taskmanager", "system monitor", "gnome-system-monitor", "systemmonitor")),
            ("calculator", ["gnome-calculator", "galculator"], ("calculator", "gnome-calculator", "galculator")),
            ("image_viewer", ["ristretto", "pix"], ("ristretto", "pix", "image")),
            ("browser", ["firefox", "--no-remote", "about:blank"], ("firefox", "mozilla", "navigator")),
        ],
    },
    "lite-lxqt": {
        "required_bins": [
            ("pcmanfm-qt",),
            ("qterminal",),
            ("lxqt-config",),
            ("featherpad",),
            ("qps",),
            ("lximage-qt",),
            ("lxqt-archiver",),
            ("pavucontrol-qt",),
            ("nm-connection-editor",),
        ],
        "extra_gui": [
            ("system_monitor", ["qps"], ("qps", "process")),
            ("image_viewer", ["lximage-qt"], ("lximage", "image")),
            ("archiver", ["lxqt-archiver"], ("archiver", "lxqt-archiver")),
            ("audio_mixer", ["pavucontrol-qt"], ("volume control", "pavucontrol")),
        ],
    },
    "lite": {
        "required_bins": [
            ("pcmanfm",),
            ("lxterminal",),
            ("obconf",),
            ("mousepad",),
            ("lxtask",),
            ("gpicview",),
            ("nm-connection-editor",),
        ],
        "extra_gui": [
            ("system_monitor", ["lxtask"], ("task manager", "lxtask")),
            ("image_viewer", ["gpicview"], ("gpicview", "image")),
        ],
    },
}


def verify_preinstalled_apps_and_launchers(sess, edition, ram_mib=0, boot_num=1, verify_windows=True):
    spec = PREINSTALLED_EDITION_APPS.get(edition, PREINSTALLED_EDITION_APPS["xfce"])
    required_bins = spec["required_bins"]
    missing_bins = [
        "/".join(cands)
        for cands in required_bins
        if not any(shutil.which(c) for c in (cands if isinstance(cands, (tuple, list)) else (cands,)))
    ]

    # 1. Verify all NEXUS .desktop entries in /usr/local/share/applications/
    desktop_dir = Path("/usr/local/share/applications")
    desktop_files = sorted(desktop_dir.glob("nexus-*.desktop")) if desktop_dir.is_dir() else []
    broken_desktops = []
    for df in desktop_files:
        exec_val = ""
        icon_val = ""
        for ln in df.read_text(encoding="utf-8", errors="replace").splitlines():
            if ln.startswith("Exec="):
                exec_val = ln.split("=", 1)[1].strip()
            elif ln.startswith("Icon="):
                icon_val = ln.split("=", 1)[1].strip()
        exec_bin = exec_val.split()[0] if exec_val else ""
        if not exec_bin or not (shutil.which(exec_bin) or Path(exec_bin).is_file()):
            broken_desktops.append(f"{df.name}:exec={exec_bin}")
        if icon_val.startswith("/") and not Path(icon_val).is_file():
            broken_desktops.append(f"{df.name}:icon={icon_val}")

    # 2. Verify nexus-launch-app --dry-run across all core edition categories
    launcher_bin = shutil.which("nexus-launch-app") or "/usr/local/bin/nexus-launch-app"
    core_cats = ["files", "terminal", "monitor", "settings", "store", "firstboot", "gaming", "security", "wallpaper", "performance", "compatibility"]
    if edition in ("cinnamon", "xfce") or shutil.which("firefox") or shutil.which("firefox-esr") or shutil.which("falkon"):
        core_cats.extend(["browser", "quantum"])
    launcher_failures = []
    if Path(launcher_bin).is_file():
        for cat in core_cats:
            try:
                lres = run_as_user_capture(sess, [launcher_bin, "--dry-run", cat], timeout=10)
                if lres.returncode != 0:
                    launcher_failures.append(f"{cat}:rc={lres.returncode}")
            except Exception as exc:
                launcher_failures.append(f"{cat}:err={exc}")
    else:
        launcher_failures.append("nexus-launch-app_missing")

    # 3. Launch & verify real X11 windows for additional preinstalled apps on boot 1 (>=900 MiB)
    extra_gui_results = {}
    if verify_windows and boot_num <= 1 and (ram_mib == 0 or ram_mib >= 900):
        for label, cmd_spec, keywords in spec["extra_gui"]:
            ff_profile_dir = None
            if label == "browser" and cmd_spec[0] == "firefox":
                if not shutil.which("firefox"):
                    extra_gui_results[label] = {"ok": False, "reason": "firefox_missing"}
                    continue
                home_dir = Path(sess.get("home") or "/tmp")
                ff_profile_dir = home_dir / ".nexus-test-firefox"
                shutil.rmtree(ff_profile_dir, ignore_errors=True)
                ff_profile_dir.mkdir(parents=True, exist_ok=True)
                if os.geteuid() == 0:
                    try:
                        pw = pwd.getpwuid(sess["uid"])
                        os.chown(ff_profile_dir, pw.pw_uid, pw.pw_gid)
                    except Exception:
                        pass
                cmd = ["firefox", "--no-remote", "--profile", str(ff_profile_dir), "about:blank"]
            else:
                chosen = next((c for c in cmd_spec if shutil.which(c)), None)
                if not chosen:
                    extra_gui_results[label] = {"ok": False, "reason": f"{cmd_spec[0]}_missing"}
                    continue
                cmd = [chosen]
            before = set(x11_windows(sess))
            proc = run_as_user(sess, cmd)
            matched = []
            last_new_wins = []
            loop_rc = None
            deadline = time.monotonic() + (90.0 if label == "browser" else 45.0)
            try:
                while time.monotonic() < deadline:
                    time.sleep(0.5)
                    new_wins = [w for w in x11_windows(sess) if w not in before]
                    last_new_wins = new_wins
                    matched = [w for w in new_wins if is_real_app_window(sess, w, keywords)]
                    if matched:
                        break
                    loop_rc = proc.poll()
                    if loop_rc not in (None, 0):
                        break
            finally:
                if proc.poll() is None:
                    try:
                        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                        proc.wait(timeout=3)
                    except Exception:
                        try:
                            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                        except Exception:
                            pass
                if ff_profile_dir:
                    shutil.rmtree(ff_profile_dir, ignore_errors=True)
            entry = {"ok": len(matched) > 0, "cmd": cmd[0]}
            if not matched:
                entry["reason"] = f"rc={loop_rc}" if loop_rc is not None else "timeout"
                entry["new_wins"] = len(last_new_wins)
                if last_new_wins:
                    entry["sample_win"] = last_new_wins[0][:90]
            extra_gui_results[label] = entry

    desktop_launchers_ok = (len(desktop_files) >= 15 and not broken_desktops and not launcher_failures)
    gui_all_ok = all(v.get("ok") for v in extra_gui_results.values()) if extra_gui_results else True
    preinstalled_apps_ok = (not missing_bins and gui_all_ok)
    return {
        "desktop_launchers_ok": desktop_launchers_ok,
        "desktop_files_count": len(desktop_files),
        "broken_desktops": broken_desktops,
        "launcher_failures": launcher_failures,
        "preinstalled_apps_ok": preinstalled_apps_ok,
        "missing_bins": missing_bins,
        "extra_gui": extra_gui_results,
    }


def check_native_services(sess, edition, ram_mib=0, boot_num=1):
    uid = sess["uid"]
    svc_result = {
        "unit_file_present": Path("/etc/systemd/user/nexus-system-bridge.service").is_file(),
        "bridge_bin_present": bool(shutil.which("nexus-system-bridge")),
        "service_state": "unknown",
        "bridge_service_active": False,
        "runtime_file_exists": False,
        "runtime_file_mode": None,
        "runtime_file_0600": False,
        "runtime_url_loopback": False,
        "loopback_only": False,
        "unauth_rejected_401": False,
        "pty_bash_ok": False,
        "telemetry_ok": False,
        "settings_tools_ok": False,
        "settings_launch_ok": False,
        "missing_app_error_ok": False,
        "store_sources_ok": False,
        "gaming_status_ok": False,
        "security_status_ok": False,
        "control_centre_ok": False,
        "files_jailed_ok": False,
        "quantum_ok": False,
        "perf_ok": False,
        "hw_ok": False,
        "compat_ok": False,
        "wallpaper_cli_ok": False,
        "ui_bundle_present": Path("/usr/local/share/nexus-os/ui/index.html").is_file() and bool(shutil.which("nexus-launch-app")),
    }

    # 1. Wait up to 16s for systemd --user nexus-system-bridge.service activation
    rt_path = Path(f"/run/user/{uid}/nexus-os/system-bridge.json")
    for _ in range(16):
        try:
            st_res = run_as_user_capture(sess, ["systemctl", "--user", "is-active", "nexus-system-bridge.service"], timeout=5)
            svc_result["service_state"] = st_res.stdout.strip() or st_res.stderr.strip() or f"rc={st_res.returncode}"
            if st_res.returncode == 0 and svc_result["service_state"] == "active" and rt_path.is_file():
                break
        except Exception as exc:
            svc_result["service_state"] = f"err:{exc}"
        time.sleep(1)
    svc_result["bridge_service_active"] = svc_result["service_state"] == "active"
    if not svc_result["bridge_service_active"]:
        try:
            jres = run_as_user_capture(sess, ["journalctl", "--user", "-u", "nexus-system-bridge.service", "-n", "15", "--no-pager"], timeout=5)
            svc_result["bridge_journal_tail"] = (jres.stdout or jres.stderr).splitlines()[-10:]
        except Exception:
            pass

    # 2. Runtime token file permissions (0600, owned by user) & loopback URL
    bridge_url = None
    bridge_token = None
    if rt_path.is_file():
        svc_result["runtime_file_exists"] = True
        try:
            st = rt_path.stat()
            mode = stat.S_IMODE(st.st_mode)
            svc_result["runtime_file_mode"] = oct(mode)
            svc_result["runtime_file_owner_ok"] = st.st_uid == uid
            svc_result["runtime_file_0600"] = (mode == 0o600 and st.st_uid == uid)
            rt_data = json.loads(rt_path.read_text(encoding="utf-8"))
            bridge_url = str(rt_data.get("url") or "")
            bridge_token = str(rt_data.get("token") or "")
            svc_result["runtime_url_loopback"] = bridge_url.startswith("http://127.0.0.1:")
            svc_result["token_present"] = bool(bridge_token)
            svc_result["bridge_pid"] = rt_data.get("pid")
        except Exception as exc:
            svc_result["runtime_error"] = str(exc)

    # 3. Loopback-only socket + unauthorized rejection (401)
    if bridge_url and bridge_token and svc_result["runtime_url_loopback"]:
        try:
            port = int(bridge_url.rsplit(":", 1)[1].split("/", 1)[0])
            lb_only, lb_found, wild_found = check_port_loopback_only(port)
            svc_result["loopback_only"] = lb_only
            svc_result["loopback_socket_found"] = lb_found
            svc_result["wildcard_socket_found"] = wild_found
        except Exception as exc:
            svc_result["socket_error"] = str(exc)

        code_unauth, _ = http_json(f"{bridge_url}/api/telemetry", method="GET", token=None)
        svc_result["unauth_status_code"] = code_unauth
        svc_result["unauth_rejected_401"] = code_unauth == 401

        # 4. Real GNU Bash PTY Terminal
        c_open, r_open = http_json(f"{bridge_url}/api/terminal/open", method="POST", token=bridge_token, body={"cols": 100, "rows": 30})
        sid = r_open.get("sessionId") if c_open == 200 else None
        if sid:
            try:
                http_json(
                    f"{bridge_url}/api/terminal/write",
                    method="POST",
                    token=bridge_token,
                    body={"sessionId": sid, "data": 'printf "NEXUS_PTY_%s:%s\\n" "VERIFIED" "$BASH_VERSION"\n'},
                )
                out_acc = ""
                deadline = time.time() + 6.0
                while time.time() < deadline:
                    c_rd, r_rd = http_json(f"{bridge_url}/api/terminal/read?sessionId={sid}", method="GET", token=bridge_token)
                    if c_rd == 200:
                        out_acc += str(r_rd.get("output") or "")
                        if "NEXUS_PTY_VERIFIED:" in out_acc:
                            break
                    time.sleep(0.2)
                for line in out_acc.splitlines():
                    clean_line = line.strip()
                    if clean_line.startswith("NEXUS_PTY_VERIFIED:"):
                        svc_result["pty_bash_sample"] = clean_line[:80]
                        break
                svc_result["pty_bash_ok"] = any(
                    ln.strip().startswith("NEXUS_PTY_VERIFIED:") for ln in out_acc.splitlines()
                )
            finally:
                http_json(f"{bridge_url}/api/terminal/close", method="POST", token=bridge_token, body={"sessionId": sid})

        # 5. System Monitor /proc + /sys telemetry
        c_tel, r_tel = http_json(f"{bridge_url}/api/telemetry", method="GET", token=bridge_token)
        if c_tel == 200 and isinstance(r_tel, dict):
            proc_d = r_tel.get("processor") or {}
            mem_d = r_tel.get("memory") or {}
            stor_d = r_tel.get("storage") or {}
            procs_d = r_tel.get("processes") or {}
            proc_items = procs_d.get("items") or []
            svc_result["telemetry_ok"] = bool(
                str(proc_d.get("summary") or "") not in ("", "Unavailable")
                and str(mem_d.get("summary") or "") not in ("", "Unavailable")
                and str(stor_d.get("summary") or "") not in ("", "Unavailable")
                and len(proc_items) > 0
            )
            svc_result["telemetry_summary"] = {
                "cpu_summary": proc_d.get("summary"),
                "mem_summary": mem_d.get("summary"),
                "storage_summary": stor_d.get("summary"),
                "proc_count": len(proc_items),
            }

        # 6. Native Settings tools + real GUI launch
        c_tools, r_tools = http_json(f"{bridge_url}/api/tools", method="GET", token=bridge_token)
        if c_tools == 200 and isinstance(r_tools, dict):
            svc_result["tools_detected"] = {k: (v.get("command") if v.get("available") else None) for k, v in r_tools.items()}
            svc_result["settings_tools_ok"] = bool(
                r_tools.get("files", {}).get("available")
                and r_tools.get("terminal", {}).get("available")
                and r_tools.get("monitor", {}).get("available")
            )
            launch_cat = next((c for c in ("display", "network", "power", "files", "terminal") if r_tools.get(c, {}).get("available")), None)
            if launch_cat:
                c_l, r_l = http_json(f"{bridge_url}/api/tools/launch", method="POST", token=bridge_token, body={"category": launch_cat})
                svc_result["settings_launch_category"] = launch_cat
                svc_result["settings_launch_cmd"] = r_l.get("command")
                svc_result["settings_launch_ok"] = (c_l == 200 and r_l.get("ok") is True)
                if not svc_result["settings_launch_ok"]:
                    svc_result["settings_launch_msg"] = r_l.get("message")
                else:
                    time.sleep(1.0)
                    cmd_name = str(r_l.get("command") or "")
                    if cmd_name:
                        terminate_user_cmd(uid, cmd_name)
                        time.sleep(0.3)

            # 7. Useful missing-app error reporting (unknown category + uninstalled allowlisted category)
            c_unk, r_unk = http_json(f"{bridge_url}/api/tools/launch", method="POST", token=bridge_token, body={"category": "nonexistent-tool"})
            unk_ok = (c_unk == 400 and r_unk.get("ok") is False and "Unknown tool category" in str(r_unk.get("message", "")))
            missing_cat = next((k for k, v in r_tools.items() if not v.get("available")), None)
            miss_ok = True
            if missing_cat:
                c_m, r_m = http_json(f"{bridge_url}/api/tools/launch", method="POST", token=bridge_token, body={"category": missing_cat})
                miss_ok = (c_m == 400 and r_m.get("ok") is False and len(str(r_m.get("message", ""))) > 10)
                svc_result["missing_app_sample"] = {"category": missing_cat, "code": c_m, "message": r_m.get("message")}
            svc_result["missing_app_error_ok"] = bool(unk_ok and miss_ok)

        # 8. Gaming Hub capabilities (read-only, never installs gaming clients)
        c_gam, r_gam = http_json(f"{bridge_url}/api/gaming/status", method="GET", token=bridge_token, timeout=15)
        if c_gam == 200 and isinstance(r_gam, dict):
            svc_result["gaming_status_ok"] = bool("steam" in r_gam and "graphics" in r_gam and "capabilities" in r_gam)
            svc_result["gaming_summary"] = {
                "steam_installed": (r_gam.get("steam") or {}).get("installed"),
                "vulkan": (r_gam.get("graphics") or {}).get("vulkan"),
                "gaming_mode": r_gam.get("gamingMode"),
                "apt_avail": (r_gam.get("capabilities") or {}).get("apt_available"),
            }

        # 9. Security & Privacy actual status (read-only, never modifies firewall)
        c_sec, r_sec = http_json(f"{bridge_url}/api/security/status", method="GET", token=bridge_token, timeout=18)
        if c_sec == 200 and isinstance(r_sec, dict):
            svc_result["security_status_ok"] = bool(
                isinstance(r_sec.get("firewall"), dict)
                and isinstance(r_sec.get("secure_boot"), dict)
                and isinstance(r_sec.get("disk_encryption"), dict)
                and isinstance(r_sec.get("security_updates"), dict)
                and isinstance(r_sec.get("account"), dict)
            )
            svc_result["security_summary"] = {
                "firewall": (r_sec.get("firewall") or {}).get("status"),
                "secure_boot": (r_sec.get("secure_boot") or {}).get("status"),
                "disk_encryption": (r_sec.get("disk_encryption") or {}).get("status"),
                "user": (r_sec.get("account") or {}).get("user"),
            }
        else:
            svc_result["security_status_code"] = c_sec

        # 9b. Control Centre status & notifications integration
        c_cc, r_cc = http_json(f"{bridge_url}/api/control-centre", method="GET", token=bridge_token, timeout=25)
        if c_cc == 200 and isinstance(r_cc, dict):
            svc_result["control_centre_ok"] = bool("do_not_disturb" in r_cc or "network" in r_cc or "sound" in r_cc or "ok" in r_cc)
        else:
            svc_result["control_centre_code"] = c_cc

        # 9c. $HOME-jailed File Manager CRUD + 403 out-of-$HOME confinement
        c_fl, r_fl = http_json(f"{bridge_url}/api/files/list", method="GET", token=bridge_token, timeout=10)
        c_esc, _ = http_json(f"{bridge_url}/api/files/preview?path=/etc/passwd", method="GET", token=bridge_token, timeout=10)
        crud_ok = False
        if c_fl == 200 and isinstance(r_fl, dict) and c_esc == 403:
            tname = f".nexus-p23-{os.getpid()}"
            c_mk, _ = http_json(f"{bridge_url}/api/files/mkdir", method="POST", token=bridge_token, body={"path": "", "name": tname})
            c_tc, _ = http_json(f"{bridge_url}/api/files/touch", method="POST", token=bridge_token, body={"path": tname, "name": "probe.txt"})
            c_rn, _ = http_json(f"{bridge_url}/api/files/rename", method="POST", token=bridge_token, body={"path": f"{tname}/probe.txt", "newName": "probe2.txt"})
            c_pv, _ = http_json(f"{bridge_url}/api/files/preview?path={tname}/probe2.txt", method="GET", token=bridge_token)
            c_d1, _ = http_json(f"{bridge_url}/api/files/delete", method="POST", token=bridge_token, body={"path": f"{tname}/probe2.txt"})
            c_d2, _ = http_json(f"{bridge_url}/api/files/delete", method="POST", token=bridge_token, body={"path": tname})
            crud_ok = (c_mk == 200 and c_tc == 200 and c_rn == 200 and c_pv == 200 and c_d1 == 200 and c_d2 == 200)
        svc_result["files_jailed_ok"] = bool(crud_ok and c_esc == 403)

        # 9d. Quantum local notes persistence
        c_qn_get, r_qn_get = http_json(f"{bridge_url}/api/quantum/notes", method="GET", token=bridge_token, timeout=10)
        if c_qn_get == 200 and isinstance(r_qn_get, dict):
            orig_notes = r_qn_get.get("notes") if isinstance(r_qn_get.get("notes"), list) else []
            test_notes = orig_notes + [{"id": "p23-probe", "title": "Phase 23 Probe", "body": "verified"}]
            c_qn_post, _ = http_json(f"{bridge_url}/api/quantum/notes", method="POST", token=bridge_token, body={"notes": test_notes})
            c_qn_chk, r_qn_chk = http_json(f"{bridge_url}/api/quantum/notes", method="GET", token=bridge_token)
            http_json(f"{bridge_url}/api/quantum/notes", method="POST", token=bridge_token, body={"notes": orig_notes})
            svc_result["quantum_ok"] = bool(c_qn_post == 200 and c_qn_chk == 200 and any(n.get("id") == "p23-probe" for n in (r_qn_chk.get("notes") or [])))

        # 9e. Performance Centre overview
        c_pf, r_pf = http_json(f"{bridge_url}/api/performance/overview", method="GET", token=bridge_token, timeout=10)
        if c_pf == 200 and isinstance(r_pf, dict):
            svc_result["perf_ok"] = bool("memory" in r_pf or "low_resource_mode" in r_pf or "disk" in r_pf)

        # 9f. Hardware Compatibility Centre inventory + redacted diagnostics
        c_hw1, r_hw1 = http_json(f"{bridge_url}/api/hardware/inventory", method="GET", token=bridge_token, timeout=22)
        c_hw2, r_hw2 = http_json(f"{bridge_url}/api/hardware/diagnostics", method="GET", token=bridge_token, timeout=28)
        svc_result["hw_ok"] = bool(
            c_hw1 == 200 and isinstance(r_hw1, dict) and r_hw1.get("privacy_redacted") is True
            and c_hw2 == 200 and isinstance(r_hw2, dict) and (r_hw2.get("privacy_audit") or {}).get("passed") is True
        )
        if not svc_result["hw_ok"]:
            svc_result["hw_codes"] = [c_hw1, c_hw2]

        # 9g. NEXUS Compatibility Centre status, catalog & security checks
        c_cs, r_cs = http_json(f"{bridge_url}/api/compat/status", method="GET", token=bridge_token, timeout=12)
        c_ccat, r_ccat = http_json(f"{bridge_url}/api/compat/catalog", method="GET", token=bridge_token, timeout=12)
        c_ci, _ = http_json(f"{bridge_url}/api/compat/inspect?path=/etc/passwd", method="GET", token=bridge_token, timeout=10)
        c_cl, _ = http_json(f"{bridge_url}/api/compat/launch", method="POST", token=bridge_token, body={"path": "nope.exe"})
        svc_result["compat_ok"] = bool(
            c_cs == 200 and isinstance(r_cs, dict) and ("ecosystems" in r_cs or "runtimes" in r_cs)
            and c_ccat == 200 and isinstance(r_ccat, dict) and len(r_ccat.get("entries") or []) > 0
            and c_ci == 403 and c_cl == 400
        )

    # 10. Store APT / Flatpak availability (read-only) + wallpaper/control-centre CLIs
    wp_bin = shutil.which("nexus-wallpaper")
    cc_bin = shutil.which("nexus-control-centre")
    if wp_bin and cc_bin:
        try:
            wres = run_as_user_capture(sess, [wp_bin, "list"], timeout=15)
            cres = run_as_user_capture(sess, [cc_bin, "status"], timeout=25)
            svc_result["wallpaper_cli_ok"] = (wres.returncode == 0 and cres.returncode == 0)
            if not svc_result["wallpaper_cli_ok"]:
                svc_result["wallpaper_cli_rcs"] = [wres.returncode, cres.returncode]
        except Exception as exc:
            svc_result["wallpaper_cli_error"] = str(exc)
    store_bin = shutil.which("nexus-store-cli")
    if store_bin:
        try:
            sres = run_as_user_capture(sess, [store_bin, "sources"], timeout=10)
            if sres.returncode == 0 and sres.stdout.strip():
                sdata = json.loads(sres.stdout)
                svc_result["store_sources"] = sdata
                svc_result["store_sources_ok"] = bool(sdata.get("apt") is True and "flatpak" in sdata)
        except Exception as exc:
            svc_result["store_error"] = str(exc)

    # 11. Offline NEXUS desktop UI bundle & native launcher CLI parity
    svc_result["offline_ui_present"] = Path("/usr/local/share/nexus-os/ui/index.html").is_file()
    required_clis = [
        "nexus-launch-app",
        "nexus-store-cli",
        "nexus-control-centre",
        "nexus-performance-cli",
        "nexus-compat-cli",
        "nexus-wallpaper",
        "nexus-firstboot",
    ]
    svc_result["nexus_cli_tools_ok"] = all(bool(shutil.which(name)) for name in required_clis)

    # 12. Full preinstalled edition apps & XDG .desktop launcher parity
    try:
        app_parity = verify_preinstalled_apps_and_launchers(
            sess,
            edition,
            ram_mib=ram_mib,
            boot_num=boot_num,
            verify_windows=(ram_mib == 0 or ram_mib >= 900),
        )
        svc_result["desktop_launchers_ok"] = app_parity["desktop_launchers_ok"]
        svc_result["preinstalled_apps_ok"] = app_parity["preinstalled_apps_ok"]
        svc_result["preinstalled_apps"] = app_parity
    except Exception as exc:
        svc_result["preinstalled_apps_error"] = str(exc)

    return svc_result


def disable_screen_blanking(sess, edition):
    if shutil.which("xset"):
        try:
            run_as_user_capture(sess, ["xset", "s", "off", "s", "noblank", "-dpms"], timeout=5)
            run_as_user_capture(sess, ["xset", "s", "reset"], timeout=5)
            run_as_user_capture(sess, ["xset", "dpms", "force", "on"], timeout=5)
        except Exception:
            pass
    if edition == "cinnamon" and shutil.which("gsettings"):
        for schema, key, val in (
            ("org.cinnamon.desktop.session", "idle-delay", "0"),
            ("org.cinnamon.desktop.screensaver", "lock-enabled", "false"),
            ("org.cinnamon.settings-daemon.plugins.power", "sleep-display-ac", "0"),
            ("org.cinnamon.settings-daemon.plugins.power", "sleep-display-battery", "0"),
        ):
            try:
                run_as_user_capture(sess, ["gsettings", "set", schema, key, val], timeout=5)
            except Exception:
                pass
    elif edition == "xfce" and shutil.which("xfconf-query"):
        for prop, ptype, val in (
            ("/xfce4-power-manager/dpms-enabled", "bool", "false"),
            ("/xfce4-power-manager/blank-on-ac", "int", "0"),
            ("/xfce4-power-manager/blank-on-battery", "int", "0"),
        ):
            try:
                run_as_user_capture(sess, ["xfconf-query", "-c", "xfce4-power-manager", "-p", prop, "-n", "-t", ptype, "-s", val], timeout=5)
            except Exception:
                pass
    elif edition == "lite-lxqt":
        if shutil.which("xrefresh"):
            try:
                run_as_user_capture(sess, ["xrefresh"], timeout=5)
            except Exception:
                pass


def read_proc_names():
    res = subprocess.run(["ps", "-eo", "comm"], capture_output=True, text=True)
    return set(res.stdout.splitlines())


def verify_persistence(sess, boot_num, edition):
    home = Path(sess["home"])
    cfg_dir = home / ".config" / "nexus-os"
    docs_dir = home / "Documents"
    marker = cfg_dir / "persist-marker.json"
    personalisation_file = cfg_dir / "personalisation.json"
    doc_file = docs_dir / "nexus-reboot-check.txt"
    pw = pwd.getpwuid(sess["uid"])

    if boot_num <= 1:
        cfg_dir.mkdir(parents=True, exist_ok=True)
        docs_dir.mkdir(parents=True, exist_ok=True)
        payload = {"created_boot": boot_num, "edition": edition, "theme_pref": "nexus-obsidian", "ts": time.time()}
        pers_payload = {"wallpaper": "obsidian-glass", "accent": "#4cc9f0", "theme": "dark", "low_resource_mode": edition in ("lite", "lite-lxqt"), "created_boot": boot_num}
        marker.write_text(json.dumps(payload), encoding="utf-8")
        personalisation_file.write_text(json.dumps(pers_payload), encoding="utf-8")
        doc_file.write_text(f"nexus-persist-ok-boot-{boot_num}\n", encoding="utf-8")
        for p in (cfg_dir, marker, personalisation_file, docs_dir, doc_file):
            os.chown(p, pw.pw_uid, pw.pw_gid)
        return {"written_on_boot": boot_num, "persistence_verified": None}

    ok_marker = False
    ok_pers = False
    ok_doc = False
    marker_data = None
    if marker.is_file():
        try:
            marker_data = json.loads(marker.read_text(encoding="utf-8"))
            ok_marker = marker_data.get("created_boot") == 1 and marker_data.get("theme_pref") == "nexus-obsidian"
        except Exception:
            pass
    if personalisation_file.is_file():
        try:
            pdata = json.loads(personalisation_file.read_text(encoding="utf-8"))
            ok_pers = pdata.get("wallpaper") == "obsidian-glass" and pdata.get("accent") == "#4cc9f0"
        except Exception:
            pass
    if doc_file.is_file():
        ok_doc = "nexus-persist-ok-boot-1" in doc_file.read_text(encoding="utf-8", errors="replace")
    return {
        "boot_num": boot_num,
        "marker_ok": ok_marker,
        "personalisation_ok": ok_pers,
        "doc_ok": ok_doc,
        "marker_data": marker_data,
        "persistence_verified": bool(ok_marker and ok_pers and ok_doc),
    }


def perform_install_and_stage_test_agent(edition, port_fd, port_file, sess, install_mode="guided", luks_pass=None, boot_mode="uefi"):
    disk_inst = shutil.which("nexus-disk-install") or "/usr/local/bin/nexus-disk-install"
    if not Path(disk_inst).is_file():
        return {"install_success": False, "boot_mode": boot_mode, "reason": "nexus-disk-install_missing"}

    effective_requested_boot_mode = "uefi" if install_mode in ("manual", "dualboot") else (boot_mode or "uefi")
    # Generate ephemeral runtime password (never hardcoded or logged)
    pw_file = Path("/tmp/.nexus-ephemeral-install-pw")
    pw_file.write_text(secrets.token_urlsafe(18) + "\n", encoding="utf-8")
    os.chmod(pw_file, 0o600)

    extra_diag = {"install_mode": install_mode, "requested_boot_mode": effective_requested_boot_mode}
    cmd = [
        "bash", disk_inst,
        "--disk", "/dev/vda",
        "--hostname", f"nexus-{edition}",
        "--user", "nexus",
        "--password-file", str(pw_file),
        "--autologin",
        "--edition", edition,
        "--boot-mode", effective_requested_boot_mode,
        "--yes-erase-disk",
    ]

    luks_pw_file = None
    try:
        if install_mode == "manual":
            # Create custom 3-partition GPT layout: vda1=512M ESP, vda2=14G root, vda3=extra data partition
            subprocess.run(["wipefs", "-af", "/dev/vda"], capture_output=True, check=False)
            subprocess.run(["parted", "-s", "/dev/vda", "mklabel", "gpt"], check=True)
            subprocess.run(["parted", "-s", "/dev/vda", "mkpart", "ESP", "fat32", "1MiB", "513MiB"], check=True)
            subprocess.run(["parted", "-s", "/dev/vda", "set", "1", "esp", "on"], check=True)
            subprocess.run(["parted", "-s", "/dev/vda", "mkpart", "root", "ext4", "513MiB", "14849MiB"], check=True)
            subprocess.run(["parted", "-s", "/dev/vda", "mkpart", "nexus_data", "ext4", "14849MiB", "100%"], check=True)
            subprocess.run(["partprobe", "/dev/vda"], capture_output=True, check=False)
            subprocess.run(["udevadm", "settle"], capture_output=True, check=False)
            subprocess.run(["mkfs.ext4", "-F", "-L", "nexus_data", "/dev/vda3"], capture_output=True, check=True)
            dmnt = Path("/mnt/nexus-data-prep")
            dmnt.mkdir(parents=True, exist_ok=True)
            subprocess.run(["mount", "/dev/vda3", str(dmnt)], check=True)
            (dmnt / "preserve-check.txt").write_text("manual-partition-preserved\n", encoding="utf-8")
            if not safe_unmount(dmnt):
                raise RuntimeError(f"Failed to unmount {dmnt} before manual install")
            cmd.extend(["--efi-part", "/dev/vda1", "--root-part", "/dev/vda2"])
        elif install_mode == "recovery":
            # Simulate an interrupted/dirty prior installation + verify unconfirmed guard refuses
            refusal = subprocess.run(["bash", disk_inst, "--disk", "/dev/vda"], capture_output=True, text=True)
            extra_diag["refused_without_confirm"] = refusal.returncode != 0
            subprocess.run(["wipefs", "-af", "/dev/vda"], capture_output=True, check=False)
            subprocess.run(["parted", "-s", "/dev/vda", "mklabel", "gpt"], check=True)
            if effective_requested_boot_mode == "bios":
                subprocess.run(["parted", "-s", "/dev/vda", "mkpart", "bios_grub", "1MiB", "3MiB"], check=True)
                subprocess.run(["parted", "-s", "/dev/vda", "set", "1", "bios_grub", "on"], check=True)
            else:
                subprocess.run(["parted", "-s", "/dev/vda", "mkpart", "ESP", "fat32", "1MiB", "513MiB"], check=True)
            subprocess.run(["parted", "-s", "/dev/vda", "mkpart", "dirty", "ext4", "513MiB", "4096MiB"], check=True)
            subprocess.run(["partprobe", "/dev/vda"], capture_output=True, check=False)
            subprocess.run(["udevadm", "settle"], capture_output=True, check=False)
            subprocess.run(["mkfs.ext4", "-F", "/dev/vda2"], capture_output=True, check=True)
            dirty_mnt = Path("/mnt/nexus-install-target")
            dirty_mnt.mkdir(parents=True, exist_ok=True)
            subprocess.run(["mount", "/dev/vda2", str(dirty_mnt)], check=True)
            (dirty_mnt / "partial-failed.txt").write_text("interrupted-install-artifact\n", encoding="utf-8")
            extra_diag["dirty_mount_created"] = True
        elif install_mode == "dualboot":
            # Simulate an existing Windows/OS disk: vda1=512M ESP with Microsoft EFI stub, vda2=4G NTFS (or FAT32 fallback), vda3=15G+ target root
            subprocess.run(["wipefs", "-af", "/dev/vda"], capture_output=True, check=False)
            subprocess.run(["parted", "-s", "/dev/vda", "mklabel", "gpt"], check=True)
            subprocess.run(["parted", "-s", "/dev/vda", "mkpart", "ESP", "fat32", "1MiB", "513MiB"], check=True)
            subprocess.run(["parted", "-s", "/dev/vda", "set", "1", "esp", "on"], check=True)
            subprocess.run(["parted", "-s", "/dev/vda", "mkpart", "Windows", "ntfs", "513MiB", "4609MiB"], check=True)
            subprocess.run(["parted", "-s", "/dev/vda", "mkpart", "nexus_root", "ext4", "4609MiB", "100%"], check=True)
            subprocess.run(["partprobe", "/dev/vda"], capture_output=True, check=False)
            subprocess.run(["udevadm", "settle"], capture_output=True, check=False)
            subprocess.run(["mkfs.vfat", "-F", "32", "-n", "ESP", "/dev/vda1"], capture_output=True, check=True)
            emnt = Path("/mnt/nexus-esp-prep")
            emnt.mkdir(parents=True, exist_ok=True)
            subprocess.run(["mount", "/dev/vda1", str(emnt)], check=True)
            (emnt / "EFI/Microsoft/Boot").mkdir(parents=True, exist_ok=True)
            (emnt / "EFI/Microsoft/Boot/bootmgfw.efi").write_text("SIMULATED_WINDOWS_BOOTMGR\n", encoding="utf-8")
            subprocess.run(["umount", str(emnt)], check=True)
            if shutil.which("mkfs.ntfs"):
                subprocess.run(["mkfs.ntfs", "-Q", "-F", "-L", "Windows", "/dev/vda2"], capture_output=True, check=True)
                extra_diag["simulated_os_fs"] = "ntfs"
            else:
                subprocess.run(["mkfs.vfat", "-F", "32", "-n", "WINOS", "/dev/vda2"], capture_output=True, check=True)
                extra_diag["simulated_os_fs"] = "vfat_fallback"
            subprocess.run(["udevadm", "settle"], capture_output=True, check=False)
            wmnt = Path("/mnt/nexus-win-prep")
            wmnt.mkdir(parents=True, exist_ok=True)
            mounted_win = False
            for m_cmd in (["mount", "/dev/vda2", str(wmnt)], ["mount", "-t", "ntfs-3g", "/dev/vda2", str(wmnt)], ["mount", "-t", "ntfs3", "/dev/vda2", str(wmnt)]):
                if subprocess.run(m_cmd, capture_output=True).returncode == 0:
                    mounted_win = True
                    break
            if not mounted_win:
                raise RuntimeError("Failed to mount simulated /dev/vda2 OS partition")
            (wmnt / "Windows/System32").mkdir(parents=True, exist_ok=True)
            (wmnt / "Windows/System32/winload.efi").write_text("SIMULATED_WINLOAD\n", encoding="utf-8")
            (wmnt / "dualboot-ntfs-marker.txt").write_text("windows-os-preserved\n", encoding="utf-8")
            subprocess.run(["umount", str(wmnt)], check=True)
            subprocess.run(["udevadm", "settle"], capture_output=True, check=False)
            if shutil.which("nexus-install-preflight"):
                pf_res = subprocess.run(["nexus-install-preflight", "--json"], capture_output=True, text=True, timeout=20)
                if pf_res.returncode == 0 and pf_res.stdout.strip():
                    try:
                        pf_data = json.loads(pf_res.stdout)
                        extra_diag["dualboot_preflight_detected"] = (pf_data.get("dual_boot_detection") or {}).get("dual_boot_candidates_detected")
                        extra_diag["dualboot_ntfs_count"] = len((pf_data.get("dual_boot_detection") or {}).get("ntfs_partitions", []))
                        extra_diag["dualboot_esp_count"] = len((pf_data.get("dual_boot_detection") or {}).get("esp_partitions", []))
                    except Exception:
                        pass
            cmd.extend(["--efi-part", "/dev/vda1", "--root-part", "/dev/vda3", "--keep-efi"])
        elif install_mode == "luks":
            if not luks_pass:
                return {"install_success": False, "boot_mode": effective_requested_boot_mode, "reason": "missing_ephemeral_luks_passphrase"}
            luks_pw_file = Path("/tmp/.nexus-ephemeral-luks-pw")
            luks_pw_file.write_text(luks_pass, encoding="utf-8")
            os.chmod(luks_pw_file, 0o600)
            cmd.extend(["--luks", "--luks-passphrase-file", str(luks_pw_file)])

        t0 = time.time()
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=2400)
        elapsed = round(time.time() - t0, 1)
    except Exception as exc:
        return {
            "install_success": False,
            "install_method": "nexus-disk-install",
            **extra_diag,
            "reason": "install_prep_or_exec_error",
            "error": str(exc),
            "install_log_tail": capture_log_tail("/var/log/nexus-install.log"),
        }
    finally:
        pw_file.unlink(missing_ok=True)
        if luks_pw_file is not None and install_mode != "luks":
            luks_pw_file.unlink(missing_ok=True)

    if res.returncode != 0:
        if luks_pw_file is not None:
            luks_pw_file.unlink(missing_ok=True)
        return {
            "install_success": False,
            "install_method": "nexus-disk-install",
            **extra_diag,
            "elapsed_sec": elapsed,
            "returncode": res.returncode,
            "stderr_tail": redact_log_lines(res.stderr.splitlines()[-15:]),
            "stdout_tail": redact_log_lines(res.stdout.splitlines()[-15:]),
            "install_log_tail": capture_log_tail("/var/log/nexus-install.log"),
        }

    # Verify target disk partitions, metadata, EFI or BIOS bootloader, kernel, initrd, and stage test-only hook on disposable target
    parted_out = subprocess.run(["parted", "-s", "/dev/vda", "print"], capture_output=True, text=True).stdout
    blkid_out = subprocess.run(["blkid", "/dev/vda1", "/dev/vda2"] + (["/dev/vda3"] if Path("/dev/vda3").exists() else []), capture_output=True, text=True).stdout

    mnt = Path("/mnt/nexus-verify-target")
    mnt.mkdir(parents=True, exist_ok=True)
    crypt_opened_here = False
    efi_mounted_here = False
    boot_mounted_here = False
    root_mounted_here = False
    try:
        if install_mode == "luks":
            subprocess.run(
                ["cryptsetup", "luksOpen", "--key-file", "-", "/dev/vda3", "nexus_crypt"],
                input=luks_pass.rstrip("\r\n").encode("utf-8"),
                check=True,
            )
            if luks_pw_file is not None:
                luks_pw_file.unlink(missing_ok=True)
            crypt_opened_here = True
            mount_with_retry("/dev/mapper/nexus_crypt", mnt)
            root_mounted_here = True
            mount_with_retry("/dev/vda2", mnt / "boot")
            boot_mounted_here = True
        elif install_mode == "dualboot":
            mount_with_retry("/dev/vda3", mnt)
            root_mounted_here = True
        else:
            mount_with_retry("/dev/vda2", mnt)
            root_mounted_here = True

        installed_meta = read_installed_metadata(mnt)
        effective_boot_mode = str(installed_meta.get("boot_mode") or effective_requested_boot_mode).lower()
        vda1_fstype = probe_partition_fstype("/dev/vda1")
        extra_diag["effective_boot_mode"] = effective_boot_mode
        extra_diag["vda1_fstype"] = vda1_fstype

        efi_ok = False
        bios_ok = False
        efi_dir_files = []
        if effective_boot_mode == "uefi":
            if vda1_fstype != "vfat":
                raise RuntimeError(f"UEFI mode expected vfat ESP on /dev/vda1, got {vda1_fstype or 'unformatted'}")
            mount_with_retry("/dev/vda1", mnt / "boot" / "efi")
            efi_mounted_here = True
            efi_ok = (
                (mnt / "boot/efi/EFI/BOOT/BOOTX64.EFI").is_file()
                or (mnt / "boot/efi/EFI/BOOT/BOOTIA32.EFI").is_file()
                or (mnt / "boot/efi/EFI/BOOT/BOOTAA64.EFI").is_file()
            )
            efi_dir_files = sorted(str(p.relative_to(mnt / "boot/efi")) for p in (mnt / "boot/efi").rglob("*") if p.is_file())
        else:
            # Legacy BIOS: never mount bios_grub (/dev/vda1) as /boot/efi
            bios_ok = (mnt / "boot/grub/i386-pc/core.img").is_file() or (mnt / "boot/grub/i386-pc/normal.mod").is_file()

        grub_cfg_ok = (mnt / "boot/grub/grub.cfg").is_file()
        vmlinuz_ok = any((mnt / "boot").glob("vmlinuz-*"))
        initrd_ok = any((mnt / "boot").glob("initrd.img-*"))
        meta_ok = bool(installed_meta) and (mnt / "etc/nexus-installed.json").is_file()
        if install_mode == "luks":
            extra_diag["crypttab_ok"] = (mnt / "etc/crypttab").is_file()
            extra_diag["luks_recovery_guide_ok"] = (mnt / "usr/local/share/nexus-os/luks-recovery-guide.txt").is_file()
            extra_diag["crypto_luks_blkid"] = (
                "crypto_LUKS" in blkid_out
                or subprocess.run(["cryptsetup", "isLuks", "/dev/vda3"], capture_output=True).returncode == 0
            )
        if install_mode == "manual":
            dmnt = Path("/mnt/nexus-data-verify")
            dmnt.mkdir(parents=True, exist_ok=True)
            subprocess.run(["mount", "/dev/vda3", str(dmnt)], check=True)
            extra_diag["manual_extra_part_preserved"] = (dmnt / "preserve-check.txt").is_file()
            safe_unmount(dmnt)
        if install_mode == "dualboot":
            extra_diag["dualboot_efi_preserved"] = (mnt / "boot/efi/EFI/Microsoft/Boot/bootmgfw.efi").is_file()
            wmnt = Path("/mnt/nexus-win-verify")
            wmnt.mkdir(parents=True, exist_ok=True)
            for m_cmd in (["mount", "-o", "ro", "/dev/vda2", str(wmnt)], ["mount", "-t", "ntfs-3g", "-o", "ro", "/dev/vda2", str(wmnt)], ["mount", "-t", "ntfs3", "-o", "ro", "/dev/vda2", str(wmnt)]):
                if subprocess.run(m_cmd, capture_output=True).returncode == 0:
                    extra_diag["dualboot_os_part_preserved"] = (wmnt / "dualboot-ntfs-marker.txt").is_file() and (wmnt / "Windows/System32/winload.efi").is_file()
                    subprocess.run(["umount", str(wmnt)], capture_output=True)
                    break

        # Enable ttyS0 serial console inside disposable test disk grub.cfg for CI diagnostics
        grub_def = mnt / "etc/default/grub"
        if grub_def.is_file():
            gtxt = grub_def.read_text(encoding="utf-8", errors="replace")
            if install_mode == "luks":
                gtxt = gtxt.replace("quiet splash", "")
            if "console=ttyS0" not in gtxt:
                gtxt += '\nGRUB_CMDLINE_LINUX="$GRUB_CMDLINE_LINUX console=tty1 console=ttyS0,115200"\n'
            if install_mode == "luks" or "console=ttyS0" in gtxt:
                grub_def.write_text(gtxt, encoding="utf-8")
                for mp in ("dev", "proc", "sys"):
                    subprocess.run(["mount", "--bind", f"/{mp}", str(mnt / mp)], check=False)
                subprocess.run(["chroot", str(mnt), "/usr/sbin/update-grub"], capture_output=True, check=False)
                for mp in ("dev", "proc", "sys"):
                    subprocess.run(["umount", "-lf", str(mnt / mp)], check=False)

        # Install ephemeral virtio-serial agent ONLY onto disposable QEMU test disk
        test_dir = mnt / "usr/local/libexec/nexus-test"
        test_dir.mkdir(parents=True, exist_ok=True)
        for fn in ("guest-mem-probe.sh", "test-zram-pressure.sh", "nexus-guest-test.py", "nexus-browser-bench.py"):
            src = Path("/usr/local/libexec/nexus-test") / fn
            if src.is_file():
                shutil.copy2(src, test_dir / fn)
                os.chmod(test_dir / fn, 0o755)
        unit = mnt / "etc/systemd/system/nexus-test-agent.service"
        unit.write_text(
            "[Unit]\n"
            "Description=NEXUS Ephemeral QEMU Test Telemetry Agent (Test Channel Only)\n"
            "ConditionPathExists=/dev/virtio-ports/org.nexus.test.0\n"
            "After=systemd-user-sessions.service lightdm.service NetworkManager.service\n\n"
            "[Service]\n"
            "Type=simple\n"
            "ExecStart=/usr/bin/python3 /usr/local/libexec/nexus-test/nexus-guest-test.py\n"
            "StandardOutput=journal\n"
            "StandardError=journal\n\n"
            "[Install]\n"
            "WantedBy=multi-user.target\n",
            encoding="utf-8",
        )
        wants = mnt / "etc/systemd/system/multi-user.target.wants"
        wants.mkdir(parents=True, exist_ok=True)
        link = wants / "nexus-test-agent.service"
        if not link.exists():
            os.symlink("../nexus-test-agent.service", link)
        state_dir = mnt / "var/lib/nexus-test"
        state_dir.mkdir(parents=True, exist_ok=True)
        (state_dir / "boot_counter").write_text("0\n", encoding="utf-8")
    except Exception as exc:
        return {
            "install_success": False,
            "install_method": "nexus-disk-install",
            **extra_diag,
            "elapsed_sec": elapsed,
            "reason": "post_install_verify_or_stage_error",
            "error": str(exc),
            "install_log_tail": capture_log_tail("/var/log/nexus-install.log"),
            "parted_lines": parted_out.splitlines()[:12],
            "blkid_lines": blkid_out.splitlines(),
        }
    finally:
        if luks_pw_file is not None:
            luks_pw_file.unlink(missing_ok=True)
        subprocess.run(["sync"], check=False)
        if efi_mounted_here:
            subprocess.run(["umount", str(mnt / "boot" / "efi")], check=False)
        if boot_mounted_here:
            subprocess.run(["umount", str(mnt / "boot")], check=False)
        if root_mounted_here:
            subprocess.run(["umount", str(mnt)], check=False)
        if crypt_opened_here:
            subprocess.run(["cryptsetup", "luksClose", "nexus_crypt"], check=False)

    bootloader_ok = efi_ok if effective_boot_mode == "uefi" else bios_ok
    return {
        "install_success": bool(bootloader_ok and grub_cfg_ok and vmlinuz_ok and initrd_ok and meta_ok),
        "install_method": "nexus-disk-install",
        **extra_diag,
        "elapsed_sec": elapsed,
        "bootloader_efi_ok": efi_ok,
        "bootloader_bios_ok": bios_ok,
        "grub_cfg_ok": grub_cfg_ok,
        "vmlinuz_ok": vmlinuz_ok,
        "initrd_ok": initrd_ok,
        "installed_meta_ok": meta_ok,
        "efi_files": efi_dir_files[:20],
        "parted_lines": parted_out.splitlines()[:12],
        "blkid_lines": blkid_out.splitlines(),
    }


def is_transient_dbus_activation_error(returncode, stderr_lines):
    if returncode in (None, 0):
        return False
    blob = "\n".join(stderr_lines or []).lower()
    return any(
        tok in blob
        for tok in (
            "startservicebyname",
            "org.gnome.terminal",
            "timed out",
            "org.freedesktop.dbus.error",
        )
    )


def build_agent_exception_report(edition, mode, boot_num, exc, do_install=False):
    install_report = {
        "executed": bool(do_install),
        "install_success": False,
        "reason": "guest_agent_exception",
        "error": str(exc),
    }
    if do_install:
        install_report["install_log_tail"] = capture_log_tail("/var/log/nexus-install.log")
    return {
        "edition": edition,
        "mode": mode,
        "boot_num": boot_num,
        "agent_error": str(exc),
        "install_report": install_report,
    }


def _run_agent(port_fd, port_file, edition, mode, boot_num, agent_ctx=None):
    t_boot_start = time.time()
    send_event(port_fd, "agent_started", {"edition": edition, "mode": mode, "boot_num": boot_num})
    cfg = wait_for_cmd(port_file, "run_suite", timeout=30)
    idle_seconds = int(cfg.get("idle_seconds", 30))
    do_install = bool(cfg.get("do_install", False))
    if isinstance(agent_ctx, dict):
        agent_ctx["do_install"] = do_install
    install_mode = str(cfg.get("install_mode", "guided"))
    boot_mode = str(cfg.get("boot_mode", "uefi"))
    luks_pass = cfg.get("luks_passphrase")
    install_browsers = bool(cfg.get("install_browsers", False))
    browser_bench = bool(cfg.get("browser_bench", False))
    check_ubiquity_ui = bool(cfg.get("check_ubiquity_ui", mode == "live"))
    panel_wait_sec = int(cfg.get("panel_wait_sec", 90))

    wm_targets = {
        "lite": {"openbox"},
        "lite-lxqt": {"openbox"},
        "cinnamon": {"cinnamon", "cinnamon-sessio", "cinnamon-session"},
        "xfce": {"xfwm4", "xfce4-session"},
    }.get(edition, {"openbox", "cinnamon", "xfwm4"})

    sess = None
    for _ in range(90):
        sess = find_session_proc(wm_targets)
        if sess:
            break
        time.sleep(2)
    wm_ready_sec = round(time.time() - t_boot_start, 1)

    procs = read_proc_names()
    lightdm_active = "lightdm" in procs
    if not sess:
        send_event(port_fd, "desktop_failed", {
            "edition": edition,
            "mode": mode,
            "boot_num": boot_num,
            "lightdm_active": lightdm_active,
            "mem": run_probe("desktop_timeout"),
            "procs_sample": sorted(procs)[:40],
        })
        return 1

    stages = {}
    stages["1_post_login"] = run_probe("post_login")
    send_event(port_fd, "stage_mem", stages["1_post_login"])
    disable_screen_blanking(sess, edition)

    # Wait up to panel_wait_sec for panel + desktop window to actually map in X11
    panel_expected = {"lite": "tint2", "lite-lxqt": "lxqt-panel", "cinnamon": "cinnamon", "xfce": "xfce4-panel"}.get(edition)
    panel_seen = False
    panel_win_mapped = False
    max_iters = max(4, panel_wait_sec // 2)
    for i in range(max_iters):
        procs = read_proc_names()
        wins = x11_windows(sess)
        win_txt = "\n".join(wins).lower()
        if edition == "lite":
            panel_win_mapped = ("tint2" in win_txt) or (panel_expected in procs and len(wins) >= 1)
        elif edition == "lite-lxqt":
            panel_win_mapped = ("lxqt-panel" in win_txt and "pcmanfm-qt" in win_txt) or (
                i >= 15 and ("lxqt-panel" in win_txt or (panel_expected in procs and len(wins) >= 1))
            )
        elif edition == "cinnamon":
            panel_win_mapped = ("desktop" in win_txt or "muffin" in win_txt or "cinnamon" in win_txt) and len(wins) >= 2
        else:
            panel_win_mapped = ("xfce4-panel" in win_txt or "xfdesktop" in win_txt) and len(wins) >= 2
        if panel_expected in procs:
            panel_seen = True
            if panel_win_mapped and i >= 4:
                break
        time.sleep(2)
    panel_ready_sec = round(time.time() - t_boot_start, 1)

    procs = read_proc_names()
    panel_rss_mib = None
    if panel_expected:
        ps_panel = subprocess.run(["ps", "-C", panel_expected, "-o", "rss="], capture_output=True, text=True)
        rss_vals = [int(x) for x in ps_panel.stdout.split() if x.isdigit()]
        if rss_vals:
            panel_rss_mib = round(sum(rss_vals) / 1024.0, 2)

    desktop_info = {
        "edition": edition,
        "mode": mode,
        "boot_num": boot_num,
        "user": sess["user"],
        "wm": sess["comm"],
        "wm_ready_sec": wm_ready_sec,
        "panel_ready_sec": panel_ready_sec,
        "lightdm_active": lightdm_active,
        "panel_running": panel_seen or (panel_expected in procs),
        "panel_win_mapped": panel_win_mapped,
        "panel_name": panel_expected,
        "panel_rss_mib": panel_rss_mib,
        "resolution": x11_resolution(sess),
        "initial_windows": len(x11_windows(sess)),
        "glx_diag": collect_glx_diag(sess) if edition == "cinnamon" else {},
    }
    disable_screen_blanking(sess, edition)
    if edition == "lite-lxqt":
        time.sleep(2.5)
    else:
        time.sleep(0.5)
    send_event(port_fd, "desktop_ready", desktop_info)
    wait_for_cmd(port_file, "ack", timeout=15)

    stages["2_post_session_init"] = run_probe("post_session_init")
    send_event(port_fd, "stage_mem", stages["2_post_session_init"])

    time.sleep(max(1, idle_seconds))
    disable_screen_blanking(sess, edition)
    stages["3_idle"] = run_probe(f"idle_{idle_seconds}s")
    send_event(port_fd, "stage_mem", stages["3_idle"])

    app_map = {
        "lite": {
            "file_manager": (["pcmanfm"], ("pcmanfm",)),
            "terminal": (["lxterminal"], ("lxterminal", "terminal")),
            "settings": (["obconf"], ("obconf", "openbox")),
            "extra": (["mousepad", "xed", "lxtask"], ("mousepad", "xed", "lxtask")),
        },
        "lite-lxqt": {
            "file_manager": (["pcmanfm-qt"], ("pcmanfm-qt", "pcmanfm")),
            "terminal": (["qterminal"], ("qterminal", "terminal")),
            "settings": (["lxqt-config", "obconf-qt"], ("lxqt-config", "configuration", "obconf")),
            "extra": (["featherpad", "qps", "lxqt-archiver"], ("featherpad", "qps", "lxqt-archiver")),
        },
        "cinnamon": {
            "file_manager": (["nemo"], ("nemo",)),
            "terminal": (["gnome-terminal"], ("gnome-terminal", "terminal")),
            "settings": (["cinnamon-settings"], ("cinnamon-settings", "settings")),
            "extra": (["xed", "galculator"], ("xed", "galculator")),
        },
        "xfce": {
            "file_manager": (["thunar"], ("thunar",)),
            "terminal": (["xfce4-terminal"], ("xfce4-terminal", "terminal")),
            "settings": (["xfce4-settings-manager"], ("xfce4-settings", "settings")),
            "extra": (["xed", "mousepad", "galculator"], ("xed", "mousepad", "galculator")),
        },
    }[edition]

    opened_procs = []
    tracked_win_ids = []
    app_results = {}
    app_wait_sec = compute_app_wait_seconds(
        mode,
        stages["1_post_login"].get("ram_total_mib", 0),
        cfg.get("app_wait_sec"),
        boot_num=boot_num,
    )

    def open_and_verify(key, stage_name, capture_event):
        candidates, keywords = app_map[key]
        chosen = next((c for c in candidates if shutil.which(c)), None)
        if not chosen:
            app_results[key] = {"launched": False, "reason": f"{candidates[0]}_missing"}
            if stage_name:
                stages[stage_name] = run_probe(stage_name)
                send_event(port_fd, "stage_mem", stages[stage_name])
            return
        cmd = [chosen]
        before = set(x11_windows(sess))
        stderr_path = Path(f"/tmp/nexus-app-{key}-{os.getpid()}.stderr.log")
        t_launch = time.monotonic()
        p = run_as_user(sess, cmd, stderr_path=stderr_path)
        opened_procs.append(p)
        matched = []
        last_new_wins = []
        nonzero_exit_since = None
        retried_dbus = False
        retries_used = 0
        fail_reason = "no_matching_visible_application_window"
        deadline = t_launch + app_wait_sec
        try:
            while time.monotonic() < deadline:
                time.sleep(0.5)
                after = x11_windows(sess)
                new_wins = [w for w in after if w not in before]
                last_new_wins = new_wins
                matched = [w for w in new_wins if is_real_app_window(sess, w, keywords)]
                if matched:
                    break
                rc_now = p.poll()
                if rc_now not in (None, 0):
                    if not retried_dbus and (time.monotonic() + 8.0) < deadline:
                        err_sample = capture_log_tail(stderr_path, max_lines=15)
                        if is_transient_dbus_activation_error(rc_now, err_sample):
                            retried_dbus = True
                            retries_used += 1
                            time.sleep(2.0)
                            p = run_as_user(sess, cmd, stderr_path=stderr_path)
                            opened_procs.append(p)
                            nonzero_exit_since = None
                            continue
                    if nonzero_exit_since is None:
                        nonzero_exit_since = time.monotonic()
                    elif time.monotonic() - nonzero_exit_since >= 3.0:
                        fail_reason = f"process_exited_nonzero_{rc_now}"
                        break
            elapsed_sec = round(time.monotonic() - t_launch, 2)
            for w in matched:
                wid = win_id_of(w)
                if wid:
                    tracked_win_ids.append(wid)
            rc_final = p.poll()
            app_entry = {
                "cmd": cmd[0],
                "launched": bool(matched) or rc_final in (None, 0),
                "window_verified": len(matched) > 0,
                "windows": matched[:4],
                "elapsed_sec": elapsed_sec,
                "returncode": rc_final,
                "retries": retries_used,
                "reason": None if matched else fail_reason,
            }
            if not matched:
                app_entry["stderr_tail"] = capture_log_tail(stderr_path, max_lines=15)
                app_entry["new_windows_sample"] = last_new_wins[:5]
            app_results[key] = app_entry
        finally:
            try:
                stderr_path.unlink()
            except FileNotFoundError:
                pass
        send_event(port_fd, capture_event, app_results[key])
        wait_for_cmd(port_file, "ack", timeout=15)
        if stage_name:
            stages[stage_name] = run_probe(stage_name)
            send_event(port_fd, "stage_mem", stages[stage_name])

    open_and_verify("file_manager", "4_file_manager", "app_file_manager")
    open_and_verify("terminal", "5_terminal", "app_terminal")
    open_and_verify("settings", None, "app_settings")
    open_and_verify("extra", "6_multi_apps", "app_multi_apps")

    time.sleep(2)
    before_close = len(x11_windows(sess))
    send_event(port_fd, "test_alt_f4", {"windows_before": before_close})
    wait_for_cmd(port_file, "ack", timeout=15)
    time.sleep(2)
    after_alt_f4 = len(x11_windows(sess))
    app_results["keyboard_alt_f4_closed"] = after_alt_f4 < before_close

    for p in opened_procs:
        if p.poll() is None:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGTERM)
            except Exception:
                pass
    time.sleep(2)
    for p in opened_procs:
        if p.poll() is None:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
            except Exception:
                pass
    time.sleep(2)
    remaining_ids = {win_id_of(w) for w in x11_windows(sess)}
    still_open = [wid for wid in tracked_win_ids if wid in remaining_ids]
    app_results["windows_closed_cleanup"] = len(still_open) == 0
    stages["7_post_close"] = run_probe("post_close")
    send_event(port_fd, "stage_mem", stages["7_post_close"])

    # Network check
    net_info = {"nmcli_state": "missing", "ipv4": []}
    if shutil.which("nmcli"):
        try:
            net_info["nmcli_state"] = subprocess.run(["nmcli", "-t", "-f", "STATE", "general"], capture_output=True, text=True, timeout=15).stdout.strip()
        except Exception:
            net_info["nmcli_state"] = "timeout"
    try:
        net_info["ipv4"] = subprocess.run(["ip", "-4", "-br", "addr"], capture_output=True, text=True, timeout=10).stdout.strip().splitlines()
    except Exception:
        net_info["ipv4"] = []

    # ZRAM check + pressure test (when /dev/zram0 exists)
    zram_status = "{}"
    if shutil.which("nexus-configure-zram"):
        try:
            zram_status = subprocess.run(["nexus-configure-zram", "status"], capture_output=True, text=True, timeout=10).stdout
        except Exception:
            pass
    zram_pressure = {"skipped": True}
    if Path("/sys/block/zram0").exists() and Path(ZRAM_SH).is_file():
        total_mib = stages["1_post_login"].get("ram_total_mib", 512)
        p_mb = "64" if total_mib < 700 else "96"
        try:
            zres = subprocess.run(["bash", ZRAM_SH, "--pressure-mb", p_mb], capture_output=True, text=True, timeout=60)
            try:
                zram_pressure = json.loads(zres.stdout)
            except Exception:
                zram_pressure = {"returncode": zres.returncode, "stdout": zres.stdout, "stderr": zres.stderr}
            zram_pressure["post_recovery_mem"] = run_probe("post_zram_recovery")
        except Exception as exc:
            zram_pressure = {"error": str(exc)}

    # Preflight & storage detection
    preflight = {}
    if shutil.which("nexus-install-preflight"):
        try:
            pres = subprocess.run(["nexus-install-preflight", "--json"], capture_output=True, text=True, timeout=20)
            try:
                preflight = json.loads(pres.stdout)
            except Exception:
                preflight = {"raw": pres.stdout}
        except Exception as exc:
            preflight = {"error": str(exc)}
    lsblk_out = ""
    try:
        lsblk_out = subprocess.run(["lsblk", "-J", "-o", "NAME,SIZE,TYPE,TRAN"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        pass
    ubiquity_present = bool(shutil.which("ubiquity"))

    # Hardware inventory & security audit summaries inside booted guest (if tools installed)
    hw_summary = {}
    if shutil.which("nexus-hw-inventory"):
        try:
            hres = subprocess.run(["nexus-hw-inventory", "--json"], capture_output=True, text=True, timeout=20)
            if hres.returncode == 0 and hres.stdout.strip():
                hd = json.loads(hres.stdout)
                hw_summary = {
                    "firmware": hd.get("firmware", {}).get("mode"),
                    "secure_boot": hd.get("firmware", {}).get("secure_boot"),
                    "secure_boot_chain": hd.get("secure_boot_chain", {}),
                    "graphics_qualification": hd.get("graphics_qualification", {}),
                    "gpus": [(g.get("driver"), (g.get("classification") or {}).get("status")) for g in hd.get("gpus", [])],
                    "storage": [(s.get("device"), s.get("driver"), (s.get("classification") or {}).get("status")) for s in hd.get("storage", [])],
                    "missing_fw_count": len(hd.get("firmware", {}).get("missing_firmware_hints", [])),
                }
        except Exception:
            pass
    sec_summary = {}
    if shutil.which("nexus-security-audit"):
        try:
            sres = subprocess.run(["nexus-security-audit", "--json"], capture_output=True, text=True, timeout=20)
            if sres.returncode == 0 and sres.stdout.strip():
                sd = json.loads(sres.stdout)
                sec_summary = sd.get("summary") or {}
        except Exception:
            pass

    update_status = {
        "auto_upgrades_conf": Path("/etc/apt/apt.conf.d/20auto-upgrades").is_file(),
        "unattended_upgrades_installed": shutil.which("unattended-upgrade") is not None,
        "dpkg_audit_ok": False,
        "apt_check_ok": False,
    }
    if shutil.which("dpkg"):
        try:
            dres = subprocess.run(["dpkg", "--audit"], capture_output=True, text=True, timeout=15)
            update_status["dpkg_audit_ok"] = dres.returncode == 0 and not dres.stdout.strip()
        except Exception as exc:
            update_status["dpkg_audit_error"] = str(exc)
    if shutil.which("apt-cache"):
        try:
            ares = subprocess.run(["apt-cache", "stats"], capture_output=True, text=True, timeout=15)
            update_status["apt_check_ok"] = ares.returncode == 0
        except Exception as exc:
            update_status["apt_check_error"] = str(exc)

    recovery_diag = {}
    if shutil.which("nexus-recovery"):
        try:
            rres = subprocess.run(["nexus-recovery", "--diagnose", "--json", "--redacted"], capture_output=True, text=True, timeout=15)
            if rres.returncode == 0 and rres.stdout.strip():
                recovery_diag = json.loads(rres.stdout)
        except Exception as exc:
            recovery_diag = {"error": str(exc)}

    native_services = {}
    if not browser_bench:
        try:
            native_services = check_native_services(
                sess,
                edition,
                ram_mib=stages.get("1_post_login", {}).get("ram_total_mib", 0),
                boot_num=int(os.environ.get("NEXUS_BOOT_NUM", "1") or 1),
            )
        except Exception as exc:
            native_services = {"error": str(exc)}

    # Live-mode Ubiquity UI check (separated unprivileged launcher check + privileged CI GUI launch & navigation)
    ubiquity_ui = {
        "checked": False,
        "launcher_verified": False,
        "installer_process_started": False,
        "real_window_mapped": False,
        "installer_screens_navigated": False,
        "installer_launch_verified": False,
        "individual_screens_verified": False,
        "complete_gui_install_verified": False,
        "installed_boot_verified": False,
        "qualification_tier": "not_checked",
        "screens_observed": [],
    }
    install_report = {"executed": False}
    if mode == "live":
        if check_ubiquity_ui and ubiquity_present and stages["1_post_login"].get("ram_total_mib", 0) >= 850:
            if shutil.which("xhost"):
                subprocess.run(["xhost", "+si:localuser:root"], env=x_env(sess), capture_output=True, text=True)
            before_ub = set(x11_windows(sess))
            before_ids = {win_id_of(w) for w in before_ub}
            dbg_path = Path("/var/log/installer/debug")
            prev_dbg_len = dbg_path.stat().st_size if dbg_path.is_file() else 0

            launcher_bin = shutil.which("nexus-installer-launcher") or "/usr/local/bin/nexus-installer-launcher"
            launcher_check_ok = False
            launcher_dry_run_ok = False
            launcher_stderr = ""
            desktop_entry_candidates = (
                Path(sess["home"]) / "Desktop/nexus-installer.desktop",
                Path("/etc/skel/Desktop/nexus-installer.desktop"),
                Path("/usr/share/applications/nexus-installer.desktop"),
            )
            desktop_entry_ok = any(
                p.is_file() and "nexus-installer-launcher" in p.read_text(encoding="utf-8", errors="replace")
                for p in desktop_entry_candidates
            )
            polkit_agent_running = detect_polkit_agent(sess)

            if Path(launcher_bin).is_file():
                try:
                    chk = run_as_user_capture(sess, [launcher_bin, "--check"], timeout=20)
                    launcher_check_ok = (chk.returncode == 0)
                    if not launcher_check_ok:
                        launcher_stderr = redact_log_lines([(chk.stderr or chk.stdout or "").strip()[-300:]])[0]
                except Exception as exc:
                    launcher_stderr = f"check_error: {exc}"
                try:
                    dry = run_as_user_capture(sess, [launcher_bin, "--dry-run"], timeout=20)
                    launcher_dry_run_ok = (dry.returncode == 0 and "pkexec ubiquity" in (dry.stdout or ""))
                except Exception as exc:
                    if not launcher_stderr:
                        launcher_stderr = f"dry_run_error: {exc}"

            launcher_verified = bool(
                Path(launcher_bin).is_file()
                and launcher_check_ok
                and launcher_dry_run_ok
                and desktop_entry_ok
            )

            # Privileged CI execution: run Ubiquity directly as root with graphical session env
            # and an isolated D-Bus session (never weakening Polkit / nexus-installer-launcher auth).
            terminate_user_cmd(0, "ubiquity")
            launch_method = "ubiquity_ci_direct"
            ub_env = build_ubiquity_env(sess)
            ub_cmd = ["ubiquity", "--debug", "gtk_ui"]
            if shutil.which("dbus-run-session"):
                ub_cmd = ["dbus-run-session", "--"] + ub_cmd

            ub_stderr_path = Path("/tmp/nexus-ub-stderr.log")
            try:
                ub_stderr_path.unlink(missing_ok=True)
            except Exception:
                pass
            ub_stderr_fd = os.open(str(ub_stderr_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            ub_stderr_f = os.fdopen(ub_stderr_fd, "w", encoding="utf-8")

            ub_proc = None
            ub_wins = []
            try:
                ub_proc = subprocess.Popen(
                    ub_cmd,
                    env=ub_env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=ub_stderr_f,
                    start_new_session=True,
                )
            finally:
                try:
                    ub_stderr_f.close()
                except Exception:
                    pass

            installer_process_started = (ub_proc is not None)
            # Poll every 2.0s for up to 360s (180 iterations) when process stays alive:
            # -smp 2 TCG runs `ubuntu-drivers list-oem` + apt/cdrom init synchronously before mapping;
            # breaks immediately upon window map or early process exit.
            for _ in range(180):
                time.sleep(2.0)
                after_ub = x11_windows(sess)
                new_ub = [w for w in after_ub if win_id_of(w) not in before_ids]
                ub_wins = find_viewable_windows(sess, new_ub, keywords=("ubiquity", "install"), min_width=400, min_height=300)
                if ub_wins or (ub_proc is not None and ub_proc.poll() is not None):
                    break

            def read_ub_steps():
                if not dbg_path.is_file():
                    return []
                try:
                    raw = dbg_path.read_text(encoding="utf-8", errors="replace")[prev_dbg_len:]
                except OSError:
                    return []
                found = []
                for line in raw.splitlines():
                    if "Step_before" in line or "Step_after" in line or "step " in line.lower() or "ubi-" in line:
                        for token in line.replace("(", " ").replace(")", " ").replace(",", " ").split():
                            if token.startswith("ubi-") or token in ("stepLanguage", "stepKeyboardConf", "stepPrepare", "stepPartAuto", "stepPartAdvanced", "stepLocation", "stepUserInfo"):
                                if token not in found:
                                    found.append(token)
                return found

            screens_observed = []
            real_window_mapped = len(ub_wins) > 0
            launch_ok = ub_proc is not None and ub_proc.poll() is None and real_window_mapped
            if launch_ok:
                try:
                    time.sleep(1.5)
                    screens_observed = read_ub_steps() or ["initial_screen"]
                    send_event(port_fd, "ubiquity_step", {"step": "01_language", "steps": screens_observed})
                    wait_for_cmd(port_file, "ack", timeout=15)

                    # Attempt keyboard navigation across up to 3 subsequent screens (Language -> Keyboard -> Prepare -> Install Type)
                    for idx, step_label in enumerate(("02_keyboard", "03_prepare", "04_partman"), start=2):
                        if ub_proc.poll() is not None:
                            break
                        prev_count = len(screens_observed)
                        # Ubiquity GTK3 Continue button uses Alt+C accelerator; fall back to Enter if needed
                        send_event(port_fd, "qmp_send_key", {"keys": ["alt", "c"]})
                        wait_for_cmd(port_file, "ack", timeout=15)
                        advanced = False
                        for _ in range(8):
                            time.sleep(0.5)
                            cur_steps = read_ub_steps()
                            if len(cur_steps) > prev_count:
                                screens_observed = cur_steps
                                advanced = True
                                break
                        if not advanced and ub_proc.poll() is None:
                            send_event(port_fd, "qmp_send_key", {"keys": ["ret"]})
                            wait_for_cmd(port_file, "ack", timeout=15)
                            for _ in range(8):
                                time.sleep(0.5)
                                cur_steps = read_ub_steps()
                                if len(cur_steps) > prev_count:
                                    screens_observed = cur_steps
                                    break
                        send_event(port_fd, "ubiquity_step", {"step": step_label, "steps": screens_observed})
                        wait_for_cmd(port_file, "ack", timeout=15)
                except Exception:
                    pass

            # Collect live-process diagnostics BEFORE terminating ub_proc
            ub_diag = {}
            if not launch_ok:
                ub_diag = collect_ubiquity_diagnostics(
                    sess,
                    before_ub,
                    ub_proc,
                    ub_stderr_path,
                )

            screens_verified = launch_ok and len(screens_observed) >= 2
            qual_tier = (
                "screens_navigated" if screens_verified
                else "window_mapped" if launch_ok
                else "process_started_unmapped" if (ub_proc is not None and ub_proc.poll() is None)
                else "failed"
            )
            ubiquity_ui = {
                "checked": True,
                "launch_method": launch_method,
                "launcher_verified": launcher_verified,
                "launcher_check_ok": launcher_check_ok,
                "launcher_dry_run_ok": launcher_dry_run_ok,
                "desktop_entry_ok": desktop_entry_ok,
                "polkit_agent_running": polkit_agent_running,
                "launcher_stderr": launcher_stderr[:300] if launcher_stderr else "",
                "installer_process_started": installer_process_started,
                "real_window_mapped": real_window_mapped,
                "installer_screens_navigated": screens_verified,
                "launched": ub_proc is not None and ub_proc.poll() is None,
                "window_verified": real_window_mapped,
                "installer_launch_verified": launch_ok,
                "individual_screens_verified": screens_verified,
                "complete_gui_install_verified": False,
                "installed_boot_verified": False,
                "qualification_tier": qual_tier,
                "screens_observed": screens_observed[:10],
                "windows": ub_wins[:3],
                **({"diagnostics": ub_diag} if ub_diag else {}),
            }
            send_event(port_fd, "ubiquity_ui", ubiquity_ui)
            wait_for_cmd(port_file, "ack", timeout=15)
            if ub_proc is not None:
                try:
                    os.killpg(os.getpgid(ub_proc.pid), signal.SIGTERM)
                    ub_proc.wait(timeout=5)
                except Exception:
                    try:
                        os.killpg(os.getpgid(ub_proc.pid), signal.SIGKILL)
                    except Exception:
                        pass
            terminate_user_cmd(0, "ubiquity")
            try:
                ub_stderr_path.unlink(missing_ok=True)
            except Exception:
                pass

        if do_install:
            send_event(port_fd, "live_done", {
                "edition": edition,
                "mode": mode,
                "boot_num": boot_num,
                "desktop": desktop_info,
                "apps": app_results,
                "stages": stages,
                "network": net_info,
                "zram_status": json.loads(zram_status) if zram_status.strip().startswith("{") else {},
                "zram_pressure": zram_pressure,
                "installer_preflight": preflight,
                "ubiquity_present": ubiquity_present,
                "ubiquity_ui": ubiquity_ui,
                "hw_summary": hw_summary,
                "sec_summary": sec_summary,
                "native_services": native_services,
                "lsblk_vda_present": '"vda"' in lsblk_out,
            })
            try:
                install_report = perform_install_and_stage_test_agent(
                    edition, port_fd, port_file, sess,
                    install_mode=install_mode,
                    luks_pass=luks_pass,
                    boot_mode=boot_mode,
                )
            except Exception as exc:
                install_report = {
                    "install_success": False,
                    "install_mode": install_mode,
                    "requested_boot_mode": boot_mode,
                    "reason": "unhandled_install_exception",
                    "error": str(exc),
                    "install_log_tail": capture_log_tail("/var/log/nexus-install.log"),
                }
            install_report["executed"] = True
            send_event(port_fd, "install_done", install_report)

    installed_checks = {}
    persistence = {}
    browser_bench_result = {}
    if mode == "installed":
        root_src = subprocess.run(["findmnt", "-n", "-o", "SOURCE", "/"], capture_output=True, text=True).stdout.strip()
        failed_raw = subprocess.run(["systemctl", "--failed", "--plain", "--no-legend"], capture_output=True, text=True).stdout
        sysd_diag = parse_failed_systemd_units(failed_raw, max_units=15)
        systemd_state = subprocess.run(["systemctl", "is-system-running"], capture_output=True, text=True).stdout.strip() or "unknown"
        err_lines = [
            ln for ln in subprocess.run(["journalctl", "-p", "err", "-b", "--no-pager", "-q"], capture_output=True, text=True).stdout.splitlines()
            if ln.strip()
        ]
        luks_active = root_src.startswith("/dev/mapper/nexus_crypt")
        luks_guide = Path("/usr/local/share/nexus-os/luks-recovery-guide.txt").is_file()
        crypttab_ok = Path("/etc/crypttab").is_file()
        extra_part_preserved = False
        if Path("/dev/vda3").exists() and not luks_active and root_src != "/dev/vda3":
            dmnt = Path("/mnt/nexus-extra-check")
            dmnt.mkdir(parents=True, exist_ok=True)
            if subprocess.run(["mount", "-o", "ro", "/dev/vda3", str(dmnt)], capture_output=True).returncode == 0:
                extra_part_preserved = (dmnt / "preserve-check.txt").is_file()
                subprocess.run(["umount", str(dmnt)], capture_output=True)
        dualboot_efi_preserved = Path("/boot/efi/EFI/Microsoft/Boot/bootmgfw.efi").is_file()
        dualboot_os_part_preserved = False
        if root_src == "/dev/vda3" and Path("/dev/vda2").exists():
            wmnt = Path("/mnt/nexus-win-check")
            wmnt.mkdir(parents=True, exist_ok=True)
            for m_cmd in (["mount", "-o", "ro", "/dev/vda2", str(wmnt)], ["mount", "-t", "ntfs-3g", "-o", "ro", "/dev/vda2", str(wmnt)], ["mount", "-t", "ntfs3", "-o", "ro", "/dev/vda2", str(wmnt)]):
                if subprocess.run(m_cmd, capture_output=True).returncode == 0:
                    dualboot_os_part_preserved = (wmnt / "dualboot-ntfs-marker.txt").is_file() and (wmnt / "Windows/System32/winload.efi").is_file()
                    subprocess.run(["umount", str(wmnt)], capture_output=True)
                    break
        user_failed_units = []
        try:
            uf = run_as_user_capture(sess, ["systemctl", "--user", "--failed", "--no-legend"], timeout=5)
            user_failed_units = [ln.strip() for ln in uf.stdout.splitlines() if ln.strip()]
        except Exception:
            pass
        installed_checks = {
            "root_source": root_src,
            "booted_from_vda": root_src.startswith("/dev/vda") or luks_active,
            "booted_from_luks": luks_active,
            "crypttab_present": crypttab_ok,
            "luks_recovery_guide_present": luks_guide,
            "extra_partition_preserved": extra_part_preserved,
            "dualboot_efi_preserved": dualboot_efi_preserved,
            "dualboot_os_part_preserved": dualboot_os_part_preserved,
            "live_iso_absent": (
                not Path("/rofs").exists()
                and not Path("/run/live/medium/live/filesystem.squashfs").exists()
                and not Path("/lib/live/mount/medium/live/filesystem.squashfs").exists()
                and not Path("/cdrom/casper/filesystem.squashfs").exists()
            ),
            "efi_boot_ok": (
                Path("/boot/efi/EFI/BOOT/BOOTX64.EFI").is_file()
                or Path("/boot/efi/EFI/BOOT/BOOTIA32.EFI").is_file()
                or Path("/boot/efi/EFI/BOOT/BOOTAA64.EFI").is_file()
            ),
            "grub_cfg_ok": Path("/boot/grub/grub.cfg").is_file(),
            "installed_meta_ok": Path("/etc/nexus-installed.json").is_file(),
            "mint_user_absent": not Path("/home/mint").exists(),
            "nexus_firstboot_bin": bool(shutil.which("nexus-firstboot")),
            "nexus_firstboot_autostart": Path("/etc/xdg/autostart/nexus-firstboot.desktop").is_file(),
            "hw_summary": hw_summary,
            "sec_summary": sec_summary,
            "systemd_state": systemd_state,
            "failed_systemd_units": sysd_diag["count"],
            "failed_systemd_units_names": sysd_diag["names"],
            "failed_systemd_units_sample": sysd_diag["sample"],
            "systemd_user_failed_units": len(user_failed_units),
            "systemd_user_failed_sample": redact_log_lines(user_failed_units[:8]),
            "journal_err_count": len(err_lines),
            "journal_err_sample": redact_log_lines(err_lines[:15]),
        }
        persistence = verify_persistence(sess, boot_num, edition)

        if install_browsers and boot_num == 1:
            missing_browsers = [pkg for pkg in ("falkon", "firefox") if not shutil.which(pkg)]
            if missing_browsers:
                apt_opts = ["-o", "Acquire::ForceIPv4=true", "-o", "Acquire::Retries=5", "-o", "Acquire::http::Timeout=30"]
                upd = subprocess.run(["apt-get", *apt_opts, "update"], capture_output=True, text=True, timeout=300)
                bres = subprocess.run(
                    ["apt-get", *apt_opts, "install", "-y", "--no-install-recommends", *missing_browsers],
                    capture_output=True, text=True, timeout=1200,
                )
                installed_checks["apt_update_rc"] = upd.returncode
                installed_checks["browsers_requested"] = missing_browsers
                installed_checks["browsers_installed_rc"] = bres.returncode
                if bres.returncode != 0:
                    installed_checks["browsers_err_tail"] = (bres.stderr or bres.stdout).splitlines()[-10:]
            else:
                installed_checks["browsers_requested"] = []
                installed_checks["browsers_installed_rc"] = 0
            installed_checks["falkon_bin"] = bool(shutil.which("falkon"))
            installed_checks["firefox_bin"] = bool(shutil.which("firefox"))

        if browser_bench:
            bench_path = Path("/usr/local/libexec/nexus-test/nexus-browser-bench.py")
            if bench_path.is_file():
                import importlib.util
                spec = importlib.util.spec_from_file_location("nexus_browser_bench", str(bench_path))
                bmod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(bmod)
                browser_bench_result = bmod.run_browser_suite(
                    sess, port_fd, port_file,
                    send_event=send_event,
                    wait_for_cmd=wait_for_cmd,
                )
            else:
                browser_bench_result = {"error": "nexus-browser-bench.py missing"}

    send_event(port_fd, "complete", {
        "edition": edition,
        "mode": mode,
        "boot_num": boot_num,
        "desktop": desktop_info,
        "apps": app_results,
        "stages": stages,
        "network": net_info,
        "zram_status": json.loads(zram_status) if zram_status.strip().startswith("{") else {},
        "zram_pressure": zram_pressure,
        "installer_preflight": preflight,
        "ubiquity_present": ubiquity_present,
        "ubiquity_ui": ubiquity_ui,
        "install_report": install_report,
        "installed_checks": installed_checks,
        "persistence": persistence,
        "browser_bench": browser_bench_result,
        "hw_summary": hw_summary,
        "sec_summary": sec_summary,
        "update_status": update_status,
        "recovery_diag": recovery_diag,
        "native_services": native_services,
        "lsblk_vda_present": '"vda"' in lsblk_out,
    })

    next_cmd = wait_for_cmd(port_file, "", timeout=20)
    return next_cmd.get("cmd")


def main():
    if not Path(VSERIAL_PATH).exists():
        print("Virtio-serial test port not present; exiting cleanly.", file=sys.stderr)
        return 0

    port_fd = os.open(VSERIAL_PATH, os.O_RDWR)
    port_file = os.fdopen(os.dup(port_fd), "r", encoding="utf-8", errors="replace", buffering=1)
    edition = detect_edition()
    mode = detect_mode()
    boot_num = 0
    if mode == "installed":
        BOOT_COUNTER_FILE.parent.mkdir(parents=True, exist_ok=True)
        if BOOT_COUNTER_FILE.is_file():
            txt = BOOT_COUNTER_FILE.read_text(encoding="utf-8").strip()
            boot_num = int(txt) + 1 if txt.isdigit() else 1
        else:
            boot_num = 1
        BOOT_COUNTER_FILE.write_text(f"{boot_num}\n", encoding="utf-8")

    action = None
    rc = 0
    agent_ctx = {"do_install": False}
    try:
        res = _run_agent(port_fd, port_file, edition, mode, boot_num, agent_ctx=agent_ctx)
        if isinstance(res, int):
            rc = res
        else:
            action = res
    except Exception as exc:
        rc = 1
        try:
            send_event(
                port_fd,
                "complete",
                build_agent_exception_report(
                    edition,
                    mode,
                    boot_num,
                    exc,
                    do_install=bool(agent_ctx.get("do_install")),
                ),
            )
            next_cmd = wait_for_cmd(port_file, "", timeout=20)
            action = next_cmd.get("cmd")
        except Exception:
            pass
    finally:
        try:
            os.close(port_fd)
        except Exception:
            pass
    if action == "reboot":
        subprocess.run(["sync"], check=False, timeout=15)
        subprocess.Popen(["systemctl", "reboot"])
    elif action == "poweroff":
        subprocess.run(["sync"], check=False, timeout=15)
        subprocess.Popen(["systemctl", "poweroff"])
    return rc


if __name__ == "__main__":
    sys.exit(main())
