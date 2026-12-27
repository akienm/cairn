#!/usr/bin/env python3
"""Proof that the commit's reseal carries the landing ticket as its ruling (ticket 1515f3b2ee29).

WHAT IT PROVES: the pre-commit hook ran ``cli --reseal --stage`` with no ruling, so a land that
moved a proof under an open red ladder was refused at rung 4 and paid a hand reseal (measured
2026-12-27: 6899f6e0681e at f486b39ce, and 5df82631b2f6). The landing hand now names its ticket
in CAIRN_RESEAL_RULING; the hook hands it on as ``--landing-ticket``, and the reseal takes it as
the ruling only when it is one ticket id whose cursor stands at BUILDME or FIXME. Anything else
carries nothing, and rung 4 refuses exactly as before. There is no default id.

The hook teeth run the tracked hook in a scratch git repo with a stub python that logs its
argv; the cli tooth stubs ``reseal_all`` and points the ticket store at a scratch dir. Nothing
here runs a real reseal or writes a live validation.

    python3 cairn/devices/tester/proofs/test_the_commit_reseal_carries_the_landing_ruling.py
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

HOOK = _REPO_ROOT / "cairn" / "devices" / "tester" / "hooks" / "pre-commit"

PROVES = {"1515f3b2ee29": {
    "1": "test_the_hook_carries_a_set_landing_ticket",
    "2": "test_the_hook_unset_or_empty_carries_nothing",
    "3": "test_landing_ruling_admits_only_a_ticket_a_land_stands_at",
    "4": "test_the_cli_hands_the_admitted_id_to_reseal_all",
}}

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    # the name follows the marker and the platform tag follows the name: the tooth reader
    # (proof_coverage._MARKER_FIRST) takes the test_ name right after PASS/FAIL, and a tag
    # between them made every recorded tooth "[linux] <name> — <detail>", which no hollow
    # could attribute (asus's PROVED refusal, 2026-12-27, close rc 6).
    print(f"  {'PASS' if ok else 'FAIL'}  {name}  [{sys.platform}]" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def _hook_repo() -> tuple[Path, Path]:
    """A scratch git repo the hook accepts: reseal.py present (the hook's own guard), a
    bootstrap whose cairn_python is a stub that appends its argv, one line per call."""
    repo = scratch_dir("cairn-landing-ruling-hook-")
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    (repo / "cairn" / "devices" / "tester").mkdir(parents=True)
    (repo / "cairn" / "devices" / "tester" / "reseal.py").write_text("", encoding="utf-8")
    log = repo / "argv.log"
    stub = repo / "stubpy"
    stub.write_text(f'#!/usr/bin/env bash\necho "$*" >> "{log}"\nexit 0\n', encoding="utf-8")
    stub.chmod(0o755)
    (repo / "cairn" / "devices" / "recovery").mkdir(parents=True)
    (repo / "cairn" / "devices" / "recovery" / "bootstrap.sh").write_text(
        f'cairn_python() {{ echo "{stub}"; }}\n', encoding="utf-8")
    return repo, log


def _run_hook(repo: Path, log: Path, value: str | None) -> list[str]:
    if log.exists():
        log.unlink()
    env = {k: v for k, v in os.environ.items() if k != "CAIRN_RESEAL_RULING"}
    if value is not None:
        env["CAIRN_RESEAL_RULING"] = value
    subprocess.run(["bash", str(HOOK)], cwd=repo, env=env, check=False,
                   capture_output=True, text=True, timeout=60)
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def test_the_hook_carries_a_set_landing_ticket() -> None:
    name = PROVES["1515f3b2ee29"]["1"]
    repo, log = _hook_repo()
    calls = _run_hook(repo, log, "1515f3b2ee29")
    want = "-m cairn.devices.tester.cli --reseal --stage --landing-ticket 1515f3b2ee29"
    check(name, calls == [want], f"calls={calls!r}")


def test_the_hook_unset_or_empty_carries_nothing() -> None:
    name = PROVES["1515f3b2ee29"]["2"]
    repo, log = _hook_repo()
    want = ["-m cairn.devices.tester.cli --reseal --stage"]
    unset = _run_hook(repo, log, None)
    empty = _run_hook(repo, log, "")
    check(name, unset == want and empty == want, f"unset={unset!r} empty={empty!r}")


def _tickets(d: Path) -> dict[str, str]:
    """One scratch ticket per cursor; returns cursor -> id."""
    cursors = {
        "BUILDME": ("a1a1a1a1a1a1", "code-seam@v2: THINKME -> TICKETME -> [BUILDME:waiting] -> PROVEME -> PROVED"),
        "FIXME": ("b2b2b2b2b2b2", "bug@v1: TICKETME -> [FIXME:waiting] -> PROVEME -> PROVED"),
        "TICKETME": ("c3c3c3c3c3c3", "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"),
        "PROVEME": ("d4d4d4d4d4d4", "code-seam@v2: THINKME -> TICKETME -> BUILDME -> [PROVEME:waiting] -> PROVED"),
        "PROVED": ("e5e5e5e5e5e5", "code-seam@v2: THINKME -> TICKETME -> BUILDME -> PROVEME -> [PROVED]"),
    }
    d.mkdir(parents=True, exist_ok=True)
    for cur, (tid, wf) in cursors.items():
        (d / f"{tid}-a-scratch-ticket-at-{cur.lower()}.json").write_text(
            json.dumps({"id": tid, "workflow_and_state": wf}, indent=2) + "\n", encoding="utf-8")
    return {cur: tid for cur, (tid, _) in cursors.items()}


def test_landing_ruling_admits_only_a_ticket_a_land_stands_at() -> None:
    name = PROVES["1515f3b2ee29"]["3"]
    from cairn.devices.tester import reseal
    fn = getattr(reseal, "landing_ruling", None)
    if fn is None:
        check(name, False, "reseal.landing_ruling does not exist")
        return
    d = scratch_dir("cairn-landing-ruling-tickets-")
    ids = _tickets(d)
    admitted = {c: fn(ids[c], tickets_dir=d) for c in ("BUILDME", "FIXME")}
    refused = {
        "question": fn("open-438fab92bb78", tickets_dir=d),
        "comma list": fn(f"{ids['BUILDME']},{ids['FIXME']}", tickets_dir=d),
        "unresolvable": fn("f0f0f0f0f0f0", tickets_dir=d),
        **{c: fn(ids[c], tickets_dir=d) for c in ("TICKETME", "PROVEME", "PROVED")},
    }
    ok_admit = all(got == (ids[c], None) for c, got in admitted.items())
    ok_refuse = all(got[0] is None and isinstance(got[1], str) and got[1] for got in refused.values())
    check(name, ok_admit and ok_refuse, f"admitted={admitted!r} refused={refused!r}")


def _cli_args(target: Path, landing: str | None, ruling: str | None) -> argparse.Namespace:
    return argparse.Namespace(targets=[str(target)], named_by=None, stage=False, ruling=ruling,
                              landing_ticket=landing, timeout=60, quiet=True)


def test_the_cli_hands_the_admitted_id_to_reseal_all() -> None:
    name = PROVES["1515f3b2ee29"]["4"]
    from cairn.devices.tester import cli, reseal
    from cairn.tools.base import ticket_file
    d = scratch_dir("cairn-landing-ruling-cli-")
    ids = _tickets(d / "tickets")
    target = d / "test_a_scratch_proof.py"
    target.write_text("print('GREEN')\n", encoding="utf-8")
    seen: list = []

    def fake_reseal_all(proofs, *, ruling_id=None, **_kw):
        seen.append(ruling_id)
        return {"results": [], "red": [], "refusals": [], "counts": {}, "written": []}

    saved_all, saved_t = reseal.reseal_all, ticket_file._TICKETS
    reseal.reseal_all, ticket_file._TICKETS = fake_reseal_all, d / "tickets"
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            cli._reseal_ladder(_cli_args(target, ids["BUILDME"], None))
            cli._reseal_ladder(_cli_args(target, ids["PROVED"], None))
            cli._reseal_ladder(_cli_args(target, ids["BUILDME"], "open-438fab92bb78"))
    finally:
        reseal.reseal_all, ticket_file._TICKETS = saved_all, saved_t
    text = out.getvalue()
    said = f"CAIRN_RESEAL_RULING={ids['PROVED']} not carried" in text
    check(name, seen == [ids["BUILDME"], None, "open-438fab92bb78"] and said,
          f"ruling_ids={seen!r} not-carried line={said}")


def main() -> int:
    for tooth in (test_the_hook_carries_a_set_landing_ticket,
                  test_the_hook_unset_or_empty_carries_nothing,
                  test_landing_ruling_admits_only_a_ticket_a_land_stands_at,
                  test_the_cli_hands_the_admitted_id_to_reseal_all):
        try:
            tooth()
        except Exception as exc:  # noqa: BLE001
            n = PROVES["1515f3b2ee29"][next(k for k, v in PROVES["1515f3b2ee29"].items()
                                            if v == tooth.__name__)]
            check(n, False, f"aborted: {type(exc).__name__}: {exc}")
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
