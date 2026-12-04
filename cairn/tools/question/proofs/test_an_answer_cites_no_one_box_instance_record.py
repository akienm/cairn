#!/usr/bin/env python3
"""Proof for ticket f99a691109d3: a measured answer cites a record in the shared commons, never one
box's instance space.

Measured 2026-11-30: test_every_measured_answer_resolves_or_says_why (cdfc928cc5ff) sealed red on
akiendelllinux. 5 of 420 measured answers cite instance:///devices/cc/0/measurements/*.md, and those
files exist only on akiendell, in C:\\Users\\akien\\.cairn. 24 live answers cite instance:///. The
answer door accepted the instance root as durable, but a record there is one box's: the answer lives
in the shared commons and its citation resolves on one machine. A measurement an answer cites is
knowledge, and the three roots berth knowledge in the commons ("if losing it loses knowledge, it's
commons").

  (1) test_every_measured_answer_resolves_or_says_why's two live teeth pass;
  (2) no live answered question's measured is an instance:/// address, and each of the 24 re-cited
      answers names a cairncommons:///measurements/questions/ record that exists in the commons,
      its answered_by naming that address;
  (3) question.answer refuses a measured record under the instance root and writes nothing; the
      refusal names CairnCommons/measurements/questions/. The same answer citing a commons record
      is recorded by its cairncommons:/// address.

Teeth (1) and (2) read live data and write nothing. Tooth (3) runs in a scratch world: the artifact
door's diagnostic roots, with address.ROOTS["instance"] pointed at a scratch dir for the tooth's
length.

    bin/cairn test --exec 'python3 cairn/tools/question/proofs/test_an_answer_cites_no_one_box_instance_record.py'
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"f99a691109d3": {
    "1": "test_the_measured_answer_proof_reads_the_live_corpus_clean",
    "2": "test_no_live_answer_cites_one_box_instance_space",
    "3": "test_the_answer_door_refuses_an_instance_record",
}}

# The 24 answers re-cited by f99a691109d3, each to its commons berth.
RECITED = {
    "open-0d2c68c38eaa": "open-0d2c68c38eaa-measured.md",
    "open-0d878d4ccf49": "2026-09-23-dry-rehearsal-whole-list/3dfceaa272ec.json",
    "open-173fc582ea64": "open-173fc582ea64-measured.md",
    "open-19ebd74e20f1": "open-19ebd74e20f1-measured.md",
    "open-26d8c3fdeaf4": "open-26d8c3fdeaf4-measured.md",
    "open-486571200e86": "2026-09-23-dry-rehearsal-whole-list/71d1bbfa98b0.json",
    "open-535d5b2fdd6c": "1d98-comment-measured.md",
    "open-600478fbeebc": "open-600478fbeebc-measured.md",
    "open-657492d088ef": "39f238fe4767-retired-owners.json",
    "open-6d493bcba02a": "open-6d493bcba02a-measured.md",
    "open-7827868b451e": "2026-09-23-dry-rehearsal-whole-list/336a781018ba.json",
    "open-7ad7a0ff942b": "open-7ad7a0ff942b-measured.md",
    "open-7d7aea4d7a93": "2026-09-23-dry-rehearsal-whole-list/72e8e3509287.json",
    "open-7e3abbb276d1": "open-7e3abbb276d1-measured.md",
    "open-8052b6ca1904": "open-8052b6ca1904-measured.md",
    "open-8e725ce24ff8": "2026-09-23-dry-rehearsal-whole-list/728d393d70ed.json",
    "open-94bffa097602": "2026-09-23-dry-rehearsal-whole-list/201a37bf1613.json",
    "open-96f92cb3a322": "open-96f92cb3a322-measured.md",
    "open-b6bcb9aa6700": "2026-09-23-dry-rehearsal-whole-list/65b34c57ab71.json",
    "open-cd5220e7916c": "2026-09-23-dry-rehearsal-whole-list/6890cf7e4053.json",
    "open-d1b82c58bca2": "dc945_offwindows_run_20261122.txt",
    "open-e6412267ebf8": "instance-bin-links-20261110.txt",
    "open-f3557b9fe261": "verdict-20261129T043829-18d3b73ab670.json",
    "open-f6670117d396": "open-f6670117d396-measured.md",
}
BERTH = "measurements/questions/"


def _commons() -> Path:
    from cairn.tools.artifact import artifact as A
    A.set_diagnostic_roots(None)
    return Path(A.roots()["CairnCommons"])


def _sibling():
    p = Path(__file__).with_name("test_every_measured_answer_resolves_or_says_why.py")
    spec = importlib.util.spec_from_file_location("_measured_answer_sibling", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_measured_answer_proof_reads_the_live_corpus_clean() -> None:
    sib = _sibling()
    sib.test_every_live_measured_answer_resolves_or_is_marked()
    sib.test_every_live_address_resolves_and_answered_by_names_it()


def test_no_live_answer_cites_one_box_instance_space() -> None:
    commons = _commons()
    on_instance = []
    for f in sorted((commons / "questions").glob("open-*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        if rec.get("resolved") and str(rec.get("measured") or "").startswith("instance:///"):
            on_instance.append(rec["id"])
    assert not on_instance, f"{len(on_instance)} answers cite instance:///: {on_instance[:6]}"
    wrong = []
    for qid, tail in RECITED.items():
        rec = json.loads((commons / "questions" / f"{qid}.json").read_text(encoding="utf-8"))
        want = f"cairncommons:///{BERTH}{tail}"
        if not (rec.get("measured") == want and (commons / BERTH / tail).is_file()
                and want in (rec.get("answered_by") or "")):
            wrong.append((qid, rec.get("measured")))
    assert not wrong, f"{len(wrong)} of {len(RECITED)} not re-cited to the commons: {wrong[:5]}"


def test_the_answer_door_refuses_an_instance_record() -> None:
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base import address
    from cairn.tools.question import question as Q  # at call time: hollow reverts the subject
    from cairn.tools.scratch.scratch import scratch_dir
    base = scratch_dir("cairn-f99a-instance-proof-")
    old = address.ROOTS["instance"]
    try:
        commons, inst = base / "CairnCommons", base / "instance"
        qdir = commons / "questions"
        qdir.mkdir(parents=True)
        (commons / "tickets").mkdir()
        (base / "cairn").mkdir()
        A.set_diagnostic_roots({"CairnCommons": commons, "cairn": base / "cairn", "parked": base / "parked"})
        address.ROOTS["instance"] = inst
        rec = inst / "devices" / "cc" / "0" / "measurements" / "one-box-measured.md"
        rec.parent.mkdir(parents=True)
        rec.write_text("measured on one box\n", encoding="utf-8")
        q = Q.open_question("f99af0a7e000", "does one box's record settle this?", "the proof's question", root=qdir)
        qpath = qdir / f"{q['id']}.json"
        before = qpath.read_bytes()
        why = None
        try:
            Q.answer(q["id"], "it reads clean", spawned=[], measured=str(rec), root=qdir)
        except Q.Refused as exc:
            why = str(exc)
        assert why is not None, "an instance-space record was accepted as the measurement"
        assert "CairnCommons/measurements/questions/" in why, why
        assert qpath.read_bytes() == before, "the refused answer wrote the question file"
        good = commons / BERTH / "one-box-measured.md"
        good.parent.mkdir(parents=True)
        good.write_text("measured on one box, berthed in the commons\n", encoding="utf-8")
        ans = Q.answer(q["id"], "it reads clean", spawned=[], measured=str(good), root=qdir)
        want = f"cairncommons:///{BERTH}one-box-measured.md"
        assert ans["measured"] == want and ans["answered_by"].startswith("measurement: " + want), ans
    finally:
        address.ROOTS["instance"] = old
        A.set_diagnostic_roots(None)
        shutil.rmtree(base, ignore_errors=True)


def main() -> int:
    failed = 0
    for name in PROVES["f99a691109d3"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['f99a691109d3']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
