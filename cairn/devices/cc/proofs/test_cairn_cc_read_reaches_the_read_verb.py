"""Proof for ticket aafeb3a4fafa — `cairn cc read` reaches cc's read verb.

Measured 2026-12-16 on akiendelllinux, right after 0319b5806020 PROVED: `bin/cc read all` read 3,237
certifications, but `cairn cc read 1` answered "cairn cc: no such verb 'read' — root verbs: list show
get stop start settings help" (rc 2). bin/cairn.py runs a word as a script only when the instance bin
holds a script of that name; any other word goes to the bus resolver. cc's class bin held brief, cc,
restart and reviewed, and no read.

  1. bin/cairn cc read 2, over a scratch home holding 3 certifications (CAIRN_INSTANCE_ROOT and HOME
     scratch, live venv and db), exits 0, prints two certification lines and 'read: 2 · unread: 1',
     and leaves the two files in the scratch read berth;
  2. cairn/devices/cc/0/bin/read is tracked in git as 100755.

The live mailbox, ledger, bus and instance are never touched: every tooth-1 path is under scratch.

    bin/cairn test cairn/devices/cc/proofs/test_cairn_cc_read_reaches_the_read_verb.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "aafeb3a4fafa": {
        "1": "test_cairn_cc_read_reads_through_the_launcher",
        "2": "test_the_read_verb_is_100755_in_git",
    },
}

_CAIRN = _REPO / "bin" / "cairn"
_VERB = "cairn/devices/cc/0/bin/read"


def _cert(i: int) -> dict:
    return {"id": f"msg-{i:02d}", "received": "2026-12-16T00:00:00+00:00",
            "envelope": {"id": f"e{i:02d}", "sender": "cairn", "addressee": "cc", "channel": "personal",
                         "kind": "record", "verb": "certified", "why": f"certified on t{i:02d}",
                         "body": {"ticket": f"t{i:02d}", "component": "cairn/tools/base",
                                  "from": "BUILDME", "to": "PROVEME", "direction": "forward",
                                  "probe": "cc", "message": f"certified on t{i:02d}"}}}


def _line(i: int) -> str:
    return f"certified t{i:02d} cairn/tools/base BUILDME -> PROVEME"


def _scratch() -> Path:
    from cairn.tools.scratch import scratch
    return Path(scratch.scratch_dir("testing-aafeb3a4fafa-"))


def _env(home: Path) -> dict:
    fake = home / "fakebin"
    fake.mkdir(parents=True, exist_ok=True)
    (fake / "sudo").write_text("#!/bin/sh\necho 'sudo: a password is required' >&2\nexit 1\n")
    (fake / "sudo").chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("CAIRN_BUS_")}
    for k in ("CAIRN_CLASS_ROOT", "CAIRN_SUDO_PW", "SUDO_ASKPASS", "CAIRN_FLOOR_FINDINGS"):
        env.pop(k, None)
    env["CAIRN_VENV"] = env.get("CAIRN_VENV") or str(Path.home() / ".cairn" / "venv")
    env["HOME"] = str(home)
    env["PATH"] = f"{fake}:{env.get('PATH', '')}"
    env["CAIRN_INSTANCE_ROOT"] = str(home / ".cairn" / "devices")
    env["CAIRN_BUS_HOME"] = str(home / "bus")
    env["CAIRN_BOOT_LOG"] = str(home / "boot")
    env["CAIRN_FLOOR_NO_HANDOFF"] = "1"
    env["MSYS"] = "winsymlinks:nativestrict"
    return env


def test_cairn_cc_read_reads_through_the_launcher():
    from cairn.tools.base.script_argv import bash_script_argv
    home = _scratch() / "home"
    inst = home / ".cairn" / "devices" / "cc" / "0"
    (inst / "mail").mkdir(parents=True)
    for i in range(3):
        (inst / "mail" / f"msg-{i:02d}.json").write_text(json.dumps(_cert(i)) + "\n")
    r = subprocess.run(bash_script_argv(_CAIRN) + ["cc", "read", "2"], capture_output=True, text=True,
                       env=_env(home), timeout=120, cwd=str(home), stdin=subprocess.DEVNULL)
    out = r.stdout.splitlines()
    assert r.returncode == 0, f"`cairn cc read 2` exited {r.returncode}: {r.stdout[-300:]} {r.stderr[-600:]}"
    assert [ln[4:] for ln in out if ln.startswith("  - ")] == [_line(0), _line(1)], f"it printed {out}"
    assert "read: 2 · unread: 1" in out, f"it did not report the counts: {out}"
    got = sorted(p.name for p in (inst / "mail_read").glob("*"))
    assert got == ["msg-00.json", "msg-01.json"], f"the read berth holds {got}"


def test_the_read_verb_is_100755_in_git():
    r = subprocess.run(["git", "ls-files", "-s", "--", _VERB], cwd=_REPO, capture_output=True, text=True,
                       timeout=60)
    rows = [ln.split(None, 3) for ln in r.stdout.splitlines() if ln.strip()]
    assert r.returncode == 0 and len(rows) == 1 and rows[0][0] == "100755", f"git holds {_VERB} as {rows}"


_TEETH = (test_cairn_cc_read_reads_through_the_launcher, test_the_read_verb_is_100755_in_git)


if __name__ == "__main__":
    failed = 0
    for _fn in _TEETH:
        try:
            _fn()
            print(f"PASS {_fn.__name__}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
            failed += 1
            print(f"FAIL {_fn.__name__}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
