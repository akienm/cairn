"""windowless_bash — build the GUI-subsystem bash.exe shim, and name where it logs (ticket 016e15f25c8b).

Claude Code's Bash tool on Windows starts Git Bash's console-subsystem bash.exe, and each one
can flash a console window over whatever the box is showing. The shim (windowless_bash.cs beside
this file) is a GUI-subsystem bash.exe: it runs the real bash with CREATE_NO_WINDOW and the
caller's own std handles, inside a kill-on-close Job Object, and returns its exit code.

    from cairn.devices.system_rackmount.tools.windowless_bash.windowless_bash import build, log_path
    exe = build(out_dir)        # -> <out_dir>/bash.exe, compiled by the in-box csc.exe

Pointing Claude Code at the built exe (CLAUDE_CODE_GIT_BASH_PATH in settings.json) is NOT this
tool's act: it waits on a green proof and Akien's yes in session.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

SOURCE = Path(__file__).resolve().with_name("windowless_bash.cs")
CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
LOG_OVERRIDE = "CAIRN_WINDOWLESS_BASH_LOG"
DEFAULT_LOG = Path(".cairn", "devices", "system_rackmount", "0", "tools", "windowless_bash", "0", "commands.log")


class BuildFailed(RuntimeError):
    """csc did not produce the shim; the message carries csc's own words."""


def build(out_dir) -> str:
    """Compile the shim into ``<out_dir>/bash.exe`` with the in-box csc (-target:winexe, the GUI
    subsystem) and return its path. Raises BuildFailed loudly; installs no toolchain."""
    from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
    if not CSC.exists():
        raise BuildFailed(f"no in-box C# compiler at {CSC}")
    out = Path(out_dir) / "bash.exe"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([str(CSC), "/nologo", "/optimize+", "/target:winexe", f"/out:{out}", str(SOURCE)],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL,
                       **windowless_kwargs(given=("stdin", "stdout", "stderr")))
    if r.returncode != 0 or not out.exists():
        raise BuildFailed(f"csc exited {r.returncode}: {(r.stdout + r.stderr).strip()}")
    return str(out)


def log_path(env=None) -> str:
    """Where the shim appends its one JSON line per command: the override if set, else the
    holder's instance-space under USERPROFILE (Law 6). Mirrors LogPath() in the C# source."""
    env = os.environ if env is None else env
    over = env.get(LOG_OVERRIDE)
    if over:
        return over
    return str(Path(env.get("USERPROFILE", "")) / DEFAULT_LOG)
