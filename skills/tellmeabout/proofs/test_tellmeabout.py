"""Proof for skills/tellmeabout — Akien's dereference door. Teeth a hollow build
could not pass, asserted as INVARIANTS over the live stores (never snapshots —
a check that goes red the moment its condition is satisfied is the known trap):

  - VERBATIM OR NOTHING: a resolved finding's record is EQUAL to the store's own
    record, read independently of the resolver — a presentation that reworded,
    trimmed, or summarized anything fails equality. Same for a resolved ticket
    against json.load of its own file. (The finding under test is a fixture the
    proof writes under a scratch CAIRN_LB_TRACE_ROOT, ticket 8ee26926f811: nothing
    has written a live finding since 04e2ccd45, so a live pick measured the box.)
  - A UNIQUE PREFIX RESOLVES: the fixture finding's 8-char prefix, unique in its
    scratch trace root, finds its one finding.
  - AMBIGUITY REFUSES BY LISTING: 'orient' (a name two rungs answer to — the
    measured precedent this discipline was founded on) refuses with >= 2 matches,
    every listed address a real file on disk, and both known rungs listed.
  - NOT-FOUND NAMES EVERY STORE: a nonsense token returns not_found with all six
    stores named, each carrying an address.
  - READ-ONLY IS MEASURED, NOT PROMISED: every store file's (path, mtime, size)
    is snapshotted before and after the full battery — one byte moved anywhere
    is a red. The snapshot-compare is the invariant; the values are free to be
    anything, they must only be UNCHANGED.
  - EXACTLY ONE SHAPE: every resolve returns exactly one of found / refused /
    not_found — never two keys, never zero.

    python3 skills/tellmeabout/proofs/test_tellmeabout.py     # exit 0 = green
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from skills.tellmeabout.tellmeabout import resolve, _stores_searched, COMMONS, LAB  # noqa: E402
from cairn.machines.learning_block import learning_block as lb  # noqa: E402

PASS, FAIL = 0, 0

PROVES = {"8ee26926f811": {
    "1": "clause_1_a_finding_resolves_as_found",
    "2": "clause_2_an_absent_finding_does_not_resolve",
    "3": "clause_3_no_store_file_changed_under_the_battery",
}}


def tooth(name: str, ok: bool, detail: str = "") -> None:
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        print(f"  FAIL  {name}  {detail}")


def snapshot_stores() -> dict:
    """(path -> (mtime_ns, size)) over every file in every presented store."""
    snap = {}
    from cairn.devices.trouble.tools.store.store import store_root
    roots = [*lb.trace_roots(), COMMONS / "tickets", store_root(),
             COMMONS / "decisions", COMMONS / "ideas", LAB]
    for root in roots:
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if p.is_file():
                st = p.stat()
                snap[str(p)] = (st.st_mtime_ns, st.st_size)
    return snap


def one_shape(got: dict) -> bool:
    return sum(k in got for k in ("found", "refused", "not_found")) == 1


def main() -> int:
    before = snapshot_stores()

    # ── verbatim-or-nothing over a finding the proof writes itself (ticket 8ee26926f811) ──
    # What the tooth is for is the verbatim contract: the record the resolver hands back must
    # EQUAL the store's own. It used to pick a finding from this box's live trace stores, but
    # nothing has written a finding since 04e2ccd45 (2026-08-28), so the tooth read green on a
    # box whose ~/.cairn predates that (akiendelllinux, 351 findings) and red on one that does
    # not (akienasus, 0) over the same code: it measured the box. The finding now comes from a
    # fixture under a scratch CAIRN_LB_TRACE_ROOT (learning_block.trace_roots honours it), set
    # only around these teeth, so the read-only snapshot above and below still reads the live
    # stores. Nothing can be pending any more: the approve/disprove intake retired (ticket
    # e5a8e8059296), so every finding is owed nothing.
    fixture = {"block": "proof:tellmeabout", "event": "finding", "id": "8ee26926f811" + "f1d0",
               "at": "2026-11-28T00:00:00", "data": {"about": "a fixture finding the proof wrote"}}
    import tempfile
    prior = os.environ.get(lb._ENV_ROOT)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ[lb._ENV_ROOT] = tmp
        try:
            # Clause 2 first, over the EMPTY root: with no fixture, the finding does not resolve.
            got = resolve(fixture["id"])
            tooth("clause_2_an_absent_finding_does_not_resolve",
                  one_shape(got) and "not_found" in got, json.dumps(got)[:200])
            trace = Path(tmp) / "proof__tellmeabout.jsonl"
            trace.write_text(json.dumps(fixture) + "\n", encoding="utf-8")
            all_finding_recs = [r for base in lb.trace_roots() for path in sorted(base.glob("*.jsonl"))
                                for r in lb.read_trace(path.stem, root=base)
                                if r.get("event") == "finding"]
            fid = fixture["id"]
            got = resolve(fid)
            tooth("clause_1_a_finding_resolves_as_found", one_shape(got) and "found" in got,
                  json.dumps(got)[:200])
            if "found" in got:
                store_rec = next((r for r in all_finding_recs if r.get("id") == fid), None)
                tooth("clause_1_the_finding_record_equals_the_stores_own",
                      store_rec == fixture and got["found"]["record"] == store_rec)
                tooth("a finding says nothing is owed, and says why",
                      "nothing" in got["found"]["waiting_on"]
                      and "e5a8e8059296" in got["found"]["waiting_on"]
                      and "verdict records" in got["found"]["waiting_on"],
                      got["found"]["waiting_on"])
                tooth("finding carries its address (a real file)",
                      os.path.isfile(got["found"]["address"]))
            # ── a unique prefix resolves to its one finding ──
            prefix = fid[:8]
            got = resolve(prefix)
            tooth("clause_1_a_unique_8_char_prefix_resolves", "found" in got and
                  got["found"]["id"].startswith(prefix), json.dumps(got)[:200])
        finally:
            if prior is None:
                os.environ.pop(lb._ENV_ROOT, None)
            else:
                os.environ[lb._ENV_ROOT] = prior

    # ── ambiguity refuses by listing ──
    got = resolve("orient")
    tooth("'orient' refuses (two rungs answer)", one_shape(got) and "refused" in got,
          json.dumps(got)[:200])
    if "refused" in got:
        addrs = [m["address"] for m in got["matches"]]
        tooth("refusal lists >= 2 matches, all real files",
              len(addrs) >= 2 and all(os.path.isfile(a) for a in addrs))
        tooth("both known rungs listed (tool and machine)",
              any("cairn/tools/orient/" in a for a in addrs)
              and any("machines/orient/" in a for a in addrs))

    # ── not-found names every store ──
    got = resolve("zzz-proof-token-that-names-nothing-zzz")
    tooth("nonsense token is not_found", one_shape(got) and "not_found" in got)
    if "not_found" in got:
        tooth("all six stores named in the search report",
              len(got["stores_searched"]) == len(_stores_searched()) == 6)

    # ── a ticket resolves verbatim (picked dynamically: unique stems only) ──
    ticket_stem = None
    from cairn.tools.base.ticket_file import plans, read_ticket  # 284798998ab0: plan + state
    for p in plans(COMMONS / "tickets"):
        if len([m for m in (resolve(p.stem).get("matches") or [None])]) <= 1 \
                and "found" in resolve(p.stem):
            ticket_stem = p.stem
            break
    if ticket_stem:
        got = resolve(ticket_stem)
        tooth("ticket record EQUAL to json.load of its own file",
              got["found"]["record"] == read_ticket(COMMONS / "tickets" / f"{ticket_stem}.json"))
    else:
        tooth("ticket record EQUAL to json.load of its own file", False,
              "no unambiguous ticket stem found — store empty?")

    # ── every shape is exactly one shape ──
    battery = ["d4896172aa8c", "orient", "no-such", "", "tellmeabout"]
    tooth("every resolve returns exactly one of found/refused/not_found",
          all(one_shape(resolve(t)) for t in battery))

    # ── read-only, measured ──
    after = snapshot_stores()
    tooth("clause_3_no_store_file_changed_under_the_battery",
          before == after,
          f"{len(set(before) ^ set(after))} paths differ" if before != after else "")

    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
