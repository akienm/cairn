"""/sail's skill tells the builder how to rehearse, before the BUILDME crossing (ticket b89085a2f28a) — teeth a hollow build could not pass.

Ticket a0b0231dde70 re-aimed it 2026-11-02: the rehearsal lane is retired until a learner reads the
records, and the skill still says how to rehearse and dispose a gap when one runs. The check was tooth 12
of cairn/machines/rehearsal/proofs/test_rehearsal.py, which read skills/sail/SKILL.md from outside. RULE 1 (outline 19.6): a ticket's proofs measure only its own component, so the
check moves here, to the component whose files it reads (the Q#222/223 ruling).

  1. SKILL.md names `cairn rehearse <ticket-id>`, the retired `the_ticket_was_rehearsed` lane and `--decide`,
     and the rehearse step stands before "## 1. Journal BUILDME";
  2. the same check reds a skill text missing any of them, or with the step after BUILDME;
  3. every repo file this proof reads as text is declared (SCANS or import);
  4. every declared read lies in skills/sail/.

Run: bin/cairn test skills/sail/proofs/test_sail_sends_the_builder_to_rehearse_before_buildme.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO))

PROVES = {
    "b89085a2f28a": {
        "1": "test_the_skill_sends_the_builder_to_rehearse_before_buildme",
        "2": "test_the_check_reds_a_skill_that_skips_the_rehearsal_step",
        "3": "test_it_declares_every_file_it_reads_as_text",
        "4": "test_it_reads_only_its_own_component",
    },
}

SCANS = ["skills/sail/SKILL.md"]


def _lacks(skill: str) -> list:
    lacks = []
    if "cairn rehearse <ticket-id>" not in skill:
        lacks.append("the skill never tells the builder to rehearse")
    if "the_ticket_was_rehearsed" not in skill or "retired until a learner reads the records" not in skill:
        lacks.append("the skill never says the rehearsal lane is retired")
    if "--decide" not in skill:
        lacks.append("the skill never says how a gap is disposed")
    if not lacks and skill.index("cairn rehearse <ticket-id>") > skill.find("## 1. Journal BUILDME"):
        lacks.append("the rehearsal step must come before the BUILDME crossing")
    return lacks


def test_the_skill_sends_the_builder_to_rehearse_before_buildme():
    skill = (_REPO / "skills" / "sail" / "SKILL.md").read_text(encoding="utf-8")
    assert _lacks(skill) == [], _lacks(skill)


def test_the_check_reds_a_skill_that_skips_the_rehearsal_step():
    good = ("lane the_ticket_was_rehearsed is retired until a learner reads the records.\n"
            "Run cairn rehearse <ticket-id>; dispose with --decide.\n"
            "## 1. Journal BUILDME\n")
    assert _lacks(good) == [], _lacks(good)
    assert _lacks(good.replace("cairn rehearse <ticket-id>", "rehearse")), "passed a skill that never says rehearse"
    assert _lacks(good.replace("--decide", "")), "passed a skill that never says how a gap is disposed"
    late = "## 1. Journal BUILDME\n" + good.replace("## 1. Journal BUILDME\n", "")
    assert _lacks(late), "passed a skill whose rehearse step comes after BUILDME"


def test_it_declares_every_file_it_reads_as_text():
    """Clause 3: every repo file this proof reads as text is named in SCANS or imported, read through
    the one shared reader, cairn/tools/proof_reads (d039c5541d1a)."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Clause 4: every file this proof declares it reads lies in skills/sail/ (RULE 1, outline 19.6)."""
    outside = [s for s in SCANS if not s.startswith("skills/sail/")]
    assert outside == [], f"declared reads outside skills/sail/: {outside}"


if __name__ == "__main__":
    failed = 0
    for _name, _fn in list(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            try:
                _fn()
                print(f"PASS {_name}")
            except BaseException as exc:  # noqa: BLE001 — every tooth reports, red or raising
                failed += 1
                print(f"FAIL {_name}: {type(exc).__name__}: {str(exc)[:300]}")
    sys.exit(1 if failed else 0)
