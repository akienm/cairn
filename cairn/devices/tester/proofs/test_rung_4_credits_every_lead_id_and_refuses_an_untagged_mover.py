"""Teeth for ticket 948ea93389e7: rung 4 credits every id that leads a commit subject, and refuses
a mover that names none.

Measured 2026-12-16 (F1): commit 4a971387b, subject "c713aade2516, 69e48109b261, b3bbf02c852a:
each proof keys its PROVES to its F1 ticket", moved two proofs. ``reseal._bound_walk`` read only
the FIRST id at the head of the subject, so rung 4 credited c713aade2516 alone with a change it
did not make, and the reseal under 69e48109b261 was refused naming c713. Over the last 400
commits that touched a proof, 55 named no ticket at the head of the subject; those movers were
attributed to nobody, silently, so a proof could move under rung 4 with no ticket given for it.

An id later in the subject is prose (most of 65 multi-id subjects repeat their own id as
"(PROVES <id>)"), so only the comma-separated list at the head is credited.

  (1) a commit led by "A, B:" credits both: A alone is refused naming B, and A,B is admitted;
  (2) an id cited later in the subject is not credited: A alone is admitted over "A: ... (C)";
  (3) a non-merge commit with no leading id that moved the proof is refused by name.

The world is a scratch git repo: a proof committed as v1 (the ladder's bound bytes, sealed red
under an open ladder), then the commits each tooth names. Fixture tickets are plain JSON in a
scratch tickets dir. ``reseal`` is imported inside each tooth.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.validation_store.validation_store import (  # noqa: E402
    persist_validation, source_fingerprint,
)
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROVES = {
    "948ea93389e7": {
        "1": "test_a_lead_list_credits_every_id_in_it",
        "2": "test_an_id_cited_later_in_the_subject_is_not_credited",
        "3": "test_an_untagged_mover_is_refused_by_its_commit",
    },
}

_A, _B, _C = "948eaaaa0001", "948ebbbb0002", "948ecccc0003"
_V1 = "def test_one():\n    assert 1\n"


def _git(root: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=fixture", "-c",
                           "user.email=fixture@localhost", *args], check=True,
                          capture_output=True, text=True, env=env).stdout


def _world(*commits: tuple[str, str]) -> Path:
    """v1 committed and sealed red under a ladder bound to it; then each ``(subject, text)``."""
    root = scratch_dir("cairn-rung4-lead-")
    proof = root / "widget" / "proofs" / "test_widget.py"
    proof.parent.mkdir(parents=True)
    proof.write_text(_V1, encoding="utf-8", newline="\n")
    bound = hashlib.sha256(proof.read_bytes()).hexdigest()
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "v1")
    ladder = {"proof_sha256": bound, "opened": "2026-12-16T06:00:00",
              "last_red": "2026-12-16T06:00:00", "passes": 1, "rung": 3,
              "trouble": "seal-red-fixture-widget", "ruling": None}
    persist_validation({
        "claim": "test_widget.py passes", "caller": "the ladder's fixture",
        "date": datetime.now().isoformat(timespec="seconds"), "method": "fixture",
        "verdict": "red", "falsifier": "the proof exits non-zero", "horizon": "until the proof changes",
        "evidence": {"source_fingerprint": source_fingerprint(str(proof)), "returncode": 1,
                     "seal": {"verdict": "open"}, "reseal_ladder": ladder}},
        proof_path=str(proof))
    for subject, text in commits:
        proof.write_text(text, encoding="utf-8", newline="\n")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", subject)
    return proof


def _tickets(proof: Path) -> Path:
    """One code-seam per id, each naming the proof in its bounds.in."""
    d = scratch_dir("cairn-rung4-lead-tickets-")
    for tid in (_A, _B, _C):
        (d / f"{tid}-fixture.json").write_text(json.dumps({
            "id": tid, "node_class": "code-seam", "bounds": {"in": [str(proof)], "out": []}}),
            encoding="utf-8")
    return d


def _ask(proof: Path, ruling: str):
    from cairn.devices.tester.reseal import rung4_refusal
    return rung4_refusal(proof, ruling, tickets_dir=_tickets(proof))


_NAMES_AB = f"# {_A} and {_B}: the assertion follows both\ndef test_one():\n    assert 1 == 1\n"
_NAMES_A = f"# {_A}: the assertion follows A\ndef test_one():\n    assert 1 == 1\n"


def test_a_lead_list_credits_every_id_in_it():
    proof = _world((f"{_A}, {_B}: one commit moves the proof for two tickets", _NAMES_AB))
    alone = _ask(proof, _A)
    assert isinstance(alone, str) and _B in alone, \
        f"{_A} alone must be refused naming {_B}, which leads the same subject: {alone!r}"
    both = _ask(proof, f"{_A},{_B}")
    assert both is None, f"every id in the lead list given together must lift rung 4: {both!r}"


def test_an_id_cited_later_in_the_subject_is_not_credited():
    proof = _world((f"{_A}: the proof follows A (cites {_C} in prose)", _NAMES_A))
    got = _ask(proof, _A)
    assert got is None, f"an id cited after the lead is prose, never a changer: {got!r}"


def test_an_untagged_mover_is_refused_by_its_commit():
    proof = _world((f"{_A}: the proof follows A", _NAMES_A),
                   ("a change to the widget proof that names no ticket",
                    _NAMES_A.replace("1 == 1", "1 == 1 and True")))
    sha = _git(proof.parent, "rev-parse", "--short=9", "HEAD").strip()
    got = _ask(proof, _A)
    assert isinstance(got, str) and sha in got and "names no ticket" in got, \
        f"a commit that moved the proof with no leading id must refuse, naming {sha}: {got!r}"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
