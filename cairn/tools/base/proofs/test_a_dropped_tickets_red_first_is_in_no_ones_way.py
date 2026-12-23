"""Proof for ticket ea4f2ecc350b — a dropped ticket's red-first is in no one's way.

Measured 2026-12-22: red proofs in cairn/devices/inferenceproxy name d97eae68962c and a9c0383eaee0,
both with the merged cursor at DROPPED, and ticket_proved returns False for each. So
red_first_in_the_way counted them as live unproved work and would park any ticket writing to
inferenceproxy behind work nobody will build. A drop already settles that the work is not coming.

  1. a red proof whose PROVES names ticket Y at cursor DROPPED, standing in a component X writes,
     is not named by red_first_in_the_way(X);
  2. the same red proof naming Y at a live unproved cursor (BUILDME) is still named [Y].

One tooth carries both outcomes. Outcome 2 alone passes before the build too, so a hollow revert
could never red it; inside the tooth that outcome 1 reds, the build is measured through both claims.
The dropped proof's seal stays red; only whose way it stands in changes (Law 9 untouched).

Every tooth runs in a scratch world: a repo whose component ``comp`` is X's owner and holds Y's
red-first proof sealed red, and a commons holding X and Y. Only transitions.red_first_in_the_way
is called (RULE 1: this proof measures cairn/tools/base).

    bin/cairn test cairn/tools/base/proofs/test_a_dropped_tickets_red_first_is_in_no_ones_way.py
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
    "ea4f2ecc350b": {
        "1": "test_a_dropped_tickets_red_first_is_in_no_ones_way",
        "2": "test_a_dropped_tickets_red_first_is_in_no_ones_way",
    },
}

_CHARTER = "intention" + "+why.json"
_X, _Y = "0ea4f2ecc351", "0ea4f2ecc352"
_RED = "comp/proofs/test_red_first.py"
_STEPS = ["THINKME", "TICKETME", "BUILDME", "PROVEME", "PROVED"]


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, newline="\n")
    return path


def _plan(commons: Path, tid: str, owner: str, at: str, writes: list[str]) -> None:
    steps = _STEPS + (["DROPPED"] if at == "DROPPED" else [])
    wf = "code-seam@v2: " + " -> ".join(
        (f"[{s}]" if s == "DROPPED" else f"[{s}:waiting]") if s == at else s for s in steps)
    _write(commons / "tickets" / f"{tid}-the-fixture.json", json.dumps({
        "id": tid, "owning_intention": f"{owner}/{_CHARTER}", "workflow_and_state": wf,
        "bounds": {"in": writes, "out": ["every other component"]},
        "outcomes": [{"n": 1, "claim": "fixture", "writes_to": writes, "reads": [], "after": []}]},
        indent=2) + "\n")


@contextmanager
def _world(y_at: str):
    """X at TICKETME owned by comp, writing comp/code.py; Y at ``y_at`` owned by other; comp holds
    a proof whose PROVES names Y, sealed red."""
    from cairn.tools.scratch import scratch
    t = Path(scratch.scratch_dir("testing-ea4f2ecc350b-dropped-way-"))
    repo, commons = t / "repo", t / "commons"
    for comp in ("comp", "other"):
        _write(repo / comp / _CHARTER, "{}\n")
    _write(repo / "comp" / "code.py", "X = 1\n")
    _write(repo / _RED, 'PROVES = {"%s": {"1": "test_one"}}\n' % _Y)
    _write(repo / "comp" / "validations" / "test_red_first.json", json.dumps(
        [{"verdict": "green", "date": "2026-12-21T00:00:00"},
         {"verdict": "red", "date": "2026-12-22T00:00:00"}], indent=2) + "\n")
    _plan(commons, _X, "comp", "TICKETME", ["comp/code.py"])
    _plan(commons, _Y, "other", y_at, ["other/" + _CHARTER])
    yield {"repo": repo, "tickets": commons / "tickets"}


def test_a_dropped_tickets_red_first_is_in_no_ones_way():
    from cairn.tools.base import transitions
    with _world("DROPPED") as w:
        got = transitions.red_first_in_the_way(_X, repo=w["repo"], tickets_dir=w["tickets"])
        assert got == [], f"Y is DROPPED, yet its red-first stands in X's way: {got}"
    with _world("BUILDME") as w:
        got = transitions.red_first_in_the_way(_X, repo=w["repo"], tickets_dir=w["tickets"])
        assert [(Path(g["proof"]).name, g["ticket"]) for g in got] == [("test_red_first.py", _Y)], \
            f"Y is live at BUILDME, so its red-first must still stand in X's way: {got}"


_TEETH = [test_a_dropped_tickets_red_first_is_in_no_ones_way]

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
