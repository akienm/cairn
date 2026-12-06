"""the inbox renderer never says follow-up (ticket 39ceeb3a5c7e) — teeth a hollow build could not pass.

Ticket bc7b64626405 renamed follow-ups to spawned questions; its proof,
cairn/tools/question/proofs/test_question_links.py, swept cairn/tools/operator_inbox/inbox.py from outside. RULE 1 (outline 19.6): a ticket's proofs measure only its own component, so the
check moves here, to the component whose files it reads (the Q#222/223 ruling).

  1. cairn/tools/operator_inbox/inbox.py says follow-up on no line but a pre-build reader's;
  2. the same check names a follow-up line and passes a pre-build reader;
  3. every repo file this proof reads as text is declared (SCANS or import);
  4. every declared read lies in cairn/tools/operator_inbox/.

Run: bin/cairn test cairn/tools/operator_inbox/proofs/test_the_inbox_never_says_follow_up.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO))

PROVES = {
    "39ceeb3a5c7e": {
        "1": "test_the_inbox_renderer_never_says_follow_up",
        "2": "test_the_check_names_a_teller_and_passes_a_pre_build_reader",
        "3": "test_it_declares_every_file_it_reads_as_text",
        "4": "test_it_reads_only_its_own_component",
    },
}

SCANS = ["cairn/tools/operator_inbox/inbox.py"]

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


def test_the_inbox_renderer_never_says_follow_up():
    text = (_REPO / "cairn" / "tools" / "operator_inbox" / "inbox.py").read_text(encoding="utf-8")
    tellers = _tellers("cairn/tools/operator_inbox/inbox.py", text)
    assert tellers == [], f"the inbox renderer still says follow-up: {tellers[:6]}"


def test_it_declares_every_file_it_reads_as_text():
    """Clause 3: every repo file this proof reads as text is named in SCANS or imported, read through
    the one shared reader, cairn/tools/proof_reads (d039c5541d1a)."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Clause 4: every file this proof declares it reads lies in cairn/tools/operator_inbox/ (RULE 1, outline 19.6)."""
    outside = [s for s in SCANS if not s.startswith("cairn/tools/operator_inbox/")]
    assert outside == [], f"declared reads outside cairn/tools/operator_inbox/: {outside}"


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
