"""Proof for ticket 016e15f25c8b: Claude Code's Bash tool opens no console window on a Windows
box, through a windowless bash.exe shim held by the system device.

Measured 2026-12-09 on akienlivingroom before the build: driven from a pythonw parent, the bare
C:/Program Files/Git/bin/bash.exe showed 3 ConsoleWindowClass windows over 3 commands. That is
the red tooth 3 is built to see, and the reason a zero from the shim means something.

Tooth 3 SPAWNS VISIBLE CONSOLE WINDOWS on purpose (the bare run). Pass ``--no-spawn`` to skip it
(it reports UNMEASURED, never green); on akienlivingroom it does not run in Akien's evening.

Every tooth binds what the build ADDED at call time, never at import.

    python <this file> [--no-spawn]
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

HERE = Path(__file__).resolve().parents[1]
REAL_BASH = r"C:\Program Files\Git\bin\bash.exe"
N = 4

PROVES = {
    "016e15f25c8b": {
        "1": "build_makes_a_gui_subsystem_bash_exe",
        "2": "the_shim_hands_bytes_and_exit_codes_through",
        "3": "the_bare_bash_shows_a_console_and_the_shim_none",
        "4": "killing_the_shim_kills_its_tree",
        "5": "each_command_logs_one_json_line",
        "6": "the_proof_reaches_temp_only_through_the_scratch_door",
    },
}

# the build tooth reads the charter as text; an edit to it must void this seal
SCANS = ["cairn/devices/system_rackmount/tools/windowless_bash/intention+why.json"]


class Unmeasured(Exception):
    """The tooth cannot run here; that is a state, never a green."""


def _scratch(prefix: str) -> str:
    """Every temp directory this proof uses comes from the scratch door (outcome 6), which
    removes it when the run exits; the proof writes no cleanup of its own."""
    from cairn.tools.scratch.scratch import scratch_dir
    return str(scratch_dir(prefix))


def _wb():
    from cairn.devices.system_rackmount.tools.windowless_bash import windowless_bash as wb
    return wb


def _windows_only():
    if os.name != "nt":
        raise Unmeasured("not a Windows box: the shim is a Windows executable")
    if not os.path.exists(REAL_BASH):
        raise Unmeasured(f"no Git Bash at {REAL_BASH}")


_BUILT: dict = {}


def _shim() -> Path:
    """Build once per run into a scratch dir (the ticket: the proof builds into a scratch dir)."""
    if "exe" not in _BUILT:
        d = _scratch("windowless_bash_proof_")
        _BUILT["dir"] = d
        _BUILT["exe"] = _wb().build(d)
    return Path(_BUILT["exe"])


def _pe_subsystem(path: Path) -> int:
    data = path.read_bytes()
    assert data[:2] == b"MZ", f"{path} is not a PE file"
    pe = int.from_bytes(data[0x3C:0x40], "little")
    assert data[pe:pe + 4] == b"PE\0\0", f"{path} has no PE signature at {pe:#x}"
    return int.from_bytes(data[pe + 0x5C:pe + 0x5E], "little")


# ---- tooth 1 ------------------------------------------------------------------------------------

def build_makes_a_gui_subsystem_bash_exe():
    _windows_only()
    exe = _shim()
    assert exe.name == "bash.exe", f"build() made {exe.name}, not bash.exe"
    assert exe.parent == Path(_BUILT["dir"]), f"build() wrote outside its out_dir: {exe}"
    sub = _pe_subsystem(exe)
    assert sub == 2, f"PE subsystem is {sub}; 2 is GUI, 3 is console (a console subsystem opens a window)"
    # the control: the real Git Bash IS a console program, so the reader is not blind
    assert _pe_subsystem(Path(REAL_BASH)) == 3, "the subsystem reader misreads the real Git Bash"
    charter = json.loads((HERE / "intention+why.json").read_text(encoding="utf-8"))
    assert charter.get("published_by_device") is True, "the charter does not say published_by_device"
    assert charter.get("public_interface") == [
        "cairn.devices.system_rackmount.tools.windowless_bash.windowless_bash"], charter.get("public_interface")


# ---- teeth 2 and 5: one battery of Bash-tool-shaped commands ------------------------------------

def _commands(cwd: str) -> list[dict]:
    """Bash-tool-shaped: quoted args, a cwd, an env var, stdin, stdout and stderr, nonzero exits."""
    return [
        {"args": ["-c", 'echo "two  spaces" \'single q\' "$X"; pwd; exit 0'], "stdin": b""},
        {"args": ["-c", 'cat; echo err-line >&2; exit 7'], "stdin": b"in-line\nsecond\n"},
        {"args": ["-c", 'printf "%s|" "$@"; exit 3', "argv0", "a b", 'q"uote', ""], "stdin": b""},
        {"args": ["-c", 'for i in 1 2 3; do echo $i; done; ls nope-not-here; exit $?'], "stdin": b""},
    ][:N]


def _run(bash: str, cmd: dict, cwd: str, env: dict) -> tuple[int, bytes, bytes]:
    from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
    r = subprocess.run([bash, *cmd["args"]], input=cmd["stdin"], capture_output=True, cwd=cwd,
                       env=env, timeout=60, **windowless_kwargs(given=("stdin", "stdout", "stderr")))
    return r.returncode, r.stdout, r.stderr


_BATTERY: dict = {}


def _battery() -> dict:
    if "rows" in _BATTERY:
        return _BATTERY
    exe = str(_shim())
    work = _scratch("windowless_bash_cwd_")
    log = os.path.join(_scratch("windowless_bash_log_"), "commands.log")
    env = dict(os.environ, X="x-value with space", CAIRN_WINDOWLESS_BASH_LOG=log)
    rows = []
    for cmd in _commands(work):
        rows.append({"cmd": cmd, "bare": _run(REAL_BASH, cmd, work, env), "shim": _run(exe, cmd, work, env)})
    _BATTERY.update(rows=rows, log=log)
    return _BATTERY


def the_shim_hands_bytes_and_exit_codes_through():
    _windows_only()
    rows = _battery()["rows"]
    codes = [r["bare"][0] for r in rows]
    assert codes == [0, 7, 3, 2], f"the bare battery's exit codes moved, so the fixture no longer exercises nonzero exits: {codes}"
    assert any(r["bare"][2] for r in rows) and any(r["bare"][1] for r in rows), "the battery wrote no stdout or no stderr"
    for r in rows:
        assert r["shim"] == r["bare"], (
            f"shim differs from bare Git Bash for {r['cmd']['args']!r}:\n  bare {r['bare']!r}\n  shim {r['shim']!r}")


def each_command_logs_one_json_line():
    _windows_only()
    b = _battery()
    lines = Path(b["log"]).read_text(encoding="utf-8").splitlines()
    assert len(lines) == len(b["rows"]), f"{len(lines)} log lines for {len(b['rows'])} shim commands"
    for line, row in zip(lines, b["rows"]):
        rec = json.loads(line)
        assert set(rec) == {"t", "args", "exit", "ms"}, rec
        assert rec["exit"] == row["shim"][0], (rec, row["shim"][0])
        assert row["cmd"]["args"][1].split(";")[0] in rec["args"].replace('\\"', '"'), (rec["args"], row["cmd"]["args"])
        assert isinstance(rec["ms"], int) and rec["ms"] >= 0, rec
    # the default address is the holder's instance-space (Law 6), and the override wins
    wb = _wb()
    env = dict(os.environ)
    env.pop("CAIRN_WINDOWLESS_BASH_LOG", None)
    want = Path(os.environ["USERPROFILE"]) / ".cairn/devices/system_rackmount/0/tools/windowless_bash/0/commands.log"
    assert Path(wb.log_path(env)) == want, wb.log_path(env)
    assert wb.log_path({"CAIRN_WINDOWLESS_BASH_LOG": "C:/x/y.log", "USERPROFILE": "C:/u"}) == "C:/x/y.log"


# ---- tooth 3: the count of console windows shown ------------------------------------------------

_CONSOLE_CLASSES = {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS"}

_DRIVER = r'''
import json, os, subprocess, sys
bash, out, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
res = []
for i in range(n):
    r = subprocess.run([bash, "-c", 'echo "a b" $X; echo e >&2; cat; exit %d' % (i + 1)],
                       input=b"in\n", capture_output=True, env=dict(os.environ, X="x%d" % i))
    res.append([r.returncode, r.stdout.decode("latin1"), r.stderr.decode("latin1")])
json.dump(res, open(out, "w"))
'''


def _parents() -> dict:
    """pid -> parent pid for every process now running (a Toolhelp32 snapshot)."""
    import ctypes.wintypes as W

    class PE32(ctypes.Structure):
        _fields_ = [("dwSize", W.DWORD), ("cntUsage", W.DWORD), ("th32ProcessID", W.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", W.DWORD),
                    ("cntThreads", W.DWORD), ("th32ParentProcessID", W.DWORD),
                    ("pcPriClassBase", W.LONG), ("dwFlags", W.DWORD), ("szExeFile", W.WCHAR * 260)]
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = W.HANDLE
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    out: dict = {}
    e = PE32()
    e.dwSize = ctypes.sizeof(PE32)
    try:
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out[e.th32ProcessID] = e.th32ParentProcessID
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def _descends(pid: int, root: int, parents: dict) -> bool:
    seen = set()
    while pid and pid not in seen:
        if pid == root:
            return True
        seen.add(pid)
        pid = parents.get(pid, 0)
    return False


def _count_windows(bash: str, n: int) -> tuple[int, list]:
    """Run n commands through ``bash`` from a console-less (pythonw) parent, counting the console
    windows shown by THAT parent's process tree (SetWinEventHook EVENT_OBJECT_SHOW, out of
    context; each window attributed by its owning pid's ancestry at the moment it shows).

    The hook is system-wide, so a window some other process shows meanwhile (the tester, the
    bus, a hook) is seen too; it is attributed and printed as a stray, never counted."""
    import ctypes.wintypes as W
    from cairn.tools.windowless_spawn.windowless_spawn import background_pythonw
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    PROC = ctypes.WINFUNCTYPE(None, W.HANDLE, W.DWORD, W.HWND, W.LONG, W.LONG, W.DWORD, W.DWORD)
    u32.SetWinEventHook.restype = W.HANDLE
    u32.SetWinEventHook.argtypes = [W.DWORD, W.DWORD, W.HMODULE, PROC, W.DWORD, W.DWORD, W.DWORD]
    seen: list = []
    stop, ready = threading.Event(), threading.Event()

    def watch():
        def cb(hook, event, hwnd, obj, child, tid, t):
            if obj != 0 or not hwnd:
                return
            buf = ctypes.create_unicode_buffer(256)
            u32.GetClassNameW(hwnd, buf, 256)
            if buf.value in _CONSOLE_CLASSES:
                pid = W.DWORD()
                u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                seen.append((buf.value, pid.value, _parents()))
        fn = PROC(cb)
        h = u32.SetWinEventHook(0x8002, 0x8002, None, fn, 0, 0, 0)
        ready.set()
        msg = W.MSG()
        while not stop.is_set():
            while u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                u32.TranslateMessage(ctypes.byref(msg))
                u32.DispatchMessageW(ctypes.byref(msg))
            time.sleep(0.01)
        u32.UnhookWinEvent(h)

    d = _scratch("windowless_bash_count_")
    drv, out = os.path.join(d, "drv.py"), os.path.join(d, "out.json")
    Path(drv).write_text(_DRIVER, encoding="utf-8")
    pyw = background_pythonw()
    assert pyw.lower().endswith("pythonw.exe"), f"no pythonw beside {sys.executable}: the parent would own a console"
    th = threading.Thread(target=watch, daemon=True)
    th.start()
    ready.wait(5)
    # deliberately NOT windowless: the parent must be console-less pythonw, like a GUI harness
    p = subprocess.Popen([pyw, drv, bash, out, str(n)])
    p.wait(120)
    time.sleep(0.5)
    stop.set()
    th.join(5)
    ours = [s for s in seen if _descends(s[1], p.pid, s[2])]
    for cls, pid, _ in seen:
        if not any(pid == o[1] for o in ours):
            print(f"    stray {cls} window from pid {pid}, outside the driver's tree: not counted")
    return len(ours), json.loads(Path(out).read_text())


def the_bare_bash_shows_a_console_and_the_shim_none():
    _windows_only()
    if "--no-spawn" in sys.argv:
        raise Unmeasured("--no-spawn: this tooth opens visible console windows (the bare run) and was not asked to")
    bare_n, bare_res = _count_windows(REAL_BASH, 3)
    assert bare_n >= 1, (f"the counter saw {bare_n} console windows for the BARE Git Bash; it is blind here, "
                         "so a zero from the shim would prove nothing")
    shim_n, shim_res = _count_windows(str(_shim()), 3)
    assert shim_res == bare_res, f"output through the shim differs:\n  bare {bare_res}\n  shim {shim_res}"
    assert shim_n == 0, f"the shim showed {shim_n} console windows over 3 commands (bare showed {bare_n})"
    print(f"    windows shown: bare {bare_n}, shim {shim_n}")


# ---- tooth 4: the kill-on-close job ----------------------------------------------------------------

def _alive(pid: int) -> bool:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k32.OpenProcess(0x00100000 | 0x1000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        return k32.WaitForSingleObject(h, 0) == 0x102  # WAIT_TIMEOUT: still running
    finally:
        k32.CloseHandle(h)


def killing_the_shim_kills_its_tree():
    _windows_only()
    from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
    exe = str(_shim())
    env = dict(os.environ, CAIRN_WINDOWLESS_BASH_LOG=os.path.join(_scratch("windowless_bash_kill_"), "c.log"))
    p = subprocess.Popen([exe, "-c", "sleep 120 & cat /proc/$!/winpid; wait"], stdout=subprocess.PIPE,
                         stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
                         **windowless_kwargs(given=("stdin", "stdout", "stderr")))
    line = ""
    try:
        line = p.stdout.readline().decode().strip()
        assert line.isdigit(), f"no grandchild winpid printed: {line!r}"
        grand = int(line)
        assert _alive(grand), f"the grandchild sleep {grand} is not running before the kill"
        p.kill()  # TerminateProcess on the shim alone
        p.wait(10)
        deadline = time.time() + 3
        while _alive(grand) and time.time() < deadline:
            time.sleep(0.1)
        assert not _alive(grand), f"grandchild sleep {grand} outlived the killed shim"
    finally:
        if p.poll() is None:
            p.kill()
        if line.isdigit() and _alive(int(line)):
            subprocess.run(["taskkill", "/F", "/PID", line], capture_output=True,
                           **windowless_kwargs(given=("stdin", "stdout", "stderr")))


def the_proof_reaches_temp_only_through_the_scratch_door():
    """Outcome 6: no line in this tool's proofs reaches the system temp directory bare. It reads
    the scratch tool's public scan, the same one no_proof_reaches_temp_bare runs, over this tool's
    own directory. Runs on any OS."""
    from cairn.tools.scratch.scratch import bare_temp_reach
    named = bare_temp_reach(HERE)
    assert named == [], f"{len(named)} bare temp reach(es) in windowless_bash proofs: {named}"


TEETH = [the_proof_reaches_temp_only_through_the_scratch_door,
         build_makes_a_gui_subsystem_bash_exe,
         the_shim_hands_bytes_and_exit_codes_through,
         each_command_logs_one_json_line,
         killing_the_shim_kills_its_tree,
         the_bare_bash_shows_a_console_and_the_shim_none]


def main() -> int:
    failed = unmeasured = 0
    for t in TEETH:
        try:
            t()
            print(f"  green  {t.__name__}")
        except Unmeasured as e:
            unmeasured += 1
            print(f"  UNMEASURED  {t.__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  RED    {t.__name__}: {type(e).__name__}: {e}")
    print(f"\n{len(TEETH) - failed - unmeasured}/{len(TEETH)} teeth green, {unmeasured} unmeasured")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
