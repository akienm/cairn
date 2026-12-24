"""The tester names a proof whose wall passed its budget at the moment it measures it (facc427a5070).

The at-rest tooth this replaces (test_the_slow_tester_proofs_declare_a_limit) read every tester
seal's wall_s against the 120 s default. It went stale-green on 2026-12-23: a timed-out run
writes no seal, so the four proofs that outgrew the default left nothing for it to read, and a
SCANS over validations/ would have been circular (the orchestrator, 2026-12-23). So the check
moved to the event: run_proof marks ``evidence.over_budget`` whenever a run times out or
completes past its budget (the declared PROOF_TIMEOUT_S, else the 120 s default). It does this
in run_proof because the hand seal (cli), the hollow and the reseal door all time proofs there.
The reseal door echoes the mark into its return and its trouble. A green past its budget keeps
its verdict and posts one NOTICE, never a trouble: the verdict stands, and a budget bump is
CC's to make (orchestrator, 2026-12-24). The notice carries the proof, the wall, the budget and
a suggested budget of wall x 1.5 rounded up to 10 s, so the reader acts without measuring
again. If nobody bumps it, the next run past it times out, and the door raises the trouble.

Every tooth imports the tester INSIDE its body, so a reverted device.py, notices.py or reseal.py
reds a tooth instead of breaking this file's import. The fixtures run in a scratch tree, and
the store's door is a recorder, so nothing lands on disk.
"""
from __future__ import annotations

import ast
import contextlib
import json
import math
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"facc427a5070": {
    "1": "test_a_timeout_returns_and_files_its_wall_and_budget",
    "2": "test_a_green_past_its_budget_posts_one_notice_and_under_posts_none",
    "3": "test_the_at_rest_tooth_is_retired",
}, "8383a32d20c5": {
    "5": "test_a_green_past_its_budget_posts_one_notice_and_under_posts_none",
}, "9d6a99d336bd": {
    "1": "test_a_green_past_its_budget_posts_one_notice_and_under_posts_none",
}, "b22470333a14": {
    "1": "test_a_green_past_its_budget_posts_one_notice_and_under_posts_none",
}, "f95d805d8b14": {
    "1": "test_a_green_past_its_budget_posts_one_notice_and_under_posts_none",
}, "96bbadca3c0b": {
    "1": "test_a_green_past_its_budget_posts_one_notice_and_under_posts_none",
}, "df5bc66e8afa": {
    "3": "test_a_green_past_its_budget_posts_one_notice_and_under_posts_none",
}}

# Tooth 3 reads the time-limit proof's source as text (0236's lesson: a proof declares what it
# reads as text, so a change to that file reruns this one).
SCANS = ["cairn/devices/tester/proofs/test_a_proof_declares_its_own_time_limit.py"]

_TOOTH = 'PROVES = {"aaaaaaaaaaaa": {"1": "test_fixture_tooth"}}\n'
_SLEEPS_30 = "import time\n" + _TOOTH + "time.sleep(30)\nprint('ok   test_fixture_tooth')\n"
_SLEEPS_2 = "import time\n" + _TOOTH + "time.sleep(2)\nprint('ok   test_fixture_tooth')\n"

_TIME_LIMIT_PROOF = (_REPO_ROOT / "cairn" / "devices" / "tester" / "proofs"
                     / "test_a_proof_declares_its_own_time_limit.py")
_RETIRED = "test_the_slow_tester_proofs_declare_a_limit"


def _fixture(prefix: str, body: str) -> Path:
    root = scratch_dir(prefix) / "fixture_component"
    (root / "proofs").mkdir(parents=True)
    proof = root / "proofs" / "test_fixture.py"
    proof.write_text(body)
    return proof


@contextlib.contextmanager
def _store(home: Path):
    """read_validations answers nothing; persist_validation records; notices land in ``home``."""
    import cairn.tools.validation_store.validation_store as vs
    from cairn.devices.tester import notices
    persisted: list = []
    saved = (vs.read_validations, vs.persist_validation, notices.HOME)
    vs.read_validations = lambda proof_path=None, **kw: []
    vs.persist_validation = lambda record, **kw: persisted.append(record) or "recorded"
    notices.HOME = home
    try:
        yield persisted
    finally:
        vs.read_validations, vs.persist_validation, notices.HOME = saved


@contextlib.contextmanager
def _default_budget(seconds: int):
    """Stand the 120 s default down to ``seconds`` so a 2 s fixture runs past it."""
    from cairn.devices.tester import device
    saved = device.DEFAULT_BUDGET_S
    device.DEFAULT_BUDGET_S = seconds
    try:
        yield
    finally:
        device.DEFAULT_BUDGET_S = saved


class _Raiser:
    def __init__(self):
        self.raised: list = []

    def raise_trouble(self, identity, **kw):
        self.raised.append({"identity": identity, **kw})

    def clear_trouble(self, identity, **kw):
        pass


def _suggested(wall: float) -> int:
    return int(math.ceil(wall * 1.5 / 10.0)) * 10


def _notices(home: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(home.glob("n-*.json"))] \
        if home.is_dir() else []


def test_a_timeout_returns_and_files_its_wall_and_budget():
    from cairn.devices.tester import reseal as door
    proof = _fixture("cairn-facc-1-", "PROOF_TIMEOUT_S = 1\n" + _SLEEPS_30)
    raiser = _Raiser()
    with _store(proof.parents[2] / "notices") as persisted:
        out = door.reseal(proof, raiser=raiser, timeout=120)
    assert out.get("outcome") == "timeout", out
    assert persisted == [], f"a timeout wrote a seal: {[r.get('verdict') for r in persisted]}"
    mark = out.get("over_budget")
    assert isinstance(mark, dict), f"the timeout's return carries no over_budget: {out}"
    assert mark.get("budget") == 1 and mark.get("source") == "declared", mark
    wall = mark.get("wall_s")
    assert isinstance(wall, float) and 1.0 <= wall < 30, mark
    assert mark.get("suggested_budget") == _suggested(wall), mark
    filed = [r for r in raiser.raised if (r.get("detail") or {}).get("over_budget")]
    assert filed and filed[0]["detail"]["over_budget"] == mark, \
        f"the trouble's detail does not carry the mark: {raiser.raised}"


def test_a_green_past_its_budget_posts_one_notice_and_under_posts_none():
    from cairn.devices.tester import reseal as door
    from cairn.devices.tester.device import TesterDevice
    # through run_proof's own seal (cairn test --seal's path)
    proof = _fixture("cairn-facc-2-", _SLEEPS_2)
    home = proof.parents[2] / "notices"
    with _default_budget(1), _store(home) as persisted:
        rec = TesterDevice().run_proof(proof, sink="validations", caller="proof-fixture",
                                       timeout=60, isolation="none",
                                       scratch_sweep={"skipped": "proof fixture"})
    assert rec["verdict"] == "green", rec["evidence"].get("stderr_tail")
    assert [r["verdict"] for r in persisted] == ["green"], "the verdict did not stand"
    mark = rec["evidence"].get("over_budget")
    assert isinstance(mark, dict), f"a green past its budget carries no mark: {rec['evidence']}"
    assert mark.get("budget") == 1 and mark.get("source") == "default", mark
    wall = mark["wall_s"]
    assert 2.0 <= wall < 60 and mark.get("suggested_budget") == _suggested(wall), mark
    posted = _notices(home)
    assert len(posted) == 1, f"one notice expected, found {len(posted)}: {posted}"
    text = posted[0]["line"] + "\n" + posted[0]["diff"]
    for part in (str(proof), str(wall), "1s", str(_suggested(wall))):
        assert part in text, f"the notice does not carry {part!r}: {text}"

    # through the reseal door's green branch
    proof = _fixture("cairn-facc-3-", _SLEEPS_2)
    home = proof.parents[2] / "notices"
    raiser = _Raiser()
    with _default_budget(1), _store(home) as persisted:
        out = door.reseal(proof, raiser=raiser, timeout=60)
    assert out.get("outcome") in ("sealed", "resealed"), out
    assert isinstance(out.get("over_budget"), dict), f"the door's return carries no mark: {out}"
    assert len(_notices(home)) == 1, _notices(home)
    assert raiser.raised == [], f"a green past budget raised a trouble: {raiser.raised}"

    # a run under its budget posts nothing and carries no mark
    proof = _fixture("cairn-facc-4-", _SLEEPS_2)
    home = proof.parents[2] / "notices"
    with _default_budget(60), _store(home):
        rec = TesterDevice().run_proof(proof, sink="validations", caller="proof-fixture",
                                       timeout=60, isolation="none",
                                       scratch_sweep={"skipped": "proof fixture"})
    assert rec["verdict"] == "green", rec["evidence"].get("stderr_tail")
    assert "over_budget" not in rec["evidence"], rec["evidence"]["over_budget"]
    assert _notices(home) == [], _notices(home)


def test_the_at_rest_tooth_is_retired():
    tree = ast.parse(_TIME_LIMIT_PROOF.read_text(encoding="utf-8"))
    defined = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert _RETIRED not in defined, f"{_RETIRED} is still defined in {_TIME_LIMIT_PROOF.name}"
    assert _RETIRED not in _TIME_LIMIT_PROOF.read_text(encoding="utf-8").split("PROVES =", 1)[-1] \
        .split("}}", 1)[0], f"a PROVES key still names {_RETIRED}"
    door_tooth = "test_a_green_past_its_budget_posts_one_notice_and_under_posts_none"
    for ticket, n in (("8383a32d20c5", "5"), ("9d6a99d336bd", "1"), ("b22470333a14", "1"),
                      ("f95d805d8b14", "1"), ("96bbadca3c0b", "1"), ("df5bc66e8afa", "3")):
        assert PROVES.get(ticket, {}).get(n) == door_tooth, \
            f"{ticket} #{n} is not repointed to the door tooth: {PROVES.get(ticket)}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
