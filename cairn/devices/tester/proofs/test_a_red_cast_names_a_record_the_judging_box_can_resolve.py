"""Proof for ticket 4fe6ec75cfa1: the tester's red cast names its run record repo-relative, so the
sorted door resolves its 'none, because' reasons on whichever box judges them.

Measured 2026-11-28 on akienasus (n=4): red_tickets._cast made the record absolute against the
asker's repo (/home/akien/cairn/...) and wrote it into the watchme, questions and children
reasons. The sorted door asks codemother over the bus; inspect_wire rebases the Path kwargs (repo,
commons) onto the judge's own roots, but a path inside a prose reason crosses verbatim, so
codemother on akiendelllinux looked for a disk it does not have and refused both exemptions.

Fixture, all marked testing: an ASKER checkout (a scratch git repo with one component and one red
proof, sealed) and a JUDGE checkout holding the same tree at a different root, plus a scratch
CairnCommons that is a git tree. The sorted door is the real skills/sorted/door.py; the
reason_has_referent it asks for is CodeMother's real judge, asked over the inspect wire (c64c5b034099) as it delivers it: repo and commons
rebased to the judge's roots, the reason verbatim, and the asker's root relabelled as another
host's disk (an absolute path under it names nothing the judge shares). The outline check, which
reads with a model, writes nothing.

  1. a red cast from a checkout whose absolute path the judge does not share passes the sorted
     door and writes its ticket;
  2. the cast's watchme, questions and children reasons each name a repo-relative path that
     resolves under the judge's repo;
  3. a run record outside the repo still yields a resolvable reason: the proof's repo-relative path.

    bin/cairn test cairn/devices/tester/proofs/test_a_red_cast_names_a_record_the_judging_box_can_resolve.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

# The judged plan carries one outcome (clauses 1-3 folded into its claim), so one key: the tooth
# that drives a cast through both doors. Teeth 2 and 3 pin the reason's two shapes beside it.
PROVES = {"4fe6ec75cfa1": {
    "1": "test_a_red_cast_from_an_unshared_checkout_passes_the_door_and_writes_its_ticket"},
          "c64c5b034099": {
    "1": "test_the_proof_reaches_the_judge_only_through_the_wire",
    "2": "test_a_red_cast_from_an_unshared_checkout_passes_the_door_and_writes_its_ticket"},
          # the red that healed in d415ab2bcf29's own reseal (7338967fc); this key lets the hollow measure it
          "f837990f849c": {
    "1": "test_a_red_cast_from_an_unshared_checkout_passes_the_door_and_writes_its_ticket"}}

PROOF = "cairn/a/proofs/test_a.py"
SEAL = "cairn/a/validations/test_a.json"
OTHER_HOST = "/testing-another-hosts-disk"


def _git(where: Path, *args: str) -> None:
    got = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True)
    assert got.returncode == 0, (args, got.stderr)


def _tree(root: Path) -> None:
    (root / "cairn" / "a" / "proofs").mkdir(parents=True)
    (root / "cairn" / "a" / "validations").mkdir(parents=True)
    (root / "cairn" / "a" / "intention+why.json").write_text(json.dumps({"component": "a"}),
                                                             encoding="utf-8")
    (root / PROOF).write_text('"""testing: a proof that reds."""\nraise SystemExit(1)\n',
                              encoding="utf-8")
    (root / SEAL).write_text(json.dumps([{"testing": "the red's seal"}]), encoding="utf-8")
    for cmd in (["init", "-q"], ["add", "-A"]):
        _git(root, *cmd)


def _world(tag: str, monkeypatch) -> types.SimpleNamespace:
    from cairn.devices.tester import red_tickets
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base import transitions
    from cairn.tools.base.ticket_log import _LIVE_CHARTER
    top = Path(scratch_dir(f"testing-4fe6-{tag}-"))
    asker, judge, commons = top / "asker" / "cairn", top / "judge" / "cairn", top / "CairnCommons"
    _tree(asker)
    _tree(judge)
    (commons / "tickets").mkdir(parents=True)
    live = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
        Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
    shutil.copyfile(live, commons / "tickets" / "_charter+why.json")
    for cmd in (["init", "-q"], ["config", "user.name", "testing"],
                ["config", "user.email", "testing@invalid"], ["add", "-A"],
                ["commit", "-q", "-m", "testing: the store charter"]):
        _git(commons, *cmd)
    monkeypatch.setattr(red_tickets, "ROOTS", {
        "repo": asker, "tickets": commons / "tickets", "commons": commons,
        "berths": top / "berths", "trace": top / "trace",
        "raiser": {"repo": top / "world", "commons": top / "world", "instance": top / "world"}})
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": asker})
    monkeypatch.setenv(transitions.PROOF_ENV, "testing-4fe6ec75cfa1")
    monkeypatch.setattr(red_tickets, "_outline_check", lambda plan, repo, top: [])
    judged: list[str] = []
    # the judge is CodeMother's, asked over the inspect wire as the door asks it (RULE 1, ticket
    # c64c5b034099); captured before the stand-in below replaces it
    real_ask = transitions.ask_inspector

    def on_the_judge(reason, **_kw):
        # the wire: repo/commons arrive as the judge's roots; the prose arrives verbatim, and the
        # asker's absolute root names another host's disk
        judged.append(str(reason))
        seen = str(reason).replace(asker.as_posix(), OTHER_HOST)
        return real_ask("reason_has_referent", seen, repo=judge, commons=commons)

    # the door binds ask_inspector from transitions each time the skill_block seam loads it, so
    # the judge is stood in there; every other judge the door asks is answered as before

    def ask(judge_name, *args, **kw):
        if judge_name == "reason_has_referent":
            return on_the_judge(*args, **kw)
        return real_ask(judge_name, *args, **kw)

    monkeypatch.setattr(transitions, "ask_inspector", ask)
    monkeypatch.setattr(transitions, "_ask_inspector", ask)   # the cast door's intent_berth judge
    return types.SimpleNamespace(top=top, asker=asker, judge=judge, commons=commons,
                                 judged=judged, red_tickets=red_tickets, real_ask=real_ask)


def _item(w) -> dict:
    return {"kind": "red", "path": PROOF, "keys": [f"red:{PROOF}::test_a"],
            "record": (w.asker / SEAL).as_posix()}


def _tickets(w) -> list[Path]:
    return sorted(p for p in (w.commons / "tickets").glob("*.json")
                  if not p.name.startswith("_") and not p.name.endswith(".state.json"))


def _restore():
    from cairn.tools.artifact import artifact as A
    A.set_diagnostic_roots(None)


def _cast(w, run_record=None):
    try:
        return w.red_tickets._cast(_item(w), w.asker, run_record, w.commons / "tickets"), None
    except Exception as exc:  # noqa: BLE001 — the tooth reads what was raised
        return None, exc


def _because(w) -> list[str]:
    """The 'none, because' reasons the filed ticket carries (the packet's watchme, questions and
    children are the strings the judge saw, in w.judged)."""
    doc = json.loads(_tickets(w)[0].read_text(encoding="utf-8"))
    return [doc[k] for k in ("watchme", "intent_berth", "questions", "children")
            if isinstance(doc.get(k), str) and doc[k].startswith("none, because ")]


def test_a_red_cast_from_an_unshared_checkout_passes_the_door_and_writes_its_ticket(monkeypatch):
    w = _world("door", monkeypatch)
    try:
        got, exc = _cast(w)
        assert exc is None, repr(exc)
        assert len(_tickets(w)) == 1, _tickets(w)
    finally:
        _restore()


def test_every_exemption_reason_names_a_path_the_judge_resolves(monkeypatch):
    w = _world("reasons", monkeypatch)
    try:
        _cast(w)
        assert len(w.judged) >= 2, w.judged       # watchme and questions are both judged
        for reason in w.judged + (_because(w) if _tickets(w) else []):
            # judged as the other box sees it: the asker's root is another host's disk there,
            # so only the repo-relative token can answer
            seen = reason.replace(w.asker.as_posix(), OTHER_HOST)
            assert w.real_ask("reason_has_referent", seen, repo=w.judge, commons=w.commons), reason
            assert SEAL in seen.split(" (recorded at ")[0], reason
    finally:
        _restore()


def test_a_record_outside_the_repo_falls_back_to_the_proofs_own_path(monkeypatch):
    w = _world("outside", monkeypatch)
    try:
        outside = w.top / "snapshot" / SEAL
        outside.parent.mkdir(parents=True)
        outside.write_text("[]", encoding="utf-8")
        got, exc = _cast(w, run_record=outside.as_posix())
        assert exc is None, repr(exc)
        for reason in w.judged:
            head = reason.split(" (recorded at ")[0]
            assert PROOF in head and outside.as_posix() not in head, reason
            seen = reason.replace(w.top.as_posix(), OTHER_HOST)
            assert w.real_ask("reason_has_referent", seen, repo=w.judge, commons=w.commons), reason
    finally:
        _restore()


def test_the_proof_reaches_the_judge_only_through_the_wire():
    """RULE 1 (ticket c64c5b034099): device tester's code imports nothing of CodeMother's; the
    referent judge is asked over the inspect wire."""
    import ast
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    reached = [(n.lineno, m) for n in ast.walk(tree)
               for m in ([n.module or ""] if isinstance(n, ast.ImportFrom)
                         else [a.name for a in n.names] if isinstance(n, ast.Import) else [])
               if m == "cairn.devices.codemother" or m.startswith("cairn.devices.codemother.")]
    assert not reached, f"the proof imports CodeMother's code directly: {reached}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
