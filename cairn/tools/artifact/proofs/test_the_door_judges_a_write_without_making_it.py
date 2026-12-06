#!/usr/bin/env python3
"""Proof that the artifact door judges a write without making it (ticket 85972dc944bd).

WHY. codemother's commons machine lands an ask of several writes by calling ``artifact.write``
for each in turn. Its own judge checks only shape and root, so the door's refusals fire one
write at a time: on 2026-12-06 a retire ask's record landed and its citing ticket was refused
as non-canonical, leaving the record on disk with "nothing written" in the reply (the orphans
are at ~/.akien/temp/retire-orphans-20261206/). Judging every write before writing any needs
the door's refusals callable on their own. ``artifact.judge(path, content, verb=)`` is that:
the very refusals ``write`` raises, raised here, and nothing written or journaled.

Teeth, one per falsifier clause (PROVES below), over a scratch world (``set_diagnostic_roots``):
  (1) judge raises the Refused write raises, word for word, for a non-canonical JSON record, a
      rewrite of an append-only .jsonl and an append that drops a list entry; the file and the
      journal are unchanged after each judge;
  (2) judge admits a canonical new ticket: it says the write would be journaled under the
      CairnCommons root, the file stays absent and the journal unchanged; write then lands it;
  (3) the one-writer rule reads the caller of judge: a certificate judged from this proof is
      refused naming this proof's function, never the door's own frame;
  (4) a path outside the jurisdiction is judged as an unjournaled write and nothing lands.

    bin/cairn test cairn/tools/artifact/proofs/test_the_door_judges_a_write_without_making_it.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

# Bound at CALL time, never at import, so a reverted subject reds the teeth instead of
# crashing the reader.
A = None  # type: ignore[assignment]

PROVES = {"85972dc944bd": {
    "1": "test_judge_refuses_what_write_refuses_and_nothing_moves",
    "2": "test_judge_admits_a_canonical_record_and_writes_nothing",
    "3": "test_the_writer_rule_reads_the_caller_of_judge",
    "4": "test_a_path_outside_the_jurisdiction_is_judged_unjournaled",
}}

FAILURES: list[str] = []
TICKET = {"id": "abc123def456", "title": "a proof world — ticket", "list": ["a", "b"]}


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def _canonical(doc) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def _world(tmp: Path) -> Path:
    commons = tmp / "CairnCommons"
    (commons / "tickets").mkdir(parents=True)
    (commons / "certificates").mkdir()
    (commons / "tickets" / "_charter+why.json").write_text(json.dumps({"plan_fields": sorted(TICKET)}) + "\n")
    cairn = tmp / "cairn"
    cairn.mkdir()
    for r in (commons, cairn):
        subprocess.run(["git", "-C", str(r), "init", "-q"], check=True)
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": cairn, "parked": tmp / "parked"})
    return commons


def _refusal(call) -> str | None:
    try:
        call()
    except A.Refused as exc:
        return str(exc)
    return None


def test_judge_refuses_what_write_refuses_and_nothing_moves(commons: Path, cairn: Path) -> None:
    t = commons / "tickets" / "abc123def456-a-proof-world.json"
    A.write(t, _canonical(TICKET), verb="cast", why="proof: the standing canonical record")
    log = commons / "tickets" / "abc123def456-a-proof-world.log.jsonl"
    A.write(log, '{"n": 1}\n', verb="append", why="proof: the standing log")
    hist = cairn / "history.json"
    A.write(hist, _canonical([]), verb="append", why="proof: an empty standing list")
    cases = [
        ("non-canonical", t, json.dumps(TICKET, indent=1) + "\n", "cast"),
        ("rewrite of a .jsonl", log, '{"n": 2}\n', "append"),
        ("append dropping an entry", t, _canonical(["only"]), "append"),
    ]
    bad = []
    for label, path, body, verb in cases:
        before = {p: p.read_bytes() for p in (t, log, hist)}
        journals = {r: A.journal_path(r).read_bytes() for r in (commons, cairn) if A.journal_path(r).exists()}
        said = _refusal(lambda: A.judge(path, body, verb=verb))
        moved = ({p: p.read_bytes() for p in (t, log, hist)} != before
                 or {r: A.journal_path(r).read_bytes() for r in journals} != journals)
        wrote = _refusal(lambda: A.write(path, body, verb=verb, why=f"proof: {label}"))
        if said is None:
            bad.append(f"{label}: judge admitted it")
        elif said != wrote:
            bad.append(f"{label}: judge said {said[:80]!r}, write said {str(wrote)[:80]!r}")
        elif moved:
            bad.append(f"{label}: judge moved a file or a journal")
    check("test_judge_refuses_what_write_refuses_and_nothing_moves", not bad, "; ".join(bad)[:300])


def test_judge_admits_a_canonical_record_and_writes_nothing(commons: Path) -> None:
    t = commons / "tickets" / "def456abc123-judged-first.json"
    journal = A.journal_path(commons)
    before = journal.read_bytes() if journal.exists() else None
    try:
        got = A.judge(t, _canonical(TICKET), verb="cast")
    except A.Refused as exc:
        check("test_judge_admits_a_canonical_record_and_writes_nothing", False, f"refused: {exc}")
        return
    after = journal.read_bytes() if journal.exists() else None
    landed = A.write(t, _canonical(TICKET), verb="cast", why="proof: the judged write lands")
    ok = (isinstance(got, dict) and got.get("journaled") is True and got.get("root") == "CairnCommons"
          and after == before and landed["journaled"] and t.read_text() == _canonical(TICKET))
    check("test_judge_admits_a_canonical_record_and_writes_nothing", ok,
          f"judge said {got}; journal moved={after != before}")


def test_the_writer_rule_reads_the_caller_of_judge(commons: Path) -> None:
    c = commons / "certificates" / "abc123def456.cert.json"
    said = _refusal(lambda: A.judge(c, _canonical({"id": "abc123def456"}), verb="certify")) or ""
    me = "test_the_writer_rule_reads_the_caller_of_judge"
    ok = "only cairn/tools/base/gate_class.py:TransitionGate.certify writes" in said and me in said \
        and not c.exists()
    check(me, ok, said[:220] or "judge admitted a certificate from a proof")


def test_a_path_outside_the_jurisdiction_is_judged_unjournaled(tmp: Path) -> None:
    out = tmp / "scratch.json"
    try:
        got = A.judge(out, json.dumps(TICKET, indent=1), verb="cast")
    except A.Refused as exc:
        check("test_a_path_outside_the_jurisdiction_is_judged_unjournaled", False, f"refused: {exc}")
        return
    ok = isinstance(got, dict) and got.get("journaled") is False and got.get("root") is None and not out.exists()
    check("test_a_path_outside_the_jurisdiction_is_judged_unjournaled", ok, f"judge said {got}")


def main() -> int:
    global A
    try:
        from cairn.tools.artifact import artifact as door
    except Exception as exc:  # noqa: BLE001 — the reverted world is the case this handles
        print(f"the subject cairn.tools.artifact.artifact does not load: {exc!r}")
        for n in PROVES["85972dc944bd"].values():
            check(n, False, "subject absent")
        return 1
    A = door
    with tempfile.TemporaryDirectory(prefix="cairn-door-judges-proof-") as d:
        tmp = Path(d)
        try:
            commons = _world(tmp)
            for tooth in (lambda: test_judge_refuses_what_write_refuses_and_nothing_moves(commons, tmp / "cairn"),
                          lambda: test_judge_admits_a_canonical_record_and_writes_nothing(commons),
                          lambda: test_the_writer_rule_reads_the_caller_of_judge(commons),
                          lambda: test_a_path_outside_the_jurisdiction_is_judged_unjournaled(tmp)):
                try:
                    tooth()
                except Exception as exc:  # noqa: BLE001 — one tooth's crash reds that tooth only
                    name = tooth.__code__.co_names[0] if tooth.__code__.co_names else "a tooth"
                    check(name, False, f"crashed: {exc!r}")
        finally:
            A.set_diagnostic_roots(None)
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
