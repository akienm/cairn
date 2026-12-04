"""Proof for ticket 50cb1869ad65: a red ticket the tester casts quotes outline 9.4.2.3.7.6 word for
word, and this proof reds when the outline's line and the template's quote part.

Measured 2026-12-03: the red cast's how paraphrased 9.4.2.3.7.6 ("records its decision" for the
outline's "carries that decision", the Law 8 sentence dropped), and the outline check read the
paraphrase as a conflict on 03b4 and 0611 (n=2); 9 questions cite the line.

The line is read out of the outline file each run: from its number to the next bullet,
whitespace-joined. The cast is the real one, built in the scratch world of
test_a_red_cast_asks_code_or_tooth_and_names_its_writes.py (all marked testing; the outline check,
which reads with a model, is stood down there).

  1. a red cast's how and its sorted berth's builder_check contain the line verbatim;
  2. the comparison is not vacuous: the line with one word swapped is not found in that how;
  3. the how says the red proof carries a PROVES key naming this ticket and writes_to names the
     red proof beside its validation, and the cast's outcome writes_to lists the red proof first.

    bin/cairn test cairn/devices/tester/proofs/test_a_red_cast_quotes_its_outline_line_verbatim.py
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"50cb1869ad65": {
    "1": "test_a_red_cast_quotes_the_outline_line_verbatim",
    "2": "test_a_one_word_change_parts_the_quote",
    "3": "test_a_red_cast_names_its_proves_key_and_writes_to"}}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = ["cairn/devices/cairn/requirements/09-codemother-device.md"]

OUTLINE = _REPO_ROOT / "cairn" / "devices" / "cairn" / "requirements" / "09-codemother-device.md"
NUMBER = "9.4.2.3.7.6"
_SIBLING = Path(__file__).with_name("test_a_red_cast_asks_code_or_tooth_and_names_its_writes.py")


def _line() -> str:
    """The bullet numbered 9.4.2.3.7.6, from after its number to the next bullet, joined."""
    text = OUTLINE.read_text(encoding="utf-8")
    m = re.search(r"-\s+" + re.escape(NUMBER) + r"\s+(.*?)(?=\n\s*-\s+\d+(?:\.\d+)+\s)", text, re.S)
    assert m, f"{NUMBER} not found in {OUTLINE}"
    return " ".join(m.group(1).split())


def _quotes(line: str, how: str) -> bool:
    return line in " ".join(how.split())


def _sibling():
    spec = importlib.util.spec_from_file_location("_red_cast_world_50cb", _SIBLING)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _red_cast(monkeypatch, tag: str):
    s = _sibling()
    w = s._world(f"50cb-{tag}", monkeypatch)
    try:
        doc = s._red(w)
        return s, doc, s._builder_check(doc)
    finally:
        s._restore()


def test_a_red_cast_quotes_the_outline_line_verbatim(monkeypatch):
    line = _line()
    assert len(line.split()) > 40, f"the parsed line is too short to be the bullet: {line!r}"
    _, doc, check = _red_cast(monkeypatch, "quote")
    assert _quotes(line, doc["how"]), f"the cast's how does not quote {NUMBER}:\n{line}\n---\n{doc['how']}"
    assert _quotes(line, check), f"builder_check does not quote {NUMBER}:\n{check}"
    assert NUMBER in doc["how"], doc["how"]


def test_a_one_word_change_parts_the_quote(monkeypatch):
    line = _line()
    words = line.split()
    i = words.index("question:")
    changed = " ".join(words[:i] + ["query:"] + words[i + 1:])
    _, doc, _check = _red_cast(monkeypatch, "parts")
    assert _quotes(line, doc["how"]), "the unchanged line must be found first, or this tooth is vacuous"
    assert not _quotes(changed, doc["how"]), "a one-word change still read as the quote"


def test_a_red_cast_names_its_proves_key_and_writes_to(monkeypatch):
    s, doc, _check = _red_cast(monkeypatch, "keys")
    how = " ".join(doc["how"].split())
    assert "The red proof carries a PROVES key naming this ticket" in how, how
    assert "writes_to names the red proof beside its validation" in how, how
    outcome = (doc.get("outcomes") or [{}])[0]
    assert outcome.get("writes_to", [None])[0] == s.PROOF, outcome


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
