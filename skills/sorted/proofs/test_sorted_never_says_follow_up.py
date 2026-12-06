"""No /sorted surface says follow-up (ticket 5ee0ecc4cea0) — teeth a hollow build could not pass.

Ticket bc7b64626405 renamed follow-ups to spawned questions; its proof,
cairn/tools/question/proofs/test_question_links.py, swept skills/sorted and read its SKILL.md from outside. RULE 1 (outline 19.6): a ticket's proofs measure only its own component, so the
check moves here, to the component whose files it reads (the Q#222/223 ruling).

  1. no SKILL.md, .py, probe or charter of /sorted (proofs, validations, history and state aside) says
     follow-up;
  2. the same check names a follow-up line and passes a pre-build reader;
  3. every repo file this proof reads as text is declared (SCANS or import);
  4. every declared read lies in skills/sorted/.

Run: bin/cairn test skills/sorted/proofs/test_sorted_never_says_follow_up.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO))

PROVES = {
    "5ee0ecc4cea0": {
        "1": "test_no_sorted_surface_says_follow_up",
        "2": "test_the_check_names_a_teller_and_passes_a_pre_build_reader",
        "3": "test_it_declares_every_file_it_reads_as_text",
        "4": "test_it_reads_only_its_own_component",
    },
}

SCANS = ["skills/sorted/*.md", "skills/sorted/*.py", "skills/sorted/intention+why.json",
         "skills/sorted/probes/*.py"]

_WORD = re.compile(r"follow[-_]ups?\b", re.IGNORECASE)


def _tellers(rel: str, text: str) -> list:
    """Each line of ``text`` that says follow-up in any form (the flag, the kwarg, the field), except a
    reader of pre-build records that says so on the same line."""
    return [f"{rel}:{n}" for n, line in enumerate(text.splitlines(), 1)
            if _WORD.search(line) and "pre-build" not in line and "pre-2026-09-14" not in line]


def test_the_check_names_a_teller_and_passes_a_pre_build_reader():
    assert _tellers("x", "a = 1\nopen a follow-up\n") == ["x:2"], "the check missed a follow-up line"
    assert _tellers("x", "--follow_ups\n") == ["x:1"], "the check missed the flag spelling"
    assert _tellers("x", "reads follow-up in pre-build records\n") == [], "the check named a pre-build reader"


def test_no_sorted_surface_says_follow_up():
    base = _REPO / "skills" / "sorted"
    tellers = []
    for p in sorted(base.glob("*.md")):
        tellers += _tellers(str(p.relative_to(_REPO)), p.read_text(encoding="utf-8"))
    for p in sorted(base.glob("*.py")):
        tellers += _tellers(str(p.relative_to(_REPO)), p.read_text(encoding="utf-8"))
    for p in sorted((base / "probes").glob("*.py")):
        tellers += _tellers(str(p.relative_to(_REPO)), p.read_text(encoding="utf-8"))
    charter = base / "intention+why.json"
    tellers += _tellers("skills/sorted/intention+why.json", charter.read_text(encoding="utf-8"))
    assert tellers == [], f"/sorted still says follow-up: {tellers[:6]}"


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
    for _name, _fn in list(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            try:
                _fn()
                print(f"PASS {_name}")
            except BaseException as exc:  # noqa: BLE001 — every tooth reports, red or raising
                failed += 1
                print(f"FAIL {_name}: {type(exc).__name__}: {str(exc)[:300]}")
    sys.exit(1 if failed else 0)
