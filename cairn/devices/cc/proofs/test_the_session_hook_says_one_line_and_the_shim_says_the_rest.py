"""PROOF for ticket b88d4a8a0952: the session hook says one line, and CC's shim says the rest.

Akien 2026-12-12: "we can just have the hook ask the shim what you need to know." The
SessionStart hook's banner had grown with every trouble and review artifact; now the hook
prints one status line and `cairn cc brief [n]` answers the rest, cold from disk.

  1. the hook's whole output is 'usage:<7d %> <DDHH>' (+ ' check messages' when the shim holds
     an item), under 200 bytes with 156 troubles and 431 review items standing
  2. `cairn cc brief [n]` gives the top n items by the fixed priority rule (fixits, review,
     questions, mail, slate), each one line naming where to read it, with no bus
  3. a source that fails to read is a named item; the briefing keeps its other items, and the
     hook still exits 0 with a named line

Every store is a scratch directory: HOME (so ~/.cairn/devices/cc/0), the usage reading, the
troubles, questions, slates, sessions. Nothing live is read.

    bin/cairn test --seal cairn/devices/cc/proofs/test_the_session_hook_says_one_line_and_the_shim_says_the_rest.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"b88d4a8a0952": {
    "1": "test_the_hook_says_one_line_under_200_bytes",
    "2": "test_brief_gives_the_top_n_by_priority_cold",
    "3": "test_a_source_that_fails_is_a_named_item",
}}

SLATE = ROOT / "bin" / "cmd" / "slate"
BRIEF = ROOT / "cairn" / "devices" / "cc" / "0" / "bin" / "brief"
# The host's bash: a bare "bash" argv resolves to the WSL launcher on Windows (ticket f2a3b90c2931).
_BASH = (shutil.which("bash") or "bash") if os.name == "nt" else "bash"
LINE = re.compile(r"^usage:(\d+|\?) (\d{4}|\?{4})( check messages)?$")


def _write(p: Path, doc) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(doc if isinstance(doc, str) else json.dumps(doc), encoding="utf-8")
    return p


def _world(*, troubles: int = 0, review: int = 0, quiet: bool = False) -> tuple[Path, dict]:
    """A scratch world. quiet: nothing waits (no trouble, question, mail or standing item)."""
    w = Path(scratch_dir("testing-b88d4a8a0952-"))
    home = w / "home"
    cc = home / ".cairn" / "devices" / "cc" / "0"
    resets = (datetime.now(timezone.utc) + timedelta(days=2, hours=5, minutes=30)).isoformat()
    _write(w / "usage.json", {"last_good": {"fetched_at": datetime.now(timezone.utc).timestamp(),
                                            "seven_day": {"percent": 37.4, "resets_at": resets},
                                            "five_hour": {"percent": 1.0, "resets_at": resets}}})
    (w / "troubles").mkdir()
    for i in range(troubles):
        _write(w / "troubles" / f"t{i:03d}.json", {"id": f"t{i:03d}", "standing": "OPEN", "count": 1,
                                                   "why": "a long why " * 20})
    for i in range(review):
        _write(cc / "briefing" / f"r{i:03d}.json", {"kind": "review", "text": f"review item {i} " * 5,
                                                    "read_at": f"CairnCommons/x/{i}.json"})
    (w / "questions").mkdir()
    (w / "sessions").mkdir()
    _write(w / "slates" / "2026-12-12-the-slate.json",
           {"id": "THE-SLATE", "date": "2026-12-12", "author": "CC", "at_sea": "SLATE-AT-SEA",
            "next_direction": "n", "open_threads": []})
    if not quiet:
        _write(cc / "trouble_fixits.jsonl",
               json.dumps({"trouble": "tA", "fixit": "aaaaaaaaaaaa", "priority": 7}) + "\n"
               + json.dumps({"trouble": "tB", "fixit": "bbbbbbbbbbbb", "priority": 3}) + "\n"
               + json.dumps({"trouble": "tC", "fixit": "cccccccccccc", "verdict": "valid"}) + "\n")
        _write(w / "questions" / "open-111111111111.json", {"id": "open-111111111111", "question": "Q-ONE?"})
        _write(w / "questions" / "open-222222222222.json", {"id": "open-222222222222", "question": "Q-TWO?"})
        for i in range(3):
            _write(cc / "mail" / f"msg-2026121{i}T000000-0000000{i}.json", {"id": i})
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PID", "CLAUDE_CODE_SESSION_ID")}
    env.update({"HOME": str(home), "CAIRN_USAGE_FILE": str(w / "usage.json"),
                "CAIRN_TROUBLES_DIR": str(w / "troubles"), "CAIRN_QUESTIONS_DIR": str(w / "questions"),
                "CAIRN_SLATES_DIR": str(w / "slates"), "CAIRN_CLAUDE_SESSIONS_DIR": str(w / "sessions"),
                "PYTHONPATH": str(ROOT)})
    return w, env


def _hook(env: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SLATE), "--hook"], input="", capture_output=True,
                          text=True, env=env, timeout=120)


def _brief(env: dict, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([_BASH, str(BRIEF), *args], capture_output=True, text=True, env=env,
                          stdin=subprocess.DEVNULL, timeout=120)


def _the_line(r: subprocess.CompletedProcess) -> str:
    assert r.returncode == 0, f"rc={r.returncode} err={r.stderr[-300:]}"
    out = r.stdout.rstrip("\n")
    assert "\n" not in out, f"more than one line: {out[:300]!r}"
    obj = json.loads(out)
    line = obj["systemMessage"]
    assert obj["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert obj["hookSpecificOutput"]["additionalContext"] == line, obj
    assert LINE.match(line), f"not a status line: {line!r}"
    return line


def test_the_hook_says_one_line_under_200_bytes():
    _, env = _world(troubles=156, review=431)
    r = _hook(env)
    line = _the_line(r)
    assert line == "usage:37 0205 check messages", line
    assert len(r.stdout.encode("utf-8")) < 200, f"{len(r.stdout.encode())} bytes: {r.stdout!r}"
    # The marker moves: a world where nothing waits says no ' check messages'.
    _, quiet = _world(quiet=True)
    assert _the_line(_hook(quiet)) == "usage:37 0205", "a quiet world still says check messages"


def test_brief_gives_the_top_n_by_priority_cold():
    w, env = _world()
    r = _brief(env)
    assert r.returncode == 0, r.stderr[-300:]
    lines = r.stdout.strip().splitlines()
    kinds = [re.match(r"^\d+\. \[(\w+)\]", x).group(1) for x in lines]
    assert kinds == ["fixit", "fixit", "question", "question", "mail", "slate"], lines
    assert "bbbbbbbbbbbb" in lines[0] and "aaaaaaaaaaaa" in lines[1], "fixit priority not honoured"
    assert not any("cccccccccccc" in x for x in lines), "a judged fixit still briefs"
    assert "3 message(s) waiting" in lines[4] and "THE-SLATE" in lines[5], lines
    for x in lines:
        assert " — " in x and x.split(" — ", 1)[1].strip(), f"names nowhere to read: {x}"
    assert lines[2].endswith("open-111111111111.json"), lines[2]
    _write(Path(env["HOME"]) / ".cairn/devices/cc/0/briefing/review.json",
           {"kind": "review", "text": "REVIEW-ITEM", "read_at": "somewhere"})
    two = _brief(env, "3").stdout.strip().splitlines()
    assert len(two) == 3 and "[review]" in two[2] and "REVIEW-ITEM" in two[2], two


def test_a_source_that_fails_is_a_named_item():
    w, env = _world()
    _write(w / "questions" / "open-333333333333.json", "{torn")
    _write(Path(env["HOME"]) / ".cairn/devices/cc/0/trouble_fixits.jsonl", "{torn\n")
    env["CAIRN_SLATES_DIR"] = str(w / "no-such-slates")
    lines = _brief(env, "20").stdout.strip().splitlines()
    unread = [x for x in lines if "[unreadable]" in x]
    names = " ".join(unread)
    assert len(unread) == 3 and "fixits" in names and "questions" in names and "slate" in names, lines
    assert all(x.startswith(f"{i}. [unreadable]") for i, x in enumerate(lines[:3], 1)), lines
    assert any("[mail]" in x for x in lines), "a failed source emptied the briefing"
    # The hook: an unreadable usage reading is named, never blank, and session open still opens.
    _write(w / "usage.json", "{torn")
    assert _the_line(_hook(env)) == "usage:? ???? check messages"
    env["CAIRN_USAGE_FILE"] = str(w / "absent.json")
    _, quiet = _world(quiet=True)
    quiet["CAIRN_USAGE_FILE"] = str(w / "absent.json")
    assert _the_line(_hook(quiet)) == "usage:? ????"


def main() -> int:
    fails = 0
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"  FAIL {name}  — {type(exc).__name__}: {exc}")
    print(f"\n{'GREEN' if not fails else 'RED'} — {len(tests) - fails}/{len(tests)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
