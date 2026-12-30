"""Proof: the heartbeat outlives its caller — asked of the kernel, not read off the flags.

THE FAILURE THIS GRIPS IS MEASURED, TO THE SECOND, ON 2026-08-18:

    14:57:31  the kernel oom-kills the claude binary (2.1.232, 12.4GB, CONSTRAINT_NONE)
    14:57:43  systemd: app-org.kde.konsole-b1d62b21….scope "Failed with result 'oom-kill'"
    14:52:55  ← the ground loop's previous start, from its own diagnostics trail
    14:58:01  ← the next one, and NOTHING between: the heartbeat went down in that scope

``setsid`` detaches a tty. It does not detach a cgroup. The spawn at
the shell launcher superclaude (since retired for ``cairn/devices/cc/superclaude.py``) said "so it outlives this shell and the terminal" in its own
comment and that sentence was true of the tty and false of the terminal, which is the
exact shape of a rule enforced by policy rather than by physics (Law 4).

THE FALSIFIER, verbatim from ticket ``the-heartbeat-outlives-its-caller``: "DONE when the
loop, started through the launcher, sits in a cgroup that is neither the caller's nor a
descendant of it — asked of the kernel, never read off the launcher's flags — AND survives
its caller's entire process tree being killed, with the loop's own trail showing an
unbroken run of beats across that kill, AND the losing-claimant refusal still lands in
~/.cairn/logs/ground_loop_nohup.log rather than only in the journal."

(Superseded in part, 2026-11-13, ticket 64db27776707: the CLAIM's loser no longer refuses loudly. Akien's
Q#93 answer, outline 5.3.5.2.1, is that a second ground loop exits silently, so arm 4 asserts the quiet
exit. The falsifier above is quoted as it was cast; the taken-unit-name refusal still lands in the log.)

HOW THE KILL IS DONE, AND WHY IT IS NOT ``killpg``. The 2026-08-18 kill was a CGROUP kill:
systemd took the scope, and everything in the scope went with it. ``setsid`` already
leaves the caller's process GROUP, so a ``killpg`` would spare the loop today and this
proof would go green against the very defect it exists to catch — the hollow green that
is worse than a red (Law 8). So the caller is killed the way it actually died: every pid
listed in the caller's own ``cgroup.procs``.

AND THE CALLER IS A DISPOSABLE SCOPE THIS PROOF BUILDS. Driving the launcher straight
from a test process would put the spawned loop in the TESTER's cgroup, and killing that
cgroup would kill the session running the proof. Every drive therefore happens inside
``cairn-proof-caller-<n>.scope``, which is what gets killed.

EVERY ARM IS ISOLATED FROM THE LIVE SYSTEM: an isolated ``HOME`` (so the spawned loop
claims its own ``run.lock`` instead of losing to the resident one, and writes its own
liveness, nohup log and boot log), and a per-run unit name via
``SUPERCLAUDE_GROUND_LOOP_UNIT`` so the live ``cairn-ground-loop`` unit is never touched.

    python3 cairn/devices/recovery/proofs/test_ground_loop_survives_its_caller.py     # exit 0 = green
"""

from __future__ import annotations

import json
import os
import re
import signal
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))     # cairn/devices/recovery/proofs -> repo root

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.cgroup.cgroup import cgroup_of  # noqa: E402

# Resolved ONCE, before any arm hands a child a pruned PATH. The prime-directive arm makes
# systemd-run unreachable to the LAUNCHER, and an early version of that arm made it
# unreachable to this proof's own scope wrapper too — the isolation leaking one level up.
SYSTEMD_RUN = shutil.which("systemd-run") or "systemd-run"

REPO = Path(__file__).resolve().parents[4]
SUPERCLAUDE = REPO / "cairn" / "devices" / "cc" / "superclaude.py"

# THE READ IS A TOOL'S AND THE JUDGEMENTS ARE THIS PROOF'S. The read of /proc/*/cgroup berths
# at cairn/tools/cgroup (SOLE_READER below) and is imported; a second spelling here would be
# the corpus growing a second reader, which criterion 7 of the chart forbids. The three
# judgements below — what a cgroup MEANS for the heartbeat's lifetime — lived in the ground
# loop's probe does_the_heartbeat_outlive_its_caller.py until ticket bae622881f03 (2026-09-30)
# cut the loop back to a heartbeat and removed its probes. This proof was their only other
# user, so they came here with their words unchanged. None of them reads a cgroup.
SOLE_READER = REPO / "cairn" / "tools" / "cgroup" / "cgroup.py"

PROVES = {
    "4aafe74aff69": {"1": "exactly one file READS /proc/<pid>/cgroup from python"},
    "64db27776707": {"1": "the losing claimant wrote NOTHING to the nohup log"},
    "a65c57253113": {
        "1": "the hold takes arm four's own taken unit name and parks there",
        "2": "inside a tester run, a unit this proof starts with its own systemd-run carries the run's test id",
        "3": "outside a tester run, and for a scope, the systemd-run argv is unchanged",
    },
}


def is_descendant(inner: str | None, outer: str | None) -> bool:
    """Is ``inner`` the same cgroup as ``outer``, or beneath it? Path containment on the
    unified hierarchy, with the separator forced so ``/a/bc`` is not read as inside
    ``/a/b``. Either side missing is False — an unknown is never a containment."""
    if not inner or not outer:
        return False
    a, b = inner.rstrip("/"), outer.rstrip("/")
    return a == b or a.startswith(b + "/")


def residency(cgroup: str | None) -> dict:
    """What KIND of home this is, and therefore whose lifetime it borrows: ``manager`` for a
    unit systemd forked and owns, ``caller`` for a scope built around processes it did not,
    ``unknown`` when there is nothing to read."""
    if not cgroup:
        return {"leaf": None, "kind": "unreadable", "lifetime": "unknown",
                "under_user_manager": False}
    leaf = cgroup.rstrip("/").rsplit("/", 1)[-1]
    if leaf.endswith(".service"):
        kind, lifetime = "service", "manager"
    elif leaf.endswith(".scope"):
        kind, lifetime = "scope", "caller"
    elif leaf.endswith(".slice") or leaf in ("", "/"):
        kind, lifetime = "slice", "unknown"
    else:
        kind, lifetime = "other", "unknown"
    return {"leaf": leaf, "kind": kind, "lifetime": lifetime,
            "under_user_manager": f"/user@{os.getuid()}.service/" in cgroup + "/"}


def alive(pid: int | None) -> bool:
    return bool(pid) and Path(f"/proc/{pid}").exists()

_SCRATCH = scratch_dir("cairn-proof-heartbeat-")
_UNITS: list[str] = []          # every transient unit this run created, cleaned at the end
_TAG = f"{os.getpid()}"

# The loop's beat record, relative to $HOME so it can be re-rooted onto a fixture home. Spelled
# here, not imported: the record is the ground loop's own (ticket 6208d0a27d6e) and this device
# reaches no other device's code (RULE 1). The ruled cadence is likewise the number, 60 s.
_LIVENESS_TAIL = Path(".cairn/devices/cairn/0/machines/ground_loop/beat.json")
_CADENCE_S = 60.0

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    # The detail goes on its own line (ticket 64db27776707): it carries pids and scratch paths that
    # change every run, and on the tooth's line it made the printed name unmatchable by PROVES.
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail:
        print(f"        — {detail}")
    if not ok:
        FAILURES.append(f"{name}: {detail}")


def _run(*argv: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(_marked(list(argv)), capture_output=True, text=True, timeout=timeout)


def _marked(argv: list[str]) -> list[str]:
    """A unit this proof starts with its OWN systemd-run carries the run's test id (ticket a65c57253113).

    The launcher marks the units it starts (tickets f04d5ef26a48, 2120e74dcf44); this proof's
    stand-ins (the wedges, the direct loser, the taken names) went through bare systemd-run and
    carried nothing, so when a tester timeout killed this proof the run's kill
    (runs.stop_its_units, ticket c64adc092835) could not find them. Measured 2026-12-20 14:00:
    the recovery reseal's inner `cairn test --timeout 25` killed this file after it had started
    cairn-proof-loop-<pid>-4 (`/bin/sleep 60`), and that unit was still loaded when the outer
    tooth looked. Only the mark: no CollectMode, because the wedge-b arm measures a failed unit
    holding its own name. A scope is not marked: it dies with the processes in it. A bare run,
    with no test id, is unchanged."""
    test_id = os.environ.get("CAIRN_TESTER_TEST_ID")
    if not test_id or argv[:1] != ["systemd-run"] or "--scope" in argv:
        return argv
    return [argv[0], f"--setenv=CAIRN_TESTER_TEST_ID={test_id}", *argv[1:]]


# THE RED-FIRST HOLD (ticket a65c57253113). Set by no proof: a person demonstrating the leak sets it
# on the outer run, and the tester hands it down through test_a_unit_a_test_run_starts_is_the_runs'
# inner `cairn test --timeout 25`. With it set, this proof takes arm four's name
# cairn-proof-loop-<pid>-4 first, exactly as arm four does, and parks, so that timeout lands while
# the unit is up every time. Without it the kill lands wherever the run has got to: on 2026-12-20
# arm one ran the full 25 s at 08:55 (green, the leak hidden) and 2 s at 13:59 (red).
HOLD_AT_TAKEN_ENV = "CAIRN_GROUND_LOOP_HOLD_AT_TAKEN"


def _hold_at_taken() -> None:
    taken = f"cairn-proof-loop-{_TAG}-4"
    _UNITS.append(taken)
    _run("systemd-run", "--user", "--unit", taken, "--quiet", "--", "/bin/sleep", "60")
    print(f"    {HOLD_AT_TAKEN_ENV}: took {taken}; parked until the caller's timeout", flush=True)
    time.sleep(600)


# ── ARM 0 — this proof's own units carry the run's test id (ticket a65c57253113) ──

def _argv_sent(call, env: dict[str, str | None]) -> tuple[list[list[str]], list[float]]:
    """Run ``call`` with subprocess.run and time.sleep stood in, under ``env``; return the argvs
    it would have sent and the sleeps it would have taken. Nothing is started: this measures
    what the proof SENDS, which is the whole of the mark (no tooth here starts a unit)."""
    sent: list[list[str]] = []
    slept: list[float] = []
    real_run, real_sleep = subprocess.run, time.sleep
    saved = {k: os.environ.get(k) for k in env}
    units_before = list(_UNITS)
    subprocess.run = lambda argv, *a, **k: (sent.append(list(argv)),
                                            subprocess.CompletedProcess(argv, 0, "", ""))[1]
    time.sleep = lambda s: slept.append(s)
    try:
        for k, v in env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        call()
    finally:
        subprocess.run, time.sleep = real_run, real_sleep
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        _UNITS[:] = units_before
    return sent, slept


def arm_zero_the_mark() -> None:
    # No detail on these teeth's own lines: they are declared in PROVES, and a printed detail
    # joins the tooth's name. What was sent prints on the next line instead.
    taken = f"cairn-proof-loop-{_TAG}-4"
    sent, slept = _argv_sent(_hold_at_taken, {"CAIRN_TESTER_TEST_ID": None})
    check("the hold takes arm four's own taken unit name and parks there",
          len(sent) == 1 and sent[0][:1] == ["systemd-run"] and taken in sent[0]
          and "--scope" not in sent[0] and bool(slept) and max(slept) >= 60)
    print(f"    hold sent {sent}, slept {slept}")

    unit = ["systemd-run", "--user", "--unit", f"cairn-proof-mark-{_TAG}", "--quiet", "--", "/bin/true"]
    scope = ["systemd-run", "--user", "--scope", "--quiet", "--", "/bin/true"]
    tid = f"a65c-mark-{_TAG}"
    inside, _ = _argv_sent(lambda: _run(*unit), {"CAIRN_TESTER_TEST_ID": tid})
    check("inside a tester run, a unit this proof starts with its own systemd-run carries the run's test id",
          len(inside) == 1 and f"--setenv=CAIRN_TESTER_TEST_ID={tid}" in inside[0])
    print(f"    inside a run: {inside}")

    bare, _ = _argv_sent(lambda: _run(*unit), {"CAIRN_TESTER_TEST_ID": None})
    scoped, _ = _argv_sent(lambda: _run(*scope), {"CAIRN_TESTER_TEST_ID": tid})
    check("outside a tester run, and for a scope, the systemd-run argv is unchanged",
          bare == [unit] and scoped == [scope])
    print(f"    bare: {bare}; scope inside a run: {scoped}")


def _unit(kind: str, n: int) -> str:
    name = f"cairn-proof-{kind}-{_TAG}-{n}"
    _UNITS.append(name)
    return name


# systemd's own TimeoutStopSec is 90s: `systemctl stop` waits that long, SIGKILLs, and only
# THEN returns. So any cleanup timeout under ~95s is a proof that can fail on its own
# housekeeping instead of on the thing under test — which is what happened on 2026-09-08,
# when 20s here raised TimeoutExpired out of the `finally:` and replaced every tooth's
# verdict with a traceback. The stop itself is now sub-second (test_stop_is_prompt.py), and
# this number is not the fix for that; it is the number that stops the cleanup from ever
# being the reporter of a defect that isn't its own.
_CLEANUP_TIMEOUT_S = 120


def _cleanup_units() -> None:
    """Best-effort, and LOUD about what it could not do — never fatal.

    CLEANUP MUST NOT BE ABLE TO EAT THE VERDICT (Law 7: loud at a diagnostic surface, and a
    proof's stdout is the most diagnostic surface it has). This runs in a `finally:`, so an
    exception raised here outranks every PASS and FAIL already computed and hands the caller
    a traceback where a verdict belongs. A stop that times out is a real finding — it is
    recorded as one, in FAILURES, where it will be read — and the run still reports.
    """
    for name in _UNITS:
        for kind in ("service", "scope"):
            for verb in ("stop", "reset-failed"):
                try:
                    _run("systemctl", "--user", verb, f"{name}.{kind}",
                         timeout=_CLEANUP_TIMEOUT_S)
                except (subprocess.TimeoutExpired, OSError) as exc:
                    check(f"cleanup: `systemctl --user {verb} {name}.{kind}` completed",
                          False, f"{type(exc).__name__}: {exc}")


def _cleanup_strays() -> int:
    """Kill any loop this run started that is not in a unit — the last sweep, by HOME.

    STOPPING THE UNITS IS NOT CLEANING UP, and that gap is measured rather than imagined.
    On 2026-08-18 the sibling A/B harness cleaned up with ``systemctl stop <unit>`` and leaked
    **14 ground loops** into the caller's own cgroup at ~64% of a core each (load average 18.7;
    the session scope fell 2.1G -> 454M when they were killed). The reason is the very defect
    under test here: the launcher's setsid fall-through creates NO unit, so there is no name to
    stop, and setsid leaves the loop in the caller's cgroup rather than anywhere findable.

    ``Drive.stop`` already covers the ordinary path twice (it kills the caller's whole cgroup,
    and it kills the pid in the liveness record). This is the sweep for what neither catches:
    a loop spawned but not yet far enough along to have written a liveness record when its
    drive was torn down. HOME is the identity, because every drive is handed an isolated one
    under ``_SCRATCH`` — so this can only ever match a process this run started.
    """
    killed = 0
    for pid_dir in Path("/proc").iterdir():
        if not pid_dir.name.isdigit():
            continue
        try:
            cmd = (pid_dir / "cmdline").read_bytes()
            env_blob = (pid_dir / "environ").read_bytes()
        except OSError:
            continue
        if b"cairn.devices.cairn.machines.ground_loop" not in cmd:
            continue
        if f"HOME={_SCRATCH}".encode() not in env_blob:
            continue
        try:
            os.kill(int(pid_dir.name), signal.SIGKILL)
            killed += 1
        except OSError:
            pass
    if killed:
        print(f"    swept {killed} stray loop(s) that no unit name could have reached")
    return killed


# ── the isolated world one drive of the launcher runs in ─────────────────────

_STAND_IN = """#!/usr/bin/env bash
echo "STAND_IN_REACHED argv=$*"
sleep %d
"""


def _path_without_systemd_run() -> str:
    """A PATH that has everything EXCEPT systemd-run, built once as a directory of symlinks.

    THE OBVIOUS SPELLING IS WRONG AND IT WAS MEASURED WRONG (take 2 of this proof, 16:20):
    dropping every PATH entry that contains ``systemd-run`` drops ``/usr/bin`` — and on this
    host ``/bin`` is a symlink to it — which leaves the launcher without ``script``, ``sed``,
    ``python3`` or anything else. The arm then fails for "no such file or directory" and
    reads exactly like the defect it was meant to measure. Isolation that removes the world
    is not isolation; it is a broken fixture wearing a red.

    So: one directory, one symlink per executable name on the real PATH, ``systemd-run``
    (and its siblings that would smuggle it back in) simply never linked.
    """
    shim = _SCRATCH / "path-without-systemd-run"
    shim.mkdir(exist_ok=True)
    withheld = {"systemd-run", "systemd-notify"}
    if not any(shim.iterdir()):
        for d in os.environ.get("PATH", "").split(":"):
            src = Path(d)
            if not src.is_dir():
                continue
            for entry in src.iterdir():
                if entry.name in withheld or (shim / entry.name).exists():
                    continue
                try:
                    (shim / entry.name).symlink_to(entry)
                except OSError:
                    pass
    # The withholding is a claim, so it is measured rather than asserted.
    assert shutil.which("systemd-run", path=str(shim)) is None, "the shim still reaches systemd-run"
    assert shutil.which("script", path=str(shim)), "the shim lost the rest of the world"
    return str(shim)


class Drive:
    """One end-to-end drive of the REAL launcher inside its own disposable caller scope."""

    def __init__(self, n: int, *, hold_s: int = 90, env_extra: dict[str, str] | None = None,
                 strip_systemd_run: bool = False, home: Path | None = None):
        self.n = n
        self.home = Path(home) if home is not None else (_SCRATCH / f"home-{n}")
        (self.home / ".cairn" / "logs").mkdir(parents=True, exist_ok=True)
        self.scope = _unit("caller", n) + ".scope"
        self.loop_unit = f"cairn-proof-loop-{_TAG}-{n}"
        _UNITS.append(self.loop_unit)
        self.stand_in = _SCRATCH / f"claude-stand-in-{n}"
        self.stand_in.write_text(_STAND_IN % hold_s)
        self.stand_in.chmod(0o755)
        self.out = _SCRATCH / f"drive-{n}.out"

        env = dict(os.environ)
        env["HOME"] = str(self.home)
        env["CLAUDE_BIN"] = str(self.stand_in)
        env["CAIRN_BOOT_LOG"] = str(self.home / ".cairn" / "logs" / "boot")
        env["CAIRN_LOGTARGET"] = env["CAIRN_BOOT_LOG"]
        # The launcher must not build a SECOND scope around the stand-in: the caller's
        # cgroup has to be one thing this proof can kill whole.
        env["SUPERCLAUDE_NO_SCOPE"] = "1"
        env["SUPERCLAUDE_GROUND_LOOP_UNIT"] = self.loop_unit
        # THE WEB UNIT TOO. The launcher starts the web server under a fixed unit name whenever
        # port 80 is free, and a proof that isolates only the loop's name leaves that one live.
        # MEASURED 2026-09-13: the operator's cairn-web-server.service was down (a wiring bug),
        # port 80 was free, and this proof's launcher started the REAL-named unit with HOME
        # pointed into this scratch tree — StandardOutput=append:/tmp/cairn-proof-heartbeat-*/
        # home-2/.cairn/logs/web_server.log. When the scratch tree was swept, every later start
        # of the operator's unit died 209/STDOUT before python ran. A proof may not leave a
        # unit in the live manager that outlives its own scratch.
        self.web_unit = f"cairn-proof-web-{_TAG}-{n}"
        _UNITS.append(self.web_unit)
        env["SUPERCLAUDE_WEB_UNIT"] = self.web_unit
        if strip_systemd_run:
            # The prime-directive arm: make systemd-run genuinely unreachable rather than
            # asking the launcher to pretend it is.
            env["PATH"] = _path_without_systemd_run()
        env.update(env_extra or {})
        self.env = env
        self.proc: subprocess.Popen | None = None

    def start(self) -> None:
        cmd = f"{sys.executable} {SUPERCLAUDE} --no-preflight"
        fh = self.out.open("w")
        self.proc = subprocess.Popen(
            [SYSTEMD_RUN, "--user", "--scope", "--quiet", "--unit", self.scope,
             "--", "script", "-qec", cmd, "/dev/null"],
            stdout=fh, stderr=subprocess.STDOUT, env=self.env, cwd=str(REPO),
            start_new_session=True,
        )

    # — what the drive lets us read —

    @property
    def liveness(self) -> Path:
        # The beat record under the fixture's HOME. Spelled once, at _LIVENESS_TAIL: on
        # 2026-09-08 a stale spelling here (the address from before the loop became a machine
        # of the cairn device) red'd two teeth on a working heartbeat, so the tail lives in
        # one place and the ground loop's own proofs pin the record's name (beat.json).
        return self.home / _LIVENESS_TAIL

    @property
    def nohup(self) -> Path:
        return self.home / ".cairn" / "logs" / "ground_loop_nohup.log"

    @property
    def boot(self) -> Path:
        return self.home / ".cairn" / "logs" / "boot"

    def text(self) -> str:
        return self.out.read_text(errors="replace") if self.out.exists() else ""

    def caller_cgroup(self) -> str | None:
        return cgroup_of(self.proc.pid) if self.proc else None

    def wait_for_stand_in(self, timeout: float = 45) -> bool:
        end = time.time() + timeout
        while time.time() < end:
            if "STAND_IN_REACHED" in self.text():
                return True
            time.sleep(0.3)
        return False

    def wait_for_loop(self, timeout: float = 90) -> dict | None:
        end = time.time() + timeout
        while time.time() < end:
            try:
                return json.loads(self.liveness.read_text())
            except (OSError, ValueError):
                time.sleep(0.5)
        return None

    def kill_the_caller(self) -> list[int]:
        """Kill the caller the way it actually died: everything the caller's cgroup holds."""
        cg = self.caller_cgroup()
        killed: list[int] = []
        # THE SAFETY INTERLOCK, and it is not paranoia — it is the difference between this
        # proof and a proof that kills the session running it. If the disposable scope was
        # never created, the caller's cgroup IS the tester's cgroup, and the cgroup-wide
        # kill below would take this process, its terminal and everything beside it. So the
        # kill happens only into a cgroup whose leaf is the scope THIS drive asked for.
        if cg and cg.rstrip("/").rsplit("/", 1)[-1] != self.scope:
            print(f"    REFUSING the cgroup kill: caller sits in {cg!r}, not {self.scope!r}")
            cg = None
        if cg:
            procs = Path("/sys/fs/cgroup") / cg.lstrip("/") / "cgroup.procs"
            try:
                for line in procs.read_text().split():
                    pid = int(line)
                    if pid == os.getpid():
                        continue
                    os.kill(pid, signal.SIGKILL)
                    killed.append(pid)
            except (OSError, ValueError):
                pass
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
            except OSError:
                pass
        return killed

    def stop(self) -> None:
        self.kill_the_caller()
        _run("systemctl", "--user", "stop", self.loop_unit + ".service", timeout=20)
        try:
            rec = json.loads(self.liveness.read_text())
            if alive(rec.get("pid")):
                os.kill(rec["pid"], signal.SIGKILL)
        except (OSError, ValueError, KeyError):
            pass


# ── ARM 1+2 — the cgroup, and the survival ──────────────────────────────────

def arms_one_and_two() -> None:
    print("\nRESIDENCY AND SURVIVAL — the real launcher, a disposable caller, and the kernel")
    d = Drive(1)
    try:
        d.start()
        check("the launch reaches the binary at all (the prime directive)",
              d.wait_for_stand_in(), f"pty output: {d.text()[-300:]!r}")

        rec = d.wait_for_loop()
        check("a ground loop actually started and wrote its liveness record",
              bool(rec and rec.get("pid")), f"at {d.liveness}: {rec}")
        if not (rec and rec.get("pid")):
            return
        loop_pid = rec["pid"]
        loop_cg, caller_cg = cgroup_of(loop_pid), d.caller_cgroup()
        print(f"    loop pid {loop_pid}  cgroup {loop_cg}")
        print(f"    caller   {d.proc.pid}  cgroup {caller_cg}")

        check("the loop's cgroup is NOT the caller's, and not a descendant of it",
              bool(loop_cg) and not is_descendant(loop_cg, caller_cg),
              f"loop={loop_cg} caller={caller_cg}")
        res = residency(loop_cg)
        check("the loop sits in a unit the user manager OWNS, not a caller's scope",
              res["lifetime"] == "manager", f"{res}")

        # THE OPERATOR'S UNIT IS NOT THIS PROOF'S TO TOUCH. The launcher also starts the web
        # server, and it will under whatever name it is handed — so ask the live manager what
        # cairn-web-server.service logs to, and refuse any answer inside this run's scratch.
        # (Measured 2026-09-13: it answered /tmp/cairn-proof-heartbeat-*/home-2/..., and the
        # operator's server died 209/STDOUT on every start once that tree was swept.)
        shown = _run("systemctl", "--user", "show", "cairn-web-server.service",
                     "-p", "StandardOutput", "-p", "StandardError", timeout=20).stdout
        check("the launch left the operator's cairn-web-server unit alone",
              str(_SCRATCH) not in shown, f"live unit now logs to: {shown.strip()!r}")

        beats_before = (rec.get("state") or {}).get("beats")
        killed = d.kill_the_caller()
        print(f"    killed the caller's whole cgroup: {killed}")
        time.sleep(2)
        check("the loop is still alive after its caller's entire cgroup was killed",
              alive(loop_pid), f"pid {loop_pid}")

        # The trail, not the process table: a live pid could be a wedged one.
        # THE WINDOW IS A CADENCE PLUS A WHOLE BEAT, AND THE 60 IT REPLACES WAS NEITHER.
        # This tooth's claim is CONTINUATION — the loop keeps beating over its caller's
        # grave — and a hardcoded 60 quietly turned it into a LATENCY claim against a
        # number that was true when the beat was cheap and stopped being true when it was
        # not. Measured 2026-09-08 on the live loop: beat 1 at 19:21:19, beat 7 at
        # 19:30:03 — 87.3s per cycle, because a cycle is CADENCE_S of sleep PLUS the beat
        # itself (23.7s at the time of commit 38483e7). A 60s window therefore could not
        # see a second beat no matter how healthy the loop was, and it red'd a working
        # heartbeat. Cadence is imported rather than re-spelled so the bound moves when
        # the ruled cadence does; the multiplier is the beat's own room. Timing proper is
        # measured where it belongs — the_beat_stays_inside_its_cadence probe — and this
        # tooth is not the place to re-derive it.
        advanced, seen = False, None
        end = time.time() + 3 * _CADENCE_S
        while time.time() < end and not advanced:
            try:
                now = json.loads(d.liveness.read_text())
                seen = (now.get("state") or {}).get("beats")
                advanced = seen is not None and beats_before is not None and seen > beats_before
            except (OSError, ValueError):
                pass
            if not advanced:
                time.sleep(1)
        check("and its own trail shows beats CONTINUING across the kill",
              advanced, f"beats before={beats_before} after={seen}")
    finally:
        d.stop()


# ── ARM 3 — the unit name cannot wedge ──────────────────────────────────────

def arm_three_the_wedge() -> None:
    print("\nTHE WEDGE — a losing launch must not lock the unit name against every later one")
    print("    (a nonzero exit leaves a transient unit loaded in `failed` state, holding its own name.")
    print("     The singleton loser exited 3 until b38af5fd1852 and now exits 0, and superclaude no longer")
    print("     passes SuccessExitStatus=3 (ticket 15e64f9fe960); this arm still measures systemd's own")
    print("     behaviour for exit 3 under that flag, on a stand-in command, not the launcher's setting)")

    a = _unit("wedge-a", 1)
    _run("systemd-run", "--user", "--unit", a, "--quiet",
         "-p", "SuccessExitStatus=3", "--", "/bin/bash", "-c", "exit 3")
    time.sleep(1.5)
    failed = _run("systemctl", "--user", "is-failed", f"{a}.service")
    check("exit 3 under SuccessExitStatus=3 is not a failure",
          failed.returncode != 0, f"is-failed rc={failed.returncode} out={failed.stdout.strip()!r}")
    again = _run("systemd-run", "--user", "--unit", a, "--quiet",
                 "-p", "SuccessExitStatus=3", "--", "/bin/bash", "-c", "exit 3")
    check("and the name is free for the next launch", again.returncode == 0,
          f"rc={again.returncode} err={again.stderr.strip()!r}")
    time.sleep(1.5)

    b = _unit("wedge-b", 2)
    _run("systemd-run", "--user", "--unit", b, "--quiet", "--", "/bin/bash", "-c", "exit 9")
    time.sleep(1.5)
    blocked = _run("systemd-run", "--user", "--unit", b, "--quiet", "--", "/bin/true")
    check("a genuinely crashed unit DOES block its own name (why the clear is needed)",
          blocked.returncode != 0, f"rc={blocked.returncode} err={blocked.stderr.strip()!r}")
    cleared = _run("systemctl", "--user", "reset-failed", f"{b}.service")
    after = _run("systemd-run", "--user", "--unit", b, "--quiet", "--", "/bin/true")
    check("and a blind reset-failed frees it", after.returncode == 0,
          f"reset rc={cleared.returncode} restart rc={after.returncode} err={after.stderr.strip()!r}")

    c = _unit("wedge-c", 3)
    _run("systemd-run", "--user", "--unit", c, "--quiet", "--", "/bin/sleep", "120")
    time.sleep(1.5)
    before = _run("systemctl", "--user", "show", "-p", "MainPID", "--value", f"{c}.service")
    _run("systemctl", "--user", "reset-failed", f"{c}.service")
    time.sleep(0.5)
    now = _run("systemctl", "--user", "show", "-p", "MainPID", "--value", f"{c}.service")
    active = _run("systemctl", "--user", "is-active", f"{c}.service")
    check("reset-failed fired blind at a LIVE unit disturbs nothing",
          before.stdout.strip() == now.stdout.strip() and before.stdout.strip() not in ("", "0")
          and active.stdout.strip() == "active",
          f"MainPID {before.stdout.strip()!r} -> {now.stdout.strip()!r}, is-active={active.stdout.strip()!r}")
    _run("systemctl", "--user", "stop", f"{c}.service")


# ── ARM 4 — the refusal stays legible where a human reads it ────────────────

def arm_four_legibility() -> None:
    print("\nLEGIBILITY — a losing claimant is quiet; a taken unit NAME still lands in the nohup log")
    d = Drive(2, hold_s=45)
    try:
        d.start()
        d.wait_for_stand_in()
        rec = d.wait_for_loop()
        if not (rec and rec.get("pid")):
            check("a first loop is up so a second can lose to it", False, f"{rec}")
            return
        check("a first loop is up so a second can lose to it", True, f"pid {rec['pid']}")

        before = d.nohup.stat().st_size if d.nohup.exists() else -1
        second = Drive(3, hold_s=8, home=d.home)
        second.loop_unit = f"cairn-proof-loop-{_TAG}-3"
        second.env["SUPERCLAUDE_GROUND_LOOP_UNIT"] = second.loop_unit
        _UNITS.append(second.loop_unit)
        second.start()
        second.wait_for_stand_in()
        time.sleep(8)
        after = d.nohup.stat().st_size if d.nohup.exists() else -1
        text = d.nohup.read_text(errors="replace") if d.nohup.exists() else ""
        # THE LOSER IS QUIET (Akien 2026-11-13, Q#93, outline 5.3.5.2.1: "if i try and run ground
        # loop and it's already running it should exit silently"; ticket b38af5fd1852 made it so,
        # and ticket 64db27776707 brought this arm into line). It used to assert a LOUD refusal
        # that landed in the nohup log (ticket 0d16e513ff26 arm 2); the arm is kept and now
        # asserts the quiet exit: nothing written, an exit status of 0 asked of systemd-run --wait,
        # and the survivor still holding the claim.
        # THE LOSER'S EXIT STATUS IS ASKED OF systemd-run --wait, NOT READ FROM THE UNIT OR THE JOURNAL.
        # Measured 2026-11-13 on the Dell (akienasus): the unit the LAUNCHER starts is collected on exit
        # (CollectMode=inactive-or-failed inside a tester run) and `-p SuccessExitStatus=3` hid the old loud 3
        # from its state, and `journalctl --user -u <unit>` held only Started/Stopping lines, never the exit.
        # The launcher owns that unit's start, so this arm starts ONE MORE loser itself, directly, against the
        # survivor's home: `systemd-run --user --wait` blocks until it ends and reports the service's own exit
        # status. The status line it prints must be there: if it is not, the check below FAILS, because a tooth
        # that cannot see the exit status must not pass (Law 8). The launcher-started loser above still carries
        # the silence and the survivor checks; this one carries the exit status.
        direct_unit = f"cairn-proof-loop-{_TAG}-5"
        _UNITS.append(direct_unit)
        direct = _run("systemd-run", "--user", "--wait", "--collect", "--unit", direct_unit,
                      f"--setenv=HOME={d.home}", f"--setenv=PATH={os.environ.get('PATH', '')}",
                      f"--setenv=PYTHONPATH={REPO}", "--working-directory", str(REPO),
                      "-p", f"StandardOutput=append:{d.nohup}", "-p", f"StandardError=append:{d.nohup}",
                      "--", "python3", "-m", "cairn.devices.cairn.machines.ground_loop", timeout=90)
        direct_text = (direct.stdout or "") + (direct.stderr or "")
        exited = re.findall(r"code=(\w+)[,/ ]+status=(\d+)", direct_text)
        after_direct = d.nohup.stat().st_size if d.nohup.exists() else -1
        survivor = None
        try:
            survivor = json.loads(d.liveness.read_text()).get("pid")
        except (OSError, ValueError):
            pass
        second.stop()
        # SIZE FIRST, ALWAYS: the byte witness is what makes "wrote nothing" mean something. A
        # check on the text alone would pass on whatever the FIRST loop wrote.
        check("the losing claimant wrote NOTHING to the nohup log",
              after == before >= 0, f"{before} -> {after} bytes at {d.nohup}; tail: {text[-200:]!r}")
        check("and the directly started loser wrote NOTHING either",
              after_direct == after, f"{after} -> {after_direct} bytes at {d.nohup}")
        check("and the losing claimant's exit status is OBSERVABLE from systemd-run --wait (else this tooth is blind)",
              bool(exited), f"systemd-run rc={direct.returncode}, printed {direct_text[-400:]!r}")
        check("and the losing claimant exited 0 — not the old loud 3",
              direct.returncode == 0 and bool(exited) and all(code == "exited" and status == "0" for code, status in exited),
              f"systemd-run rc={direct.returncode}, exits seen: {exited}")
        check("and the survivor keeps the claim: the first loop is alive and still the beat record's pid",
              alive(rec["pid"]) and survivor == rec["pid"], f"first {rec['pid']}, record names {survivor}, "
              f"alive={alive(rec['pid'])}")

        # The name's refusal: pre-take the unit, then launch. systemd-run's own complaint
        # must reach the same file, or a launch that started nothing looks identical to one
        # that started something.
        taken = f"cairn-proof-loop-{_TAG}-4"
        _UNITS.append(taken)
        _run("systemd-run", "--user", "--unit", taken, "--quiet", "--", "/bin/sleep", "60")
        time.sleep(1)
        before2 = d.nohup.stat().st_size
        third = Drive(4, hold_s=8, home=d.home)
        third.loop_unit = taken
        third.env["SUPERCLAUDE_GROUND_LOOP_UNIT"] = taken
        third.start()
        third.wait_for_stand_in()
        time.sleep(4)
        after2 = d.nohup.stat().st_size
        tail = d.nohup.read_text(errors="replace")[before2:]
        third.stop()
        _run("systemctl", "--user", "stop", f"{taken}.service")
        check("a taken unit name also writes its refusal to the nohup log",
              after2 > before2 and bool(re.search(r"(?i)already|loaded|fragment|unit", tail)),
              f"{before2} -> {after2} bytes; tail={tail[-300:]!r}")
    finally:
        d.stop()


# ── ARM 5 — the prime directive outranks every bit of this ──────────────────

def arm_five_the_directive() -> None:
    print("\nTHE PRIME DIRECTIVE — from parse to exec, nothing may abort the launch")

    d = Drive(5, hold_s=6, strip_systemd_run=True)
    try:
        d.start()
        check("systemd-run unreachable: the launch still reaches the binary",
              d.wait_for_stand_in(), f"pty output: {d.text()[-300:]!r}")
        boot = d.boot.read_text(errors="replace") if d.boot.exists() else ""
        check("and the boot log carries the exec line",
              "exec:" in boot, f"boot log: {boot.strip()[-200:]!r}")
        check("and it SAYS which ground-loop path it took (Law 7 at a diagnostic surface)",
              "ground_loop:" in boot,
              next((l for l in boot.splitlines() if "ground_loop" in l), "<no ground_loop line>"))
    finally:
        d.stop()

    taken = f"cairn-proof-loop-{_TAG}-6"
    _UNITS.append(taken)
    _run("systemd-run", "--user", "--unit", taken, "--quiet", "--", "/bin/sleep", "60")
    e = Drive(6, hold_s=6)
    e.loop_unit = taken
    e.env["SUPERCLAUDE_GROUND_LOOP_UNIT"] = taken
    try:
        e.start()
        check("unit name already taken: the launch still reaches the binary",
              e.wait_for_stand_in(), f"pty output: {e.text()[-300:]!r}")
    finally:
        e.stop()
        _run("systemctl", "--user", "stop", f"{taken}.service")

    dry = subprocess.run([sys.executable, str(SUPERCLAUDE), "--dry-run", "--no-preflight"],
                         capture_output=True, text=True, timeout=60, cwd=str(REPO),
                         env={**os.environ, "CAIRN_BOOT_LOG": str(_SCRATCH / "dry-boot")})
    check("--dry-run still exits 0, prints its exec line and starts nothing",
          dry.returncode == 0 and "exec " in dry.stdout, f"rc={dry.returncode}")


# ── ARM 6 — one reader of /proc/*/cgroup in the whole corpus ────────────────

# EVERY MENTION OF THE PATH THAT IS NOT A PYTHON READ OF IT, DECLARED BY NAME WITH ITS
# REASON. A census that silently narrowed to "python reads" would go green while a second
# reader sat in a bash string three files away, which is the whole-record-substring shape of
# a check that passes for the wrong reason. So the census counts BOTH, and the second count
# is compared against this dict — a new entry anywhere reds until it is named here.
_DECLARED_MENTIONS = {
    "cairn/devices/cc/proofs/test_superclaude_memory_scope.py":
        "a bash one-liner (`cut -d: -f3 /proc/self/cgroup`) inside the stand-in that REPLACES "
        "the claude binary — it runs as the launched process, reporting its own cgroup from "
        "inside a scope this proof cannot enter, and it cannot import a python probe",
    "cairn/devices/recovery/proofs/test_ground_loop_survives_its_caller.py":
        "this file: prose in the docstring and the census pattern itself; the read it uses "
        "is the tool's, imported at the top and asserted by the next check",
}


def arm_six_one_reader() -> None:
    print("\nONE READER — the cgroup parse exists once, and both consumers import it")
    hits = _run("grep", "-rn", "--include=*.py", r"/proc/[^\"']*cgroup", str(REPO)).stdout
    reads: set[str] = set()          # a python read: the path AND a call that opens it
    mentions: set[str] = set()       # everything else that spells the path at all
    for line in hits.splitlines():
        if not line.strip():
            continue
        path, _, text = line.split(":", 2)
        rel = str(Path(path).resolve().relative_to(REPO))
        (reads if re.search(r"read_text\(|open\(|readlines\(", text) else mentions).add(rel)
    mentions -= reads

    # THE TOOL'S OWN PROOF IS THE ONE SANCTIONED SECOND READER, and it is sanctioned by
    # NAME rather than by a pattern: it opens the file with its own eyes to check the tool
    # against the kernel, and a proof that took the module's word for it would be the
    # hollow floor Law 8 exists to refuse. Anything else that reads is a finding.
    sole_rel = str(SOLE_READER.resolve().relative_to(REPO))
    tool_proof = "cairn/tools/cgroup/proofs/test_cgroup.py"
    check("the tool's own proof still reads the kernel directly (it must not go hollow)",
          tool_proof in reads, f"readers: {sorted(reads)}")
    # No detail on this tooth's own line: it is declared in PROVES (ticket 4aafe74aff69), and a
    # printed detail joins the tooth's name, so the declared name could never match. The
    # readers print on the next line instead.
    check("exactly one file READS /proc/<pid>/cgroup from python",
          reads - {tool_proof} == {sole_rel})
    print(f"    readers: {sorted(reads)}")

    undeclared = sorted(m for m in mentions if m not in _DECLARED_MENTIONS)
    check("and every other mention of the path is declared with its reason",
          not undeclared, f"undeclared: {undeclared}")
    stale = sorted(d for d in _DECLARED_MENTIONS if d not in mentions and d not in reads)
    check("no declared exemption has gone stale (it would be a licence nothing uses)",
          not stale, f"stale: {stale}")
    for m in sorted(mentions):
        print(f"    declared, not a python read: {m}")
        print(f"      because {_DECLARED_MENTIONS.get(m, '<UNDECLARED>')}")

    proof_src = Path(__file__).read_text()
    check("and this proof reaches the read by importing the tool, not by re-spelling it",
          "from cairn.tools.cgroup.cgroup import cgroup_of" in proof_src)


def main() -> int:
    if not SUPERCLAUDE.exists():
        print(f"RED: no launcher at {SUPERCLAUDE}")
        return 1
    if _run("systemd-run", "--user", "--scope", "--quiet", "--", "true").returncode != 0:
        # Not a skip dressed as green (Law 9): this host is the one the incident happened on.
        print("RED: `systemd-run --user --scope` does not work here — the residency this")
        print("     proof grips cannot exist on this host, and that is a finding, not a skip.")
        return 1
    if not Path("/sys/fs/cgroup/cgroup.controllers").exists():
        print("RED: no cgroup v2 unified hierarchy — the reading this proof takes does not exist")
        return 1

    print(f"the heartbeat outlives its caller — scratch at {_SCRATCH}")
    try:
        arm_zero_the_mark()
        if os.environ.get(HOLD_AT_TAKEN_ENV):
            _hold_at_taken()
        arms_one_and_two()
        arm_three_the_wedge()
        arm_four_legibility()
        arm_five_the_directive()
        arm_six_one_reader()
    finally:
        _cleanup_units()
        _cleanup_strays()

    print()
    if FAILURES:
        print(f"RED — {len(FAILURES)} failure(s):")
        for f in FAILURES:
            print(f"  - {f}")
        return 1
    print("GREEN — the heartbeat is the manager's, and it kept beating over its caller's grave.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
