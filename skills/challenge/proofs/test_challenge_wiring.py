"""Proof for skill:/challenge — the firing event is real (ticket
challenge-fires-at-intent, 2026-08-03).

WHAT ONLY THIS COMPONENT CAN BE ASKED. The seam's teeth
(cairn/machines/skill_block/proofs/test_skill_block.py) prove the intent door refuses an
unchallenged birth, and /intent's own proof holds its markdown and charter
together. What neither owns is THIS skill's claim about itself: that it has a
firing event at all — the defect the ticket measured was five questions that
included "prior art?" while nothing anywhere asked them (referenced three
times, fired zero, and a cadence claimed against a clock that did not exist).
These teeth pin the wiring from the challenge side: the event is named in this
skill's own text, the two skills' question sets cannot drift apart, and the
contract this skill's answers ride actually stands at the door it names.

    python3 skills/challenge/proofs/test_challenge_wiring.py     # exit 0 = green
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
REPO = SKILL_DIR.parents[1]
sys.path.insert(0, str(REPO))

from cairn.machines.skill_block import skill_block as sb  # noqa: E402

# What this proof reads as text, declared so its seal stales when those bytes move
# (a_proof_declares_what_it_reads_as_text, ticket d6b28bb73a08).
SCANS = ["skills/challenge/SKILL.md"]

# PROVES joined in f144131dee34: the proof had no seal standing over it (never sealed, or its
# horizon closed), and that ticket seals it; clause 1 is the seal standing green over
# the working tree, carried by every tooth below. No tooth removed.
PROVES = {"4b537fca8c64": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "f144131dee34": {"1": "test_the_door_this_skill_rides_actually_requires_it"}}

SKILL_MD = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")

# The five challenge questions as this skill asks them, mapped to the answer key
# each one lands in inside the intent packet's `challenge` field. Written down
# once, here — the drift detector between the asking skill and the carrying one.
ANSWERS = {"Better approach": "better_approach", "Prior art": "prior_art",
           "Hidden assumption": "hidden_assumption", "Real collision": "real_collision",
           "back up": "back_up"}


def test_this_skill_names_its_own_firing_event():
    """The ticket's whole point: a trigger that exists. The event (a node being
    born at /intent) and the ticket that ruled it must stand in THIS file's text —
    a skill that cannot say when it fires is the orphan this proof retires."""
    assert "firing event" in SKILL_MD.lower(), \
        "SKILL.md no longer names a firing event section"
    assert re.search(r"node birth|node being born", SKILL_MD, re.I), \
        "the event (a node being born) vanished from the skill's own text"
    assert "challenge-fires-at-intent" in SKILL_MD, \
        "the ruling ticket is no longer cited beside the event"


def test_no_live_clock_is_claimed():
    """The retired defect must not creep back: 'cadence' may survive only as the
    record of its own retirement, never as a live trigger in the description the
    picker reads."""
    header = SKILL_MD.split("\n---", 1)[0] if SKILL_MD.startswith("---") else ""
    assert "description:" in header, "the frontmatter split missed the header"
    assert "cadence" not in header.lower(), \
        "the description claims a cadence again — a schedule nothing runs"
    for line in SKILL_MD.splitlines():
        if "cadence" in line.lower():
            context = SKILL_MD[max(0, SKILL_MD.find(line) - 300):SKILL_MD.find(line) + 300]
            assert re.search(r"earlier|retire|described a schedule", context, re.I), \
                f"a live cadence claim is back: {line!r}"


def test_the_two_skills_question_sets_cannot_drift():
    """This skill asks five questions; the intent packet carries five answer keys.
    Every question stands in this skill's text; that each key stands in the contract the
    answers ride is the last tooth's, read through skill_block's public load_contract.
    That /intent's SKILL.md names each key is skills/intent's own tooth since ticket
    4b537fca8c64: a proof measures only its own component (RULE 1, outline 19.6; Q#222)."""
    for question, key in ANSWERS.items():
        assert re.search(re.escape(question), SKILL_MD, re.I), \
            f"question {question!r} vanished from this skill's text"


def test_the_door_this_skill_rides_actually_requires_it():
    """From the challenge side, re-checked end to end through the REAL charter:
    the contract the answers ride must exist at the door the text points at.
    Membership, never a snapshot — reworded whys survive, a dropped field reds."""
    c = sb.load_contract("intent")
    assert "challenge" in c["requires"], \
        "the intent door no longer requires the challenge pass — the wiring is cut"
    for key in ANSWERS.values():
        assert key in c["requires"]["challenge"], \
            f"the contract's why no longer names answer key {key!r}"


def test_it_declares_every_file_it_reads_as_text():
    """Ticket 4b537fca8c64 clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal (76a5e369f7b6). Read through the one shared
    reader, cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket 4b537fca8c64 clause 2: every file this proof declares it reads lies in its own component,
    skills/challenge/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("skills/challenge/")]
    assert outside == [], f"declared reads outside skills/challenge/: {outside}"


TEETH = [v for k, v in sorted(globals().items()) if k.startswith("test_")]

if __name__ == "__main__":
    failed = 0
    for tooth in TEETH:
        try:
            tooth()
            print(f"  green  {tooth.__name__}")
        except Exception as exc:
            failed += 1
            print(f"  RED    {tooth.__name__}: {exc}")
    print(f"\n{len(TEETH) - failed}/{len(TEETH)} teeth green")
    sys.exit(1 if failed else 0)
