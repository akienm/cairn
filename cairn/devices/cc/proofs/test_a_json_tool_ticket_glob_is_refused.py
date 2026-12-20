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

PROVES = {"c515a40a68da": [1, 2, 3]}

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
    spec = importlib.util.spec_from_loader(
        "jsontoolgate", importlib.machinery.SourceFileLoader("jsontoolgate", str(_GATE)))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _hook(payload: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_GATE)], input=json.dumps(payload),
                          capture_output=True, text=True, timeout=30)


def main() -> int:
    failures: list[str] = []
    if not _GATE.is_file():
        print(f"RED: no gate at {_GATE.relative_to(_REPO_ROOT)}")
        return 1
    gate = _load_gate()

    # 1 — refused, and the refusal carries the way through
    for cmd in REFUSED:
        why = gate.verdict(cmd)
        if why is None:
            failures.append(f"1: allowed, should refuse: {cmd!r}")
            continue
        for need in ("cairn codemother show artifact", "json.load"):
            if need not in why:
                failures.append(f"1: refusal for {cmd!r} does not name {need!r}")

    # 2 — the reads that cannot write pass
    for cmd in PASSES:
        why = gate.verdict(cmd)
        if why is not None:
            failures.append(f"2: refused, should allow: {cmd!r}")

    # the hook contract, end to end
    r = _hook({"tool_name": "Bash", "tool_input": {"command": REFUSED[0]}})
    if r.returncode != 2 or "cairn codemother show artifact" not in r.stderr:
        failures.append(f"hook: measured command gave exit {r.returncode}, want 2 with the way through")
    r = _hook({"tool_name": "Bash", "tool_input": {"command": PASSES[0]}})
    if r.returncode != 0:
        failures.append(f"hook: one-file read gave exit {r.returncode}, want 0")
    r = _hook({"tool_name": "Read", "tool_input": {"file_path": "tickets/abc-*.json"}})
    if r.returncode != 0:
        failures.append(f"hook: non-Bash tool gave exit {r.returncode}, want 0")

    # 3 — registered as a PreToolUse Bash hook, and the path resolves to this gate
    settings = json.loads(_SETTINGS.read_text(encoding="utf-8"))
    registered = False
    for entry in settings.get("hooks", {}).get("PreToolUse", []):
        if "Bash" not in entry.get("matcher", "").split("|"):
            continue
        for h in entry.get("hooks", []):
            cmd = h.get("command", "")
            if "jsontoolgate" not in cmd:
                continue
            target = cmd.split()[-1].replace("$CLAUDE_PROJECT_DIR", str(_REPO_ROOT))
            if Path(target).resolve() == _GATE.resolve():
                registered = True
    if not registered:
        failures.append("3: no PreToolUse Bash hook in .claude/settings.json resolves to the gate")

    for f in failures:
        print("RED:", f)
    if failures:
        return 1
    print(f"GREEN: {len(REFUSED)} refused with the way through, {len(PASSES)} passed, "
          "hook contract held, registration resolves")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
