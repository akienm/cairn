"""Teeth for ticket 32978fb58c94 — /sail seals through `cairn test --seal`, not a network seal.

After d80360545e91 retired the network seal, get_isolation('netns') raises, so a SKILL.md that
tells the builder to seal with ``run_proof(..., isolation="netns")`` hands every voyage an
instruction that fails. The falsifier is the skill text itself: no ``isolation="netns"``, and
the seal step names ``cairn test --seal``. Reads skills/sail/SKILL.md only.

Run:  cd ~/dev/src/cairn && bin/cairn test skills/sail/proofs/test_sail_seals_through_cairn_test.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

# What this proof reads as text, declared so its seal stales when those bytes move
# (ticket fa90a440617d; the reader is cairn/tools/proof_reads).
SCANS = ["skills/sail/SKILL.md"]

PROVES = {
    "fa90a440617d": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "32978fb58c94": {
        "all": "test_the_seal_step_names_cairn_test_seal_and_no_network_seal",
    },
}

_SKILL_MD = Path(__file__).resolve().parent.parent / "SKILL.md"
_SEAL_HEADING = "## 4. Journal PROVEME, then seal"


def _seal_step(text: str) -> str:
    """The body of step 4, up to the next '## ' heading ('' when the heading is gone)."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith(_SEAL_HEADING)), None)
    if start is None:
        return ""
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end])


def test_the_seal_step_names_cairn_test_seal_and_no_network_seal():
    text = _SKILL_MD.read_text(encoding="utf-8")
    assert text.count('isolation="netns"') == 0, "SKILL.md still names the retired network seal"
    step = _seal_step(text)
    assert step, f"no {_SEAL_HEADING!r} heading in SKILL.md"
    assert "cairn test --seal" in step, f"step 4 does not name `cairn test --seal`:\n{step}"
    print("step 4 seals through `cairn test --seal`; no isolation=\"netns\" in SKILL.md")


def test_it_declares_every_file_it_reads_as_text():
    """Ticket fa90a440617d clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal. Read through the one shared reader,
    cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket fa90a440617d clause 2: every file this proof declares it reads lies in its own component,
    skills/sail/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("skills/sail/")]
    assert outside == [], f"declared reads outside skills/sail/: {outside}"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
