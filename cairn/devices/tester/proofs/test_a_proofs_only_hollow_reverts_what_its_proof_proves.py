"""Teeth for ticket 8c1999f78ca5 — a proofs-only hollow reverts what its proof proves, and
measuring nothing is not a pass.

MEASURED 2026-12-16: d46b6964c093 and c30e678ac12b each crossed PROVED on "0 file(s) measured ·
0 hollow · 2 skipped", verdict green. A proofs-only build writes only its instrument, the
instrument is skipped, and the plan approval (bf1cd5d79805, af394c12b62a) stood as the whole
reading. So nothing measured whether the proof's teeth catch anything.

THE RULE THESE TEETH HOLD, one per outcome:
  1. Each subject of the proof (its SCANS files and the ``cairn`` modules it imports, minus the
     instrument) is reverted to the parent of the first commit, touching that file, of a ticket
     the proof's PROVES names. A declared tooth that reds under no such reading is a hollow
     subject, and the run is red.
  2. With nothing to revert, the run is red 'unmeasured', never "0 hollow" green. The plan still
     approves the writes, and the standing teeth that read such a run green now read it red.
  3. A proof whose subject is its own PROVES block is read by putting back the block as it stood
     before this build: a dangling key restored reds the tooth that reads the block.
  4. The escape from 2 is a decision, never a flag: the ticket's questions field names a question
     bound to it that Akien answered. Then the run is green and approved names that question id,
     the shape clearance re-reads at PROVED. An open, unbound or not-his question stays red.

The fixtures are scratch repos measured through the tester's stand-in runner (ticket
bd1e927fdec8): a stand-in tooth reds exactly when a file it names differs from the fixture's
working copy. Every tooth imports the tester's modules INSIDE its body, so a reverted hollow.py
reds teeth instead of breaking this file's import.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

PROOF_TIMEOUT_S = 120

from cairn.tools.scratch.scratch import git_env, scratch_dir  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROVES = {
    "8c1999f78ca5": {
        "1": "test_a_subject_is_reverted_to_before_the_ticket_its_proof_proves",
        "2": "test_nothing_to_revert_reads_unmeasured_red_and_the_plan_still_approves",
        "3": "test_a_proves_block_put_back_as_it_stood_reds_the_tooth_that_reads_it",
        "4": "test_only_akiens_answer_bound_to_the_ticket_lifts_an_unmeasured_run",
    },
}

_HERE = Path(__file__).resolve().parent

FX = "f1x78c1999f7"        # the proofs-only ticket being measured
PRIOR = "f1x7a11ce001"     # the ticket whose build the proof certifies
PROOF = "proofs/test_fx.py"
SUBJ = "subj/lib.txt"
MOD = "cairn/fx/mod.py"
UNREL = "subj/unrelated.txt"
TOOTH = "test_the_subject_is_good"
KEYS = "test_every_key_names_a_tooth"
AKIEN = "Akien, recorded by caller class cc"

_ENV = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
        "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}


def _git(repo, *args, at=None):
    env = dict(_ENV)
    if at:
        env.update(GIT_AUTHOR_DATE=at, GIT_COMMITTER_DATE=at)
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=env)


def _proof_src(proves: dict, scans: list[str] | None, imports: bool) -> str:
    lines = []
    if imports:
        lines.append("from cairn.fx import mod  # noqa: F401")
    if scans is not None:
        lines.append(f"SCANS = {scans!r}")
    lines.append(f"PROVES = {json.dumps(proves)}")
    lines += ["", f"def {TOOTH}():", "    return True", "", f"def {KEYS}():", "    return True", ""]
    return "\n".join(lines)


def _commit(repo, files: dict, msg: str, at: str) -> str:
    for rel, text in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", msg, at=at)
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _world(proof0: str | None, proof1: str, *, questions: list | None = None):
    """c0 (unrelated) holds the subject before PRIOR, c1 is PRIOR's build of SUBJ and MOD, then
    FX crosses BUILDME and c2 is FX's build, which writes only the proof. The plan names the proof,
    so the plan approves the writes."""
    tmp = scratch_dir("cairn-hollowsubject-")
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    for d in (repo, commons / "tickets", commons / "questions"):
        d.mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    base = {SUBJ: "bad\n", MOD: "X = 0\n", UNREL: "same\n", "cairn/__init__.py": "",
            "cairn/fx/__init__.py": ""}
    if proof0 is not None:
        base[PROOF] = proof0
    shas = {"c0": _commit(repo, base, "unrelated: c0", "2020-01-01T00:00:00")}
    shas["c1"] = _commit(repo, {SUBJ: "good\n", MOD: "X = 1\n"}, f"{PRIOR}: build", "2020-01-01T06:00:00")
    shas["c2"] = _commit(repo, {PROOF: proof1}, f"{FX}: build", "2020-01-02T00:00:00")
    entries = [{"ticket": FX, "direction": "forward", "actor": "fixture", "at": at, "from": frm,
                "to": to, "proven_by": PROOF}
               for at, frm, to in (("2020-01-01T12:00:00", "TICKETME", "BUILDME"),
                                   ("2020-01-02T12:00:00", "BUILDME", "PROVEME"))]
    (repo / "history.json").write_text(json.dumps({"entries": entries}))
    berth = berths / "0" / "packets" / f"decompose-20200101T000000-{FX}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FX, "stage": "decompose",
                                 "sub_problems": [{"what": "the build", "kind": "build",
                                                   "writes_to": [PROOF]}]}))
    ticket = {"id": FX, "how": "fixture", "writes_to": [PROOF]}
    if questions is not None:
        ticket["questions"] = questions
    (commons / "tickets" / f"{FX}-fixture.json").write_text(json.dumps(ticket))
    return repo, commons, berths, shas


def _measure(repo, commons, berths, teeth: dict):
    from cairn.devices.tester.hollow import measure
    from cairn.devices.tester.stand_in import StandIn
    return measure(FX, repo_root=repo, commons=commons, berths_root=berths, timeout=60,
                   tester=StandIn(repo, {PROOF: teeth}))


def _question(commons, qid, *, ticket=FX, resolved=True, answered_by=AKIEN):
    (commons / "questions" / f"{qid}.json").write_text(json.dumps({
        "id": qid, "date": "2020-01-02", "ticket": ticket, "question": "May it cross unmeasured?",
        "why_it_blocks": "fixture", "raised_by": "fixture", "born_of": None, "source": None,
        "resolved": resolved, "answer": "yes: nothing it proves can be reverted" if resolved else None,
        "answered_by": answered_by if resolved else None,
        "answered_at": "2020-01-02T09:00:00" if resolved else None,
        "spawned": [] if resolved else None}))


def _unmeasured(f) -> bool:
    return any(str(r).startswith("unmeasured") for r in f["reasons"])


def test_a_subject_is_reverted_to_before_the_ticket_its_proof_proves():
    """The proof SCANS subj/lib.txt and imports cairn.fx.mod, both written by PRIOR's build. Each is
    reverted to c0 (the parent of PRIOR's first commit there), the tooth that reads them reds, and
    the run is green with the plan still approving the proof. With a tooth that reads neither,
    both readings are hollow and the run is red."""
    proves0 = {PRIOR: {"1": TOOTH}}
    proves1 = {PRIOR: {"1": TOOTH}, FX: {"1": TOOTH}}
    repo, commons, berths, shas = _world(_proof_src(proves0, [SUBJ], True),
                                         _proof_src(proves1, [SUBJ], True))
    f = _measure(repo, commons, berths, {TOOTH: [SUBJ, MOD]})
    readings = (f.get("subject") or {}).get("readings") or {}
    assert set(readings) == {SUBJ, MOD}, (readings, f["reasons"])
    for rel in (SUBJ, MOD):
        assert readings[rel]["anchor"] == shas["c0"] and readings[rel]["ticket"] == PRIOR, readings[rel]
        assert readings[rel]["redded"] == [TOOTH], readings[rel]
    assert f.get("approved") == {PROOF: "plan"}, f.get("approved")
    assert f["verdict"] == "green", f["reasons"]

    repo, commons, berths, _ = _world(_proof_src(proves0, [SUBJ], True),
                                      _proof_src(proves1, [SUBJ], True))
    f = _measure(repo, commons, berths, {TOOTH: [UNREL]})
    readings = (f.get("subject") or {}).get("readings") or {}
    assert set(readings) == {SUBJ, MOD} and not any(r["redded"] for r in readings.values()), readings
    assert any(str(r).startswith("hollow subject") for r in f["reasons"]), f["reasons"]
    assert f["verdict"] == "red", f["reasons"]


def test_nothing_to_revert_reads_unmeasured_red_and_the_plan_still_approves():
    """A new proof naming only its own ticket, scanning a file no PROVES ticket ever touched: no
    subject can be reverted, so the run is red 'unmeasured' while approved still reads "plan". The
    two standing teeth that read this shape green now read it red (bf1cd5d79805 and af394c12b62a,
    each loaded from its file, so the reverted file is the one run)."""
    repo, commons, berths, _ = _world(None, _proof_src({FX: {"1": TOOTH}}, [UNREL], False))
    f = _measure(repo, commons, berths, {TOOTH: [UNREL]})
    assert not (f.get("subject") or {}).get("readings"), f.get("subject")
    assert not f["measured"], f["measured"]
    assert f.get("approved") == {PROOF: "plan"}, f.get("approved")
    assert _unmeasured(f), f["reasons"]
    assert not any("measured nothing" in r for r in f["reasons"]), f["reasons"]
    assert f["verdict"] == "red", f["reasons"]
    for name, tooth in (
            ("test_the_tester_records_an_approved_proofs_only_build",
             "test_a_plan_naming_every_skipped_file_approves_the_writes_seals_plan_and_asks_nothing"),
            ("test_the_8p_question_opens_beside_records",
             "test_instrument_and_record_skips_are_approved_by_the_plan")):
        spec = importlib.util.spec_from_file_location(f"t8c19_{name}", _HERE / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert hasattr(mod, tooth), (name, tooth)
        getattr(mod, tooth)()


def test_a_proves_block_put_back_as_it_stood_reds_the_tooth_that_reads_it():
    """FX's build re-keys PRIOR's dangling key ("2" named no tooth) and adds its own. Putting the
    block back as it stood before the build reds the tooth that reads the proof, and the run is
    green. When no declared tooth reads the block, putting it back is no reading at all, and with
    nothing else to revert the run is red 'unmeasured'."""
    proves0 = {PRIOR: {"1": TOOTH, "2": "test_gone"}}
    proves1 = {PRIOR: {"1": TOOTH}, FX: {"1": KEYS}}
    repo, commons, berths, shas = _world(_proof_src(proves0, None, False),
                                         _proof_src(proves1, None, False))
    f = _measure(repo, commons, berths, {TOOTH: [UNREL], KEYS: [PROOF]})
    readings = (f.get("subject") or {}).get("readings") or {}
    key = f"{PROOF}::PROVES"
    assert set(readings) == {key}, (readings, f["reasons"])
    assert readings[key]["redded"] == [KEYS] and readings[key]["ticket"] == FX, readings[key]
    assert readings[key]["anchor"] == f["commit"], (readings[key], f["commit"])
    assert f["verdict"] == "green", f["reasons"]

    repo, commons, berths, _ = _world(_proof_src(proves0, None, False),
                                      _proof_src(proves1, None, False))
    f = _measure(repo, commons, berths, {TOOTH: [UNREL], KEYS: [UNREL]})
    assert not (f.get("subject") or {}).get("readings"), f.get("subject")
    assert _unmeasured(f) and f["verdict"] == "red", f["reasons"]


def test_only_akiens_answer_bound_to_the_ticket_lifts_an_unmeasured_run():
    """The unmeasured world of tooth 2. A question the ticket names, bound to FX, answered by
    Akien: green, approved names the question id. Open, bound elsewhere, answered by another hand,
    or answered but not named in the ticket's questions field: red 'unmeasured'."""
    from cairn.tools.question import question as question_mod
    src = _proof_src({FX: {"1": TOOTH}}, [UNREL], False)
    qid = "open-8c19f1x70001"
    repo, commons, berths, _ = _world(None, src, questions=[qid])
    _question(commons, qid)
    f = _measure(repo, commons, berths, {TOOTH: [UNREL]})
    assert f["verdict"] == "green", f["reasons"]
    assert f.get("approved") == {PROOF: qid}, f.get("approved")
    q = question_mod.read(qid, commons / "questions")   # the record clearance re-reads at PROVED
    assert q["resolved"] and q["ticket"] == FX and q["answered_by"].startswith("Akien"), q

    cases = {
        "open": dict(named=True, kw=dict(resolved=False)),
        "bound to another ticket": dict(named=True, kw=dict(ticket="0000aaaa0000")),
        "answered by another hand": dict(named=True, kw=dict(answered_by="cc (session-1.scope)")),
        "not named in the ticket": dict(named=False, kw={}),
    }
    for label, c in cases.items():
        repo, commons, berths, _ = _world(None, src, questions=[qid] if c["named"] else [])
        _question(commons, qid, **c["kw"])
        f = _measure(repo, commons, berths, {TOOTH: [UNREL]})
        assert f["verdict"] == "red" and _unmeasured(f), (label, f["reasons"])
        assert f.get("approved") == {PROOF: "plan"}, (label, f.get("approved"))


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
