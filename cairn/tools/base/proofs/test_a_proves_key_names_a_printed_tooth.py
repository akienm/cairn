"""Proof for ticket e32a70291ece — a PROVES key names a tooth its proof prints, or BUILDME refuses it.

Measured 2026-12-16: 83eb0e01ec78 and bf5bc0caa322 each crossed BUILDME with a PROVES key that
named a tooth bare ("each_shimmed_device_resolves") while the proof, pytest-style, printed it as
"test_each_shimmed_device_resolves". The BUILDME crossing passed, and the hollow reading then
reported a tooth that ran green as "not green at HEAD", three times, before the key was compared
to the printed name. So the BUILDME lane every_outcome_has_its_claim, which already reads the
ticket's outcomes, also reads the PROVES each of them keys in the ticket's red-first proofs:

  1. a key that names neither a tooth the proof's seal printed nor a function the proof defines
     is a finding in that lane, naming the key, the proof and the printed name to use;
  2. a key that is a printed label (an ok()-style tooth that is no function) or a function the
     proof defines (a tooth skipped on this box prints nothing) is no finding;
  3. a ticket whose proofs carry no seal yet, or declare nothing for it, has no finding here:
     nothing was printed to compare against.

Every tooth runs in a scratch world from the scratch door: a repo whose component ``comp`` is the
ticket's owner and holds its proof and validation, and a tickets directory holding the plan.

    bin/cairn test cairn/tools/base/proofs/test_a_proves_key_names_a_printed_tooth.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "e32a70291ece": {
        "1": "test_a_key_the_proof_never_prints_is_refused_naming_the_printed_name",
        "2": "test_a_printed_label_or_a_defined_tooth_passes",
        "3": "test_no_seal_or_no_declaration_leaves_nothing_to_compare",
    },
}

_T = "0e32a70291e1"
_CHARTER = "intention" + "+why.json"


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, newline="\n")
    return path


def _world(tag: str, keys: dict, *, defs: list[str], printed_red: list[str], seal: bool = True):
    """A repo with component comp holding a proof whose PROVES keys ``keys`` for _T, defining
    ``defs``, sealed red with ``printed_red`` when ``seal``; a tickets dir holding _T's plan."""
    from cairn.tools.scratch import scratch
    t = Path(scratch.scratch_dir(f"testing-e32a70291ece-{tag}-"))
    repo, tickets = t / "repo", t / "tickets"
    _write(repo / "comp" / _CHARTER, "{}\n")
    _write(repo / "comp" / "code.py", "X = 1\n")
    body = "PROVES = %r\n\n" % {_T: keys} + "".join(f"def {d}():\n    pass\n\n" for d in defs)
    _write(repo / "comp" / "proofs" / "test_p.py", body)
    if seal:
        _write(repo / "comp" / "validations" / "test_p.json", json.dumps(
            [{"verdict": "red", "date": "2026-12-16T00:00:00",
              "evidence": {"teeth_green": [], "teeth_red": printed_red}}], indent=2) + "\n")
    _write(tickets / f"{_T}-the-fixture.json", json.dumps({
        "id": _T, "owning_intention": f"comp/{_CHARTER}",
        "workflow_and_state": "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED",
        "outcomes": [{"n": n, "claim": f"claim {n}", "writes_to": ["comp/code.py"], "reads": [], "after": []}
                     for n in (1, 2)],
        "bounds": {"in": ["comp/code.py"], "out": ["every other component"]}}, indent=2) + "\n")
    return repo, tickets


def _lane(repo: Path, tickets: Path) -> list[dict]:
    from cairn.tools.base import transitions
    return transitions.outcomes_awaiting_claims(_T, repo=repo, tickets_dir=tickets)


def test_a_key_the_proof_never_prints_is_refused_naming_the_printed_name():
    repo, tickets = _world("bare", {"1": "each_device_resolves", "2": "test_two"},
                           defs=["test_each_device_resolves", "test_two"],
                           printed_red=["test_each_device_resolves", "test_two"])
    found = _lane(repo, tickets)
    assert len(found) == 1, f"one key names no printed tooth, so one finding: {found}"
    f = found[0]
    assert f["method"] == "every_outcome_has_its_claim", f"the finding rides the existing lane: {f}"
    assert f["actual"] == "each_device_resolves", f"the finding names the key as declared: {f}"
    assert f["values"]["use"] == ["test_each_device_resolves"], f"it names the printed name to use: {f}"
    assert f["values"]["clause"] == "1" and f["values"]["proof"].endswith("comp/proofs/test_p.py"), f
    # the same slip on a proof that crashed before printing a tooth is still read from its def
    repo, tickets = _world("bare-unprinted", {"1": "each_device_resolves"},
                           defs=["test_each_device_resolves"], printed_red=[])
    found = _lane(repo, tickets)
    assert [x["values"]["use"] for x in found] == [["test_each_device_resolves"]], found


def test_a_printed_label_or_a_defined_tooth_passes():
    repo, tickets = _world("label", {"1": "the count is said twice", "2": "test_skipped_on_this_box"},
                           defs=["test_skipped_on_this_box"], printed_red=["the count is said twice"])
    assert _lane(repo, tickets) == [], "a printed label and a defined-but-unprinted tooth are both teeth"


def test_no_seal_or_no_declaration_leaves_nothing_to_compare():
    repo, tickets = _world("unsealed", {"1": "never_printed_anywhere"}, defs=["main"],
                           printed_red=[], seal=False)
    assert _lane(repo, tickets) == [], "an unsealed proof printed nothing, so there is nothing to compare"
    repo, tickets = _world("other", {}, defs=["test_x"], printed_red=["test_x"])
    (repo / "comp" / "proofs" / "test_p.py").write_text(
        'PROVES = {"000000000000": {"1": "nope"}}\n', newline="\n")
    assert _lane(repo, tickets) == [], "a proof that declares another ticket is not this ticket's"


def main() -> int:
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    return print_teeth_main(__file__)


if __name__ == "__main__":
    sys.exit(main())
