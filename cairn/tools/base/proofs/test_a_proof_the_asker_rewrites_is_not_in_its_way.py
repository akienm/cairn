"""Proof for ticket ab70f1230215 — a proof the asking ticket rewrites is never in its own way.

Measured 2026-12-22: clearance parked 607be82223f4 behind e95b5d93cff0 and f942a413f26d. The three
inferenceproxy proofs were red only through the teeth 607b deletes, and 607b's bounds.in named all
three, so 607b waited on f942, which could not prove while 607b's tooth redded it. A proof the
asker writes is resealed by the asker's own build and read again at its PROVED crossing, so it is
not a block knowable before BUILDME (ticket 6e39b0ae47eb's why).

  1. a red proof whose PROVES names unproved ticket Y, standing in a component X writes, is not
     named by red_first_in_the_way(X) when X's bounds.in names that proof's path;
  2. the same red proof is still named [Y] when X writes the component but not that proof.

One tooth carries both outcomes. Outcome 2 alone is a guard: it passes before the build too, so a
hollow revert could never red it. Once named test_a_red_proof_the_asker_does_not_write_still_blocks,
it now runs inside the tooth the revert does red, so the build is measured through both claims.

Every tooth runs in a scratch world: a repo whose component ``comp`` is X's owner and holds Y's
red-first proof sealed red, and a commons holding X and Y. Only transitions.red_first_in_the_way
is called (RULE 1: this proof measures cairn/tools/base).

    bin/cairn test cairn/tools/base/proofs/test_a_proof_the_asker_rewrites_is_not_in_its_way.py
"""

from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "ab70f1230215": {
        "1": "test_a_red_proof_the_asker_writes_is_not_in_its_way",
        "2": "test_a_red_proof_the_asker_writes_is_not_in_its_way",
    },
}

_CHARTER = "intention" + "+why.json"
_X, _Y = "0ab70f123021", "0ab70f123022"
_RED = "comp/proofs/test_red_first.py"


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, newline="\n")
    return path


def _plan(commons: Path, tid: str, owner: str, at: str, writes: list[str]) -> None:
    steps = ["THINKME", "TICKETME", "BUILDME", "PROVEME", "PROVED"]
    wf = "code-seam@v2: " + " -> ".join(f"[{s}:waiting]" if s == at else s for s in steps)
    _write(commons / "tickets" / f"{tid}-the-fixture.json", json.dumps({
        "id": tid, "owning_intention": f"{owner}/{_CHARTER}", "workflow_and_state": wf,
        "bounds": {"in": writes, "out": ["every other component"]},
        "outcomes": [{"n": 1, "claim": "fixture", "writes_to": writes, "reads": [], "after": []}]},
        indent=2) + "\n")


@contextmanager
def _world(x_writes: list[str]):
    """X at TICKETME owned by comp, writing ``x_writes``; Y at BUILDME owned by other; comp holds
    a proof whose PROVES names Y, sealed red."""
    from cairn.tools.scratch import scratch
    t = Path(scratch.scratch_dir("testing-ab70f1230215-own-way-"))
    repo, commons = t / "repo", t / "commons"
    for comp in ("comp", "other"):
        _write(repo / comp / _CHARTER, "{}\n")
    _write(repo / "comp" / "code.py", "X = 1\n")
    _write(repo / _RED, 'PROVES = {"%s": {"1": "test_one"}}\n' % _Y)
    _write(repo / "comp" / "validations" / "test_red_first.json", json.dumps(
        [{"verdict": "green", "date": "2026-12-21T00:00:00"},
         {"verdict": "red", "date": "2026-12-22T00:00:00"}], indent=2) + "\n")
    _plan(commons, _X, "comp", "TICKETME", x_writes)
    _plan(commons, _Y, "other", "BUILDME", ["other/" + _CHARTER])
    yield {"repo": repo, "tickets": commons / "tickets"}


def test_a_red_proof_the_asker_writes_is_not_in_its_way():
    from cairn.tools.base import transitions
    with _world(["comp/code.py", _RED]) as w:
        got = transitions.red_first_in_the_way(_X, repo=w["repo"], tickets_dir=w["tickets"])
        assert got == [], f"X rewrites {_RED}, yet its red stands in X's way: {got}"
    with _world(["comp/code.py"]) as w:
        got = transitions.red_first_in_the_way(_X, repo=w["repo"], tickets_dir=w["tickets"])
        assert [(Path(g["proof"]).name, g["ticket"]) for g in got] == [("test_red_first.py", _Y)], \
            f"X does not write {_RED}, so Y's red must still stand in its way: {got}"


_TEETH = [test_a_red_proof_the_asker_writes_is_not_in_its_way]

if __name__ == "__main__":
    failed = 0
    for _fn in _TEETH:
        try:
            _fn()
            print(f"PASS {_fn.__name__}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
            failed += 1
            print(f"FAIL {_fn.__name__}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
