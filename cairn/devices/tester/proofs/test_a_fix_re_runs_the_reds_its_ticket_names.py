"""Proof for ticket a52f0742edda — a ticket that fixed the world re-runs the reds its plan names.

WHAT IS BEING PROVED. Measured 2026-12-16: bus test_serve_returns_after_its_threads stayed sealed red
~5 h (12-15 23:26 to 12-16 20:44) over a world d575633a4bc3 had fixed by 09:14. The reseal's settled
lane skips a red whose closure has not moved, and d575's fix (store.py) lay outside that closure. The
red's tail named bus_proc_1766394_1713453607 and so did d575's plan. `cairn test --reseal --named-by
<ticket>` re-runs every proof whose latest seal is red and whose red tail carries an identifier the
ticket carries, with the settled lane off for that call.

EVERY TOOTH RUNS IN A SCRATCH ROOT, NEVER THE LIVE TREE: the seals and the ticket store are written
under scratch_dir, and reseal_all is replaced by a recorder, so nothing is run or sealed.
"""
from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROVES = {
    "a52f0742edda": {
        "1": "test_a_red_whose_tail_the_text_names_is_selected_and_no_other",
        "2": "test_named_by_hands_the_selection_to_the_reseal_with_the_settled_lane_off",
        "3": "test_an_unknown_ticket_runs_nothing_and_names_the_id",
    },
}

_TOKEN = "bus_proc_11_22"
_VAL = "valid" + "ations"
_TID = "aa11bb22cc33"


def _seal(root: Path, comp: str, stem: str, verdict: str, tail: str) -> Path:
    """A proof file and a one-record seal beside it, the shape the tester writes."""
    proofs = root / comp / "proofs"
    seals = root / comp / _VAL
    proofs.mkdir(parents=True, exist_ok=True)
    seals.mkdir(parents=True, exist_ok=True)
    proof = proofs / f"{stem}.py"
    proof.write_text("# fixture proof\n", encoding="utf-8")
    rec = {"verdict": verdict, "date": "2026-12-17",
           "evidence": {"stdout_tail": tail, "stderr_tail": "", "teeth_red": "[]"}}
    (seals / f"{stem}.json").write_text(json.dumps([rec]), encoding="utf-8")
    return proof


def _world() -> tuple[Path, dict]:
    root = scratch_dir("a52f-")
    named = _seal(root, "widget", "test_red_named", "red",
                  f"  FAIL  test_x  — AssertionError: ownerless table(s) stand, e.g. ['{_TOKEN}']\nRED")
    other = _seal(root, "widget", "test_red_other", "red",
                  "  FAIL  test_y  — AssertionError: timeout waiting on gizmo_77\nRED")
    green = _seal(root, "gadget", "test_green_named", "green", f"  PASS  test_z  ({_TOKEN})")
    return root, {"named": named, "other": other, "green": green}


def test_a_red_whose_tail_the_text_names_is_selected_and_no_other():
    from cairn.devices.tester import reseal as door
    root, p = _world()
    text = door.ticket_text({"id": _TID, "how": f"drop the leaked table {_TOKEN}.",
                             "outcomes": [{"claim": "the owner is named"}]})
    got = [x.resolve() for x in door.reds_named_by(text, root=root)]
    assert got == [p["named"].resolve()], got
    # a text naming nothing the reds carry selects nothing
    assert door.reds_named_by("an unrelated fix to the scheduler", root=root) == []
    # a token more than HOUSE_WORD_OVER texts carry is house vocabulary and selects nothing
    house = door.house_words([f"note {_TOKEN}"] * (door.HOUSE_WORD_OVER + 1) + ["other_word_42"])
    assert house == {_TOKEN}, house
    assert door.reds_named_by(text, root=root, common=house) == [], "a house word selected a red"
    # dates and short words are not identifiers
    assert door.identifiers("2026-11-08 bin/cairn db_domain") == set()
    # a plan's own keys are not identifiers: a key shaped like the token names nothing
    assert _TOKEN not in door.ticket_text({_TOKEN: "x"})


def _run_cli(argv, root: Path, tickets: Path):
    from cairn.devices.tester import cli
    from cairn.devices.tester import reseal as door
    from cairn.tools.base import ticket_file
    calls = []

    def fake_reseal_all(proofs, **kw):
        calls.append(([Path(x).resolve() for x in proofs], kw))
        return {"results": [], "red": [], "refusals": [], "counts": {}}

    saved = (door.REPO_ROOT, door.reseal_all, door.run_or_record, ticket_file._TICKETS)
    door.REPO_ROOT, door.reseal_all = root, fake_reseal_all
    door.run_or_record = lambda run, **kw: run()
    ticket_file._TICKETS = tickets
    out, err = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = cli.main(argv)
            except SystemExit as exc:       # argparse refusing a flag it does not know
                code = exc.code
    finally:
        door.REPO_ROOT, door.reseal_all, door.run_or_record, ticket_file._TICKETS = saved
    return code, calls, out.getvalue(), err.getvalue()


def _tickets(root: Path) -> Path:
    t = root / "tickets"
    t.mkdir()
    (t / f"{_TID}-a-fix-names-a-leaked-table.json").write_text(json.dumps({
        "id": _TID, "title": "a fix names a leaked table",
        "how": f"store.py refuses the tombstoned name before the insert ({_TOKEN})"}), encoding="utf-8")
    return t


def test_named_by_hands_the_selection_to_the_reseal_with_the_settled_lane_off():
    root, p = _world()
    code, calls, out, err = _run_cli(["--reseal", "--named-by", _TID], root, _tickets(root))
    assert len(calls) == 1, (calls, out, err)
    proofs, kw = calls[0]
    assert proofs == [p["named"].resolve()], proofs
    assert kw.get("skip_settled") is False, kw
    assert _TID in out, out


def test_an_unknown_ticket_runs_nothing_and_names_the_id():
    root, _ = _world()
    code, calls, out, err = _run_cli(["--reseal", "--named-by", "ffffffffffff"], root, _tickets(root))
    assert code != 0, (code, out, err)
    assert calls == [], calls
    assert "ffffffffffff" in err and "no ticket carries that id" in err, err


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
