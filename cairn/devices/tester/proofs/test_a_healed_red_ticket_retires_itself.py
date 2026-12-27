"""Proof: a healed red ticket retires itself (ticket 5df82631b2f6).

Measured 2026-12-26: 120 open tester-cast "the red proof ..." tickets sat at TICKETME, 119 of
them over a proof whose latest seal was green. Outline 17.11.7.2 lets a fixit cross BUILDME only
on a proof that is red on disk now, so a ticket whose red was fixed by other work can never move.
The tester, which cast them, now retires one to SUPERSEDED (Akien's answer
CairnCommons/questions/open-bb5a0ceb8991.json: "ANYTHING can be superceeded by proof something
else works better") when four clauses hold together: the latest seal is green; ``standing``
reads proven (the fingerprint is current); the seal is dated after the ticket's cast; and every
tooth the ticket named red (keys ``red:<rel>::<name>`` in ``measured[].how``, the whole-file
key named after the proof's stem, or ``*``, read as the file) is in the seal's teeth_green.
``superseded_by`` names the seal, ``<validations rel>@<seal date>``. The write goes through
codemother's commons client ``write_all`` (resolved at call time, so this proof's recorder
sees it), never through cross(): these tickets had no voyage under way in any component.

Four teeth, one per outcome:

  1. A copy of 05912c132e46, its cursor re-rendered open (ticket f0e7f3a6fe28) (test_ground_loop.py, sealed green 12-23, cast 12-16, its
     named teeth all green) retires: [SUPERSEDED], superseded_by '<validations rel>@<date>',
     and the write's why carries the proof's red-ticket count over the store it was handed
     ('red-ticket count <n>').
  2. Three variants of that copy hold, their bytes unchanged: cast after the seal (12df055f9830's
     case), a named tooth not in teeth_green (83781a2cf67c's), and standing reading not proven
     (8fea07a0ab35's case; the reader is patched, see _not_proven). The variants are derived from
     05912's copy rather than copied from the three live tickets, so a later legitimate reseal
     of their proofs cannot turn this tooth.
  3. ``reseal`` on a proof that reads proven calls ``red_tickets.retire_healed`` for it and
     carries the result; a retire that raises prints one line and the outcome stays unchanged.
  4. ``cairn test --retire-healed`` over a scratch store holding the retiring copy and a holding
     variant prints exactly one RETIRED line, for 05912's copy.

Every write lands in a scratch commons (scratch_dir); the house commons is never written.

    python3 cairn/devices/tester/proofs/test_a_healed_red_ticket_retires_itself.py
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.base import ticket_file  # noqa: E402

PROVES = {
    "5df82631b2f6": {
        "1": "test_a_healed_red_ticket_is_superseded_by_its_seal",
        "2": "test_a_red_ticket_whose_heal_is_not_proven_holds",
        "3": "test_a_green_reseal_retires_its_healed_ticket",
        "4": "test_the_sweep_prints_exactly_the_retired_ids",
    },
    # the red the fixture's byte copy caused (f0e7f3a6fe28): sealed green and hollow-measured
    "f0e7f3a6fe28": {"1": "test_a_healed_red_ticket_is_superseded_by_its_seal"},
}

PROOF_TIMEOUT_S = 240

_HOUSE_TICKETS = Path.home() / "dev" / "src" / "CairnCommons" / "tickets"
_HEALED = "05912c132e46"
_REL = "cairn/devices/cairn/machines/ground_loop/proofs/test_ground_loop.py"


def _store() -> Path:
    """A scratch ticket store holding a copy of 05912c132e46 (plan, state, log) that OWNS its
    cursor: open at [TICKETME:waiting], rendered through transitions.render, never the house's.

    WHY THE CURSOR IS RE-RENDERED (ticket f0e7f3a6fe28, orchestrator's ruling 2026-12-27: the
    tooth was wrong, the code right). This fixture was a byte copy, so it carried whatever state
    the house ticket stood at. On 2026-12-26 19:28 this ticket's own sweep retired the house
    05912c132e46 to [SUPERSEDED] (commons 4df12d476), and from then on every copy was terminal
    before the tooth ran: teeth 1, 2 and 4 went red on the next reseal (land 4d2d153a8) with the
    retire code unchanged. The copy is now put back where a red ticket stands when it is cast,
    and the sweep's ``superseded_by`` is dropped, so no later house write can turn these teeth.
    No assertion moved and no tooth was removed."""
    from cairn.tools.base.transitions import Workflow, load_class_def, render
    tickets = scratch_dir("healed_red_ticket_fixture_commons_") / "tickets"
    tickets.mkdir()
    shutil.copyfile(_HOUSE_TICKETS / "_charter+why.json", tickets / "_charter+why.json")
    for f in _HOUSE_TICKETS.glob(f"{_HEALED}-*"):
        shutil.copyfile(f, tickets / f.name)
    plan = _plan(tickets, _HEALED)
    doc = ticket_file.read_ticket(plan)
    path = tuple(load_class_def("code-seam")["workflow_versions"]["v2"]["path"])
    doc["workflow_and_state"] = render(Workflow(node_class="code-seam", version="v2", path=path,
                                                cursor=0, objects=tuple(None for _ in path)),
                                       "TICKETME")
    doc.pop("superseded_by", None)
    for wpath, _verb, text in ticket_file.rewrite_writes(plan, doc, verb="cast"):
        Path(wpath).write_text(text, encoding="utf-8")
    return tickets


def _plan(tickets: Path, tid: str) -> Path:
    hits = ticket_file.plans_of(tid, tickets)
    assert len(hits) == 1, (tid, hits)
    return hits[0]


def _variant(tickets: Path, tid: str, change) -> Path:
    """A copy of 05912's copy under a new id, with ``change(doc)`` applied; returns its plan."""
    src = _plan(tickets, _HEALED)
    prefix = src.name[len(_HEALED):]
    for f in tickets.glob(f"{_HEALED}-*"):
        shutil.copyfile(f, tickets / (tid + f.name[len(_HEALED):]))
    plan = tickets / (tid + prefix)
    doc = ticket_file.read_ticket(plan)
    doc["id"] = tid
    change(doc)
    for path, _verb, text in ticket_file.rewrite_writes(plan, doc, verb="cast"):
        Path(path).write_text(text, encoding="utf-8")
    return plan


def _bytes(tickets: Path, tid: str) -> dict:
    return {f.name: f.read_bytes() for f in sorted(tickets.glob(f"{tid}-*"))}


@contextlib.contextmanager
def _recorded_writes():
    """Record every write_all call red_tickets makes, and still perform it."""
    from cairn.devices.codemother.tools.commons_client import client
    real, calls = client.write_all, []

    def rec(writes, why, **kw):
        calls.append({"writes": list(writes), "why": why})
        return real(writes, why, **kw)

    client.write_all = rec
    try:
        yield calls
    finally:
        client.write_all = real


def _retire(rel: str, tickets: Path, repo: Path = _REPO_ROOT):
    from cairn.devices.tester import red_tickets
    return red_tickets.retire_healed(rel, repo=repo, tickets_dir=tickets)


def test_a_healed_red_ticket_is_superseded_by_its_seal():
    from cairn.tools.validation_store.validation_store import read_validations, validations_path_for
    tickets = _store()
    seal = read_validations(str(_REPO_ROOT / _REL))[-1]
    with _recorded_writes() as calls:
        out = _retire(_REL, tickets)
    assert list(out) == [_HEALED], out
    doc = ticket_file.read_ticket(_plan(tickets, _HEALED))
    assert doc["workflow_and_state"].endswith("[SUPERSEDED]"), doc["workflow_and_state"]
    vrel = Path(validations_path_for(str(_REPO_ROOT / _REL))).relative_to(_REPO_ROOT).as_posix()
    assert doc.get("superseded_by") == f"{vrel}@{seal['date']}", doc.get("superseded_by")
    assert len(calls) == 1, calls
    # the count is over the store retire_healed was handed: this one holds only the copy
    assert "red-ticket count 1" in calls[0]["why"], calls[0]["why"]


@contextlib.contextmanager
def _not_proven():
    """validation_store.standing reading 'not proven' for 05912's proof, every other read real.
    A patched reader, not a scratch repo: standing resolves a closure against the repo its own
    code lives in, so a proof copied to a scratch repo reads not proven whatever its bytes
    (measured 2026-12-26), and the tooth would not isolate the clause."""
    from cairn.tools.validation_store import validation_store as vs
    real = vs.standing

    def fake(path, *a, **kw):
        if Path(path).as_posix().endswith(_REL):
            return {"proven": False, "why": "fixture: the fingerprint moved under the seal",
                    "seal": None}
        return real(path, *a, **kw)

    vs.standing = fake
    try:
        yield
    finally:
        vs.standing = real


def test_a_red_ticket_whose_heal_is_not_proven_holds():
    tickets = _store()
    _variant(tickets, "a0castafter1", lambda d: d.update(cast="2099-01-01", date="2099-01-01"))
    _variant(tickets, "a0toothred01", lambda d: d.update(measured=list(d.get("measured") or []) + [
        {"when": "2026-12-26", "saw": "a tooth not in teeth_green",
         "how": f"keys red:{_REL}::test_no_such_tooth_was_ever_green"}]))
    # the healed original leaves this store, so a hold here is the variants' own
    for f in tickets.glob(f"{_HEALED}-*"):
        f.unlink()
    held = ("a0castafter1", "a0toothred01")
    before = {t: _bytes(tickets, t) for t in held}
    assert _retire(_REL, tickets) in ([], ()), "a variant retired"
    for t in held:
        assert _bytes(tickets, t) == before[t], f"{t} changed"
    stale = _store()
    before = _bytes(stale, _HEALED)
    with _not_proven():
        assert _retire(_REL, stale) in ([], ()), "a stale fingerprint retired"
    assert _bytes(stale, _HEALED) == before
    _a_same_day_seal_before_the_cast_holds()


def _cast_line(tickets: Path, tid: str, at: str) -> None:
    """A journal cast line (``sha_before`` absent) for ``tid``'s plan in the scratch commons."""
    import json
    from cairn.tools.artifact import artifact as door
    jp = door.journal_path(tickets.parent)
    entry = {"at": at, "path": f"tickets/{_plan(tickets, tid).name}", "sha_before": "absent",
             "sha_after": "fixture", "verb": "cast"}
    with open(jp, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def _same_day(tickets: Path, tid: str, cast_at_shift_h: float | None) -> Path:
    """A variant cast on the seal's own local day; with a journal cast line ``shift`` hours from
    the seal when ``cast_at_shift_h`` is given, else the day alone on record."""
    from datetime import timedelta
    from cairn.devices.tester import red_tickets
    from cairn.tools.validation_store.validation_store import read_validations
    seal = red_tickets._local(str(read_validations(str(_REPO_ROOT / _REL))[-1]["date"]))
    day = seal.date().isoformat()
    plan = _variant(tickets, tid, lambda d: d.update(cast=day, date=day))
    if cast_at_shift_h is not None:
        _cast_line(tickets, tid, (seal + timedelta(hours=cast_at_shift_h)).isoformat())
    return plan


def _a_same_day_seal_before_the_cast_holds():
    """Outcome 2's same-day case (orchestrator rung 4, 2026-12-26): a seal on the cast day holds
    when the day alone is on record, and when the journal's cast line is later than the seal;
    the same seal against a cast line earlier that day retires, so the hold is the clause's."""
    tickets = _store()
    _same_day(tickets, "a0samedayd01", None)
    _same_day(tickets, "a0samedayj01", +1)
    for f in tickets.glob(f"{_HEALED}-*"):
        f.unlink()
    held = ("a0samedayd01", "a0samedayj01")
    before = {t: _bytes(tickets, t) for t in held}
    assert _retire(_REL, tickets) in ([], ()), "a same-day seal before the cast retired"
    for t in held:
        assert _bytes(tickets, t) == before[t], f"{t} changed"
    control = _store()
    _same_day(control, "a0samedayj02", -1)
    for f in control.glob(f"{_HEALED}-*"):
        f.unlink()
    assert list(_retire(_REL, control)) == ["a0samedayj02"], "a seal after a same-day cast held"


def test_a_green_reseal_retires_its_healed_ticket():
    from cairn.devices.tester import red_tickets, reseal
    from cairn.tools.validation_store.validation_store import standing
    assert standing(str(_REPO_ROOT / _REL))["proven"], "fixture: 05912's proof must read proven"
    # the hook hands no store: the default must resolve to the live one (a read, nothing written)
    ix = red_tickets.open_index()
    assert Path(ix["tickets"]).is_dir() and Path(ix["commons"]).is_dir(), ix["tickets"]
    seen, had = [], getattr(red_tickets, "retire_healed", None)

    def rec(rel, **kw):
        seen.append(rel)
        return ["a0recorded01"]

    def boom(rel, **kw):
        raise RuntimeError("the commons machine is away")

    trouble = scratch_dir("healed_red_ticket_fixture_troubles_")
    try:
        red_tickets.retire_healed = rec
        r = reseal.reseal(_REPO_ROOT / _REL, trouble_root=trouble)
        assert r["outcome"] == "unchanged", r
        assert seen == [_REL], seen
        assert r.get("retired") == ["a0recorded01"], r
        red_tickets.retire_healed = boom
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            r = reseal.reseal(_REPO_ROOT / _REL, trouble_root=trouble)
        assert r["outcome"] == "unchanged", r
        lines = [ln for ln in buf.getvalue().splitlines() if "the commons machine is away" in ln]
        assert len(lines) == 1, buf.getvalue()
    finally:
        if had is None:
            red_tickets.__dict__.pop("retire_healed", None)
        else:
            red_tickets.retire_healed = had


def test_the_sweep_prints_exactly_the_retired_ids():
    from cairn.devices.tester import cli, red_tickets
    tickets = _store()
    _variant(tickets, "a0castafter2", lambda d: d.update(cast="2099-01-01", date="2099-01-01"))
    saved = red_tickets.ROOTS.get("tickets")
    red_tickets.ROOTS["tickets"] = tickets
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["--retire-healed"])
    finally:
        red_tickets.ROOTS["tickets"] = saved
    retired = [ln for ln in buf.getvalue().splitlines() if ln.lstrip().startswith("RETIRED")]
    assert rc == 0, buf.getvalue()
    assert len(retired) == 1 and _HEALED in retired[0], buf.getvalue()
    assert "a0castafter2" not in buf.getvalue().split("RETIRED", 1)[-1].split("\n", 1)[0]


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
