"""Proof for ticket ce3ec9d984fd — a proof that stubs the cast door records only what the real door
would admit.

Measured n=3: a tooth passed over a stubbed cast_ticket while the real door refused the same doc
(aeba375b8f64's key, 8a56a45b5460's fixture path, 8a56's no-record intent_berth reason). The door's
checks were inline, so a stub could copy only part of them. transitions now publishes:

  cast_lacks(doc, tickets_dir=None)  the door's judgment as a read: the lacks cast_ticket would
                                     raise, judged over a deep copy, writing nothing;
  recording_cast(docs)               a stand-in with cast_ticket's signature that refuses exactly
                                     what cast_ticket refuses and records the rest.

1. cast_lacks_returns_what_the_door_refuses: for a blank owner, an intent_berth exemption naming
   no resolvable referent, and an undeclared top-level key, cast_lacks returns the very lacks the
   real cast_ticket raises (compared list for list); for an admitted doc it returns []; and no
   file lands in the scratch tickets_dir;
2. recording_cast_refuses_and_records_like_the_door: recording_cast raises CastRefused for the same
   three docs and records none of them; for the admitted doc it records the doc and returns the
   path cast_ticket would write, with no file written.

Every tooth casts into a SCRATCH commons through ``artifact.set_diagnostic_roots``, restored in
``finally``; the store charter is copied from the commons beside this checkout (else the home one).

Run:  bin/cairn test cairn/tools/base/proofs/test_a_stubbed_cast_door_refuses_what_the_real_door_refuses.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {
    "ce3ec9d984fd": {
        "1": "cast_lacks_returns_what_the_door_refuses",
        "2": "recording_cast_refuses_and_records_like_the_door",
    },
}

FAILURES: list[str] = []
WORKFLOW = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
READ = "cairn/tools/base/transitions.py"


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail:
        print(f"        {detail[:900]}")
    if not ok:
        FAILURES.append(name)


def _doc(tmp: Path, tid: str, **over) -> dict:
    """A complete outcomes cast whose sorted berth agrees with it. A key given as None is dropped."""
    sorted_berth = tmp / f"sorted-{tid}.json"
    sorted_berth.write_text(json.dumps({"skill": "sorted", "answers": {
        "workflow": WORKFLOW, "node_class": "code-seam"}}), encoding="utf-8")
    intent_berth = tmp / "intent.json"
    intent_berth.write_text(json.dumps({"skill": "intent"}), encoding="utf-8")
    doc = {
        "id": tid, "title": f"testing stubbed door fixture {tid}", "date": "2026-12-29",
        "owner": "codemother", "owning_intention": "cairn/tools/base/intention+why.json",
        "intention": "testing: a stub refuses what the door refuses", "why": "proof",
        "traces_to": "Law 8", "how": "cast_lacks",
        "outcomes": [{"n": 1, "claim": "testing: the stub agrees with the door",
                      "writes_to": [READ], "reads": [READ], "after": []}],
        "bounds": {"in": [READ], "out": ["every other component"]},
        "measured": [{"when": "2026-12-29", "saw": "testing: a stub hid a refusal", "how": "a run"}],
        "node_class": "code-seam", "workflow_and_state": WORKFLOW,
        "watchme": "none, because cairn/tools/base/transitions.py",
        "sorted_berth": str(sorted_berth), "intent_berth": str(intent_berth),
    }
    doc.update(over)
    return {k: v for k, v in doc.items() if v is not None}


def _bad(tmp: Path) -> list[tuple[str, dict, str]]:
    """(label, doc, a needle the door's lack carries)."""
    return [
        ("blank owner", _doc(tmp, "ce3e00000001", owner=""), "'owner'"),
        ("intent_berth exemption with no referent",
         _doc(tmp, "ce3e00000002", intent_berth="none, because it seemed fine at the time"),
         "names no resolvable referent"),
        ("undeclared top-level key", _doc(tmp, "ce3e00000003", zz_undeclared_key="testing"),
         "zz_undeclared_key is not a plan, state or log field"),
    ]


def _files(tickets: Path) -> list[str]:
    return sorted(p.name for p in tickets.iterdir())


def _real_lacks(doc: dict, tickets: Path):
    from cairn.tools.base.transitions import CastRefused, cast_ticket
    try:
        cast_ticket(json.loads(json.dumps(doc)), actor="proof-actor", tickets_dir=tickets)
    except CastRefused as exc:
        return list(exc.lacks)
    return None


def tooth_1(tmp: Path, tickets: Path) -> None:
    name = PROVES["ce3ec9d984fd"]["1"]
    try:
        from cairn.tools.base.transitions import cast_lacks
        before = _files(tickets)
        bad = []
        for label, doc, needle in _bad(tmp):
            got = cast_lacks(doc, tickets_dir=tickets)
            real = _real_lacks(doc, tickets)
            if not any(needle in x for x in got) or got != real:
                bad.append(f"{label}: cast_lacks={got} cast_ticket={real}")
        ok_doc = _doc(tmp, "ce3e00000004")
        got = cast_lacks(ok_doc, tickets_dir=tickets)
        if got != []:
            bad.append(f"admitted doc: cast_lacks={got}")
        if _files(tickets) != before:
            bad.append(f"files written: {sorted(set(_files(tickets)) - set(before))}")
        check(name, not bad, "; ".join(bad) or "three lacks equal the door's, [] for the admitted doc, no file")
    except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
        check(name, False, f"{type(exc).__name__}: {exc}")


def tooth_2(tmp: Path, tickets: Path) -> None:
    name = PROVES["ce3ec9d984fd"]["2"]
    try:
        from cairn.tools.base.transitions import CastRefused, recording_cast
        before = _files(tickets)
        docs: list = []
        cast = recording_cast(docs)
        bad = []
        for label, doc, needle in _bad(tmp):
            try:
                cast(doc, actor="proof-actor", tickets_dir=tickets)
                bad.append(f"{label}: recorded, not refused")
            except CastRefused as exc:
                if not any(needle in x for x in exc.lacks):
                    bad.append(f"{label}: refused without the door's lack: {exc.lacks}")
        if docs:
            bad.append(f"refused docs were recorded: {[d.get('id') for d in docs]}")
        ok_doc = _doc(tmp, "ce3e00000005")
        p = cast(ok_doc, actor="proof-actor", tickets_dir=tickets)
        want = tickets / f"ce3e00000005-testing-stubbed-door-fixture-ce3e00000005.json"
        if [d.get("id") for d in docs] != ["ce3e00000005"]:
            bad.append(f"admitted doc not recorded once: {[d.get('id') for d in docs]}")
        if Path(p) != want:
            bad.append(f"returned {p}, the door would write {want}")
        if _files(tickets) != before:
            bad.append(f"files written: {sorted(set(_files(tickets)) - set(before))}")
        check(name, not bad, "; ".join(bad) or "three refused unrecorded; the admitted doc recorded, path returned, no file")
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def main() -> int:
    from cairn.tools.artifact import artifact as A
    from cairn.tools.scratch.scratch import scratch_dir
    tmp = scratch_dir("testing-ce3ec9d984fd-stubbed-door-")
    commons = tmp / "CairnCommons"
    tickets = commons / "tickets"
    tickets.mkdir(parents=True)
    beside = REPO.parent / "CairnCommons" / "tickets" / "_charter+why.json"
    charter = beside if beside.is_file() else (
        Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
    (tickets / "_charter+why.json").write_bytes(charter.read_bytes())
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": REPO})
    try:
        tooth_1(tmp, tickets)
        tooth_2(tmp, tickets)
    finally:
        A.set_diagnostic_roots(None)
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    for f in FAILURES:
        print(f"  - {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
