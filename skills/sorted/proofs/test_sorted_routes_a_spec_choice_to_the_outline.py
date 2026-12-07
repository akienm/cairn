"""/sorted's skill sends a spec choice to the outline, not to the inbox (ticket 626235419cb6) — teeth a hollow build could not pass.

Outline 0.6.2 (Akien): questions live in the outline and nowhere else; the questions/ inbox and
`cairn question` are deprecated for now. 0.6.1: a choice CC can answer is a hypothesis with a WATCHME,
never a question. The skill told the caster to `cairn question open` a spec choice and to
`cairn question rebind` questions raised at /intent.

  1. SKILL.md sends a spec choice to a `[Q#n]` line (`--next-qnum`) and a CC choice to a hypothesis
     with a WATCHME; it names neither `cairn question open` nor `cairn question rebind`; and where a door still opens an inbox
     question it says to answer `--measured` and names that a red against a deprecated mechanism;
  2. the same check reds a skill text missing any of them, or still saying either verb;
  3. every repo file this proof reads as text is declared (SCANS or import);
  4. every declared read lies in skills/sorted/.

Run: bin/cairn test skills/sorted/proofs/test_sorted_routes_a_spec_choice_to_the_outline.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO))

PROVES = {
    "626235419cb6": {
        "1": "test_the_skill_sends_a_spec_choice_to_the_outline",
        "2": "test_the_check_reds_a_skill_that_sends_a_spec_choice_to_the_inbox",
        "3": "test_it_declares_every_file_it_reads_as_text",
        "4": "test_it_reads_only_its_own_component",
    },
}

SCANS = ["skills/sorted/SKILL.md"]

DEPRECATED = ("cairn question open", "cairn question rebind")


def _lacks(skill: str) -> list:
    lacks = [f"the skill still says `{v}` (outline 0.6.2)" for v in DEPRECATED if v in skill]
    if "[Q#n]" not in skill or "--next-qnum" not in skill:
        lacks.append("the skill never sends a spec choice to a [Q#n] outline line")
    if "hypothesis" not in skill or "WATCHME" not in skill:
        lacks.append("the skill never sends a choice CC can answer to a hypothesis with a WATCHME")
    if "--measured" not in skill or "red against a deprecated mechanism" not in skill:
        lacks.append("the skill never says a door's inbox question is answered --measured, as a red")
    return lacks


def test_the_skill_sends_a_spec_choice_to_the_outline():
    skill = (_REPO / "skills" / "sorted" / "SKILL.md").read_text(encoding="utf-8")
    assert _lacks(skill) == [], _lacks(skill)


def test_the_check_reds_a_skill_that_sends_a_spec_choice_to_the_inbox():
    good = ("a CC choice is a hypothesis with a WATCHME; a spec choice is a [Q#n] line, cairn outlinecheck "
            "--next-qnum; a door's question is answered --measured, a red against a deprecated mechanism.\n")
    assert _lacks(good) == [], _lacks(good)
    for cut in ("[Q#n]", "--next-qnum", "hypothesis", "WATCHME", "--measured", "red against a deprecated mechanism"):
        assert _lacks(good.replace(cut, "")), f"passed a skill without {cut!r}"
    for v in DEPRECATED:
        assert _lacks(good + f"it needs Akien → `{v} --ticket <id>`\n"), f"passed a skill still saying {v!r}"


def test_it_declares_every_file_it_reads_as_text():
    """Clause 3: every repo file this proof reads as text is named in SCANS or imported, read through
    the one shared reader, cairn/tools/proof_reads (d039c5541d1a)."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Clause 4: every file this proof declares it reads lies in skills/sorted/ (RULE 1, outline 19.6)."""
    outside = [s for s in SCANS if not s.startswith("skills/sorted/")]
    assert outside == [], f"declared reads outside skills/sorted/: {outside}"


if __name__ == "__main__":
    failed = 0
    for name in PROVES["626235419cb6"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as e:  # noqa: BLE001 — the reason is the record
            failed += 1
            print(f"  FAIL  {name}: {type(e).__name__}: {str(e)[:300]}")
    sys.exit(1 if failed else 0)
