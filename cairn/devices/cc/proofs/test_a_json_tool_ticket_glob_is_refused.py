"""Proof: a json.tool read with a ticket glob is refused before it runs (ticket c515a40a68da).

THE MEASURED FAILURE, n=3 (2026-11-18, 2026-11-20, 2026-12-17). ``python3 -m json.tool``
takes a second path argument as its OUTFILE. A ticket glob such as
``tickets/<id>-*.json`` expands to the plan AND its ``.state.json``, so the "read" wrote the
plan over the state file, silently and unjournaled. The third time came through a pipe
(``| head -80``) that looked read-only.

Teeth a hollow gate could not pass:
  1. REFUSED: each measured command as it was typed, plus the other spellings of the same
     shape (an unquoted glob with or without a pipe after it, two path arguments, options
     before the paths). The refusal names ``cairn codemother show artifact <id>`` and a
     one-file ``json.load``, because a refusal without the way through gets routed around.
  2. PASSES: one named file, stdin (``< file`` and ``cmd | json.tool``), and a quoted glob
     (the shell does not expand it, so json.tool sees one literal name). A gate that
     refused every json.tool would also pass tooth 1, so this half is what makes tooth 1 mean
     something.
  3. REGISTERED: ``.claude/settings.json`` carries the gate as a PreToolUse Bash hook, and
     the path it names resolves to this gate. Without the registration the gate is prose.
  The hook contract is driven end to end too: the payload on stdin, exit 2 with the
  refusal on stderr, exit 0 for a pass and for a tool that is not Bash.

    PYTHONPATH=. python3 cairn/devices/cc/proofs/test_a_json_tool_ticket_glob_is_refused.py
    # exit 0 = green
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
_GATE = _REPO_ROOT / "cairn" / "devices" / "cc" / "0" / "bin" / "jsontoolgate"
_SETTINGS = _REPO_ROOT / ".claude" / "settings.json"
SCANS = [".claude/settings.json"]

PROVES = {"c515a40a68da": {
    "1": "test_a_glob_or_multi_path_json_tool_read_is_refused",
    "2": "test_a_single_file_read_passes",
    "3": "test_the_settings_registration_resolves_to_the_gate",
}}

REFUSED = [
    # the three measured shapes
    "python3 -m json.tool tickets/68327f31404b-*[a-z].json | head -80",
    "python3 -m json.tool tickets/e56a68e651c2-*.json",
    "cd ~/dev/src/CairnCommons && python3 -m json.tool tickets/e215f7524659-*.json",
    # the same shape, spelled otherwise
    "python -m json.tool tickets/abc-*.json | less",
    "python3 -m json.tool --sort-keys tickets/abc-*.json",
    "python3 -m json.tool --indent 2 tickets/abc-?.json",
    "python3 -m json.tool tickets/abc-[0-9].json; echo done",
    "python3 -mjson.tool tickets/abc-*.json",
    "py -m json.tool a.json b.json",
    "python3 -m json.tool tickets/abc.json tickets/abc.state.json",
    "echo start\npython3 -m json.tool tickets/abc-*.json",
]

PASSES = [
    "python3 -m json.tool tickets/abc.json",
    "python3 -m json.tool tickets/abc.json | head -80",
    "python3 -m json.tool --indent 2 tickets/abc.json",
    "python3 -m json.tool < tickets/abc.state.json",
    "cat tickets/abc-*.json | python3 -m json.tool",
    "python3 -m json.tool 'tickets/abc-*.json'",
    'python3 -m json.tool "tickets/abc-*.json"',
    "python3 -m json.tool tickets/abc.json 2>/dev/null",
    "ls tickets/abc-*.json",
    "python3 -c 'import json; print(json.load(open(\"tickets/abc.json\")))'",
    "",
]


def _load_gate():
    """The gate is an extensionless command, so import it by location. Absent, this raises,
    and every tooth that needs it reds on "no gate"."""
    if not _GATE.is_file():
        raise AssertionError(f"no gate at {_GATE.relative_to(_REPO_ROOT)}")
    spec = importlib.util.spec_from_loader(
        "jsontoolgate", importlib.machinery.SourceFileLoader("jsontoolgate", str(_GATE)))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _hook(payload: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_GATE)], input=json.dumps(payload),
                          capture_output=True, text=True, timeout=30)


def test_a_glob_or_multi_path_json_tool_read_is_refused():
    """Outcome 1: every REFUSED command is refused, the refusal names the way through, and
    the hook blocks the measured command with exit 2."""
    gate = _load_gate()
    allowed = [c for c in REFUSED if gate.verdict(c) is None]
    assert not allowed, f"allowed, should refuse: {allowed}"
    for cmd in REFUSED:
        why = gate.verdict(cmd)
        for need in ("cairn codemother show artifact", "json.load"):
            assert need in why, f"refusal for {cmd!r} does not name {need!r}"
    r = _hook({"tool_name": "Bash", "tool_input": {"command": REFUSED[0]}})
    assert r.returncode == 2, f"hook gave exit {r.returncode} on the measured command, want 2"
    assert "cairn codemother show artifact" in r.stderr, "hook refusal lacks the way through"


def test_a_single_file_read_passes():
    """Outcome 2: one named file, stdin, and a quoted glob pass, through verdict() and the
    hook; a tool that is not Bash passes untouched. This half stops a refuse-everything gate
    from passing outcome 1."""
    gate = _load_gate()
    refused = [c for c in PASSES if gate.verdict(c) is not None]
    assert not refused, f"refused, should allow: {refused}"
    r = _hook({"tool_name": "Bash", "tool_input": {"command": PASSES[0]}})
    assert r.returncode == 0, f"hook gave exit {r.returncode} on a one-file read, want 0"
    r = _hook({"tool_name": "Read", "tool_input": {"file_path": "tickets/abc-*.json"}})
    assert r.returncode == 0, f"hook gave exit {r.returncode} on a non-Bash tool, want 0"


def test_the_settings_registration_resolves_to_the_gate():
    """Outcome 3: a PreToolUse hook with matcher Bash in .claude/settings.json names a path
    that resolves to this gate."""
    settings = json.loads(_SETTINGS.read_text(encoding="utf-8"))
    for entry in settings.get("hooks", {}).get("PreToolUse", []):
        if "Bash" not in entry.get("matcher", "").split("|"):
            continue
        for h in entry.get("hooks", []):
            cmd = h.get("command", "")
            if "jsontoolgate" not in cmd:
                continue
            target = cmd.split()[-1].replace("$CLAUDE_PROJECT_DIR", str(_REPO_ROOT))
            if Path(target).resolve() == _GATE.resolve():
                return
    raise AssertionError("no PreToolUse Bash hook in .claude/settings.json resolves to the gate")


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
