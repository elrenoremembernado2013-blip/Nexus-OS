# NEXUS Terminal: Ubuntu Bash integration

## Current status

The Terminal app has two honest states:

- **Preview (native bridge disconnected):** a **Terminal preview**, not a shell. It does not launch processes, read the host filesystem, or execute commands. Submitting text in preview mode only reports that the native Bash backend is unavailable. This is intentional: browser JavaScript cannot provide a genuine Ubuntu shell.
- **Connected (native bridge running):** a real **GNU Bash PTY session**, implemented by `linux/mint/nexus-system-bridge.py` (`TerminalSessionManager` — `pty.openpty()` + `/bin/bash -i` as the logged-in, non-root desktop user) and exposed to the UI through the `apps/native-services.js` terminal adapter (`/api/terminal/open|read|write|resize|interrupt|close`).

GNU Bash is the interactive shell for the native NEXUS system. Utilities such as ls, grep, find, apt, and sudo are separate Ubuntu executables, not Bash built-ins.

## Native architecture (implemented)

The UI stays separate from a privileged, narrowly scoped terminal-session service:

1. The NEXUS UI requests a terminal session from the trusted native service (`openSession({ cols, rows })` → `POST /api/terminal/open`).
2. The service starts an interactive Bash process attached to a PTY (pseudo-terminal), using the logged-in desktop user's identity and normal permissions. The bridge refuses to run as root and authenticates requests with the loopback `Origin` check + per-session `X-Nexus-Token`.
3. The service streams PTY output to the UI (polling `GET /api/terminal/read`) and forwards input (`write`), resize (`TIOCSWINSZ` via `/api/terminal/resize`), interrupt, and close events.
4. Session teardown closes the PTY and terminates the child process reliably (`closeSession` → `POST /api/terminal/close`).

The shell is the system Bash executable (`/bin/bash`) in interactive mode. The service defines a controlled working directory and a documented environment. It never runs Bash as root, silently elevates privileges, or exposes a general-purpose host command API to web content.

## Security requirements

- The native service must be part of the trusted NEXUS desktop/runtime, not an API exposed to arbitrary websites.
- Authenticate and authorize every session request against the active desktop user.
- Keep each PTY attached to that user's permissions and filesystem access.
- Do not pass commands through JavaScript eval(), construct shell commands from UI strings, or use a browser-side command interpreter.
- Do not offer a browser-originated arbitrary process-spawn endpoint.
- Apply session limits, clean up abandoned sessions, and close PTYs when the app exits.
- Preserve normal Ubuntu permissions and sudo policy; do not make the shell privileged by default.
- Treat terminal output as text, not trusted HTML.

## Native terminal service contract (implemented)

- `openSession({ cols, rows })` — create an authenticated interactive Bash/PTY session (`POST /api/terminal/open`).
- `write(sessionId, data)` — write terminal input to that session's PTY (`POST /api/terminal/write`).
- `resize(sessionId, cols, rows)` — resize the PTY via `TIOCSWINSZ` (`POST /api/terminal/resize`).
- `interrupt(sessionId)` — send the terminal interrupt signal to the foreground process group (`POST /api/terminal/interrupt`).
- `closeSession(sessionId)` — close the PTY and terminate/reap the child process (`POST /api/terminal/close`).
- Output/event stream — polling `GET /api/terminal/read?sessionId=…` delivering stdout/stderr bytes, exit status, and session errors.

## Validation status

**Automated (runs in `npm test` / `scripts/check-foundation.sh`):**

- `scripts/check-linux-bridge.py` performs a **real end-to-end Bash PTY round-trip** against a live bridge: `open` → `write` (`printf 'HTTP_PTY_PASS\n'`) → poll `read` until the output appears → `close`.
- `scripts/check-phase24-reliability.js` mounts the Terminal UI against a mocked bridge and asserts async session open, output polling, input write, and clean close (`PASS bridge async PTY terminal open, polling output, write, and clean close`).
- The bridge also ships a direct self-test (`nexus-system-bridge.py --bash-check`, `run_bash_pty_self_test()`).

**Not yet run as a documented qualification pass** (do not claim as verified until executed and recorded):

- Bash identity and version (`bash --version`, `$BASH_VERSION`), built-ins, arguments, environment variables, working directory, and exit codes
- Chaining, pipelines, quoting, globbing, and input/output redirection
- History, interactive editing, tab completion, `Ctrl+C`, and `Ctrl+L`
- PTY resize on a live interactive session, long-running process exit, disconnect/cancellation, and abandoned-session cleanup under real load
- Permission boundaries and isolation from untrusted browser origins on a booted physical system

Until those checks run against the native service on a live NEXUS OS system, describe interactive depth as **implemented with automated PTY round-trip coverage, not fully qualified** — never as "Bash-compatible" or complete, and never claim bare-metal validation.
