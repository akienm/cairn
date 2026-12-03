"""PROBE — does the outline check's live-reader proof still fit its budget?

Berth for the WATCHME that ticket ``f9a4c17044c8`` (the-live-reader-proof-fits-its-budget)
carries. Berthed beside ``outline_check`` because that is WHAT IT WATCHES: the read time the
reader's meta now keeps (``duration_api_ms``, D1).

THE MEASUREMENT THAT BORE IT (2026-12-02): 3f544e08a783's live proof ran 1842 s against a
PROOF_TIMEOUT_S of 1800 whose comment budgeted "about 25 s a read". Over 606 recorded reads the
median was 92 s and the p90 135 s, on every day including the day the 25 s was written. The
budget was CC's choice, written against a number the reads never showed, and nothing read it
back until a reseal overran it.

THE NUMBER: the live proof makes READS_PER_RESEAL reads (two frozen tickets x N=3 checks x
UNION=3 reads). It reds when READS_PER_RESEAL x the p90 read time over every live record exceeds
the proof's own PROOF_TIMEOUT_S, read from the proof file as text so a budget edited there is the
budget judged here. The 2700 s is a hypothesis (outline 0.6.1, open-5189b727c5e2); this probe is
what feeds it back BEFORE a reseal overruns, where the reseal door's timeout trouble fires only
after.

MEMOIZED: the read goes through ``settled()`` on the outline_checks store, so an unmoved store
costs a stat sweep and no parse.

AUTHORITY: none. It deposits and pokes; changing the budget, the model or its thinking is the
owner's act (Law 6).
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

from cairn.tools.base.probe import Probe, Threshold, once, owning_ticket, watch_carry
from cairn.tools.base.settled import settled

_TICKET_ID = "f9a4c17044c8"
_OWNING_TICKET = "the-live-reader-proof-fits-its-budget"

_HERE = Path(__file__).resolve().parent
BUDGET_PROOF = (_HERE.parent / "proofs"
                / "test_the_outline_check_finds_the_same_conflict_every_read.py")
# THE READS ONE RESEAL MAKES: two frozen tickets x N=3 checks x UNION=3 reads.
READS_PER_RESEAL = 18
# ENOUGH READS before a p90 means anything: one check is three reads, and three checks' worth is
# the least a p90 is drawn from here.
MIN_READS = 9
_HORIZON = 1000
_BUDGET = re.compile(r"^PROOF_TIMEOUT_S\s*=\s*(\d+)", re.M)


def _store() -> Path:
    from cairn.devices.codemother.machines.outline_check import outline_check as oc
    return oc.records_dir()


def budget(proof: Path | None = None) -> int | None:
    """The proof's PROOF_TIMEOUT_S, read as text; None when the file or the line is gone."""
    try:
        m = _BUDGET.search(Path(proof or BUDGET_PROOF).read_text(encoding="utf-8"))
    except OSError:
        return None
    return int(m.group(1)) if m else None


def read_seconds(records) -> list[float]:
    """The read time of every read in ``records`` whose meta carries ``duration_api_ms``; a read
    from before the field existed is not counted, never guessed."""
    out = []
    for r in records:
        for m in r.get("meta") or []:
            ms = m.get("duration_api_ms") if isinstance(m, dict) else None
            if isinstance(ms, (int, float)) and ms >= 0:
                out.append(ms / 1000.0)
    return out


def p90(values: list[float]) -> float | None:
    """The nearest-rank 90th percentile, or None over no values."""
    if not values:
        return None
    s = sorted(values)
    return s[max(0, math.ceil(0.9 * len(s)) - 1)]


def read_records(store: Path) -> list[dict]:
    out = []
    for p in sorted(Path(store).glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return out


def survey(store: Path | None = None, proof: Path | None = None) -> dict:
    """The p90 read time, its n, the budget it is judged against, and the reseal it predicts."""
    store = Path(store) if store is not None else _store()
    limit = budget(proof)

    def _compute():
        secs = read_seconds(read_records(store))
        q = p90(secs)
        return {"n": len(secs), "p90_s": q, "budget_s": limit,
                "predicted_s": None if q is None else round(READS_PER_RESEAL * q, 1)}

    if store.is_dir():
        s = settled("outline_check_read_p90", store, _compute)
        return dict(s, budget_s=limit,
                    predicted_s=None if s["p90_s"] is None
                    else round(READS_PER_RESEAL * s["p90_s"], 1))
    return _compute()


def over_budget(s: dict) -> bool:
    """Red: enough reads, a budget to judge, and the predicted reseal past it. A budget line gone
    from the proof is red too: there is nothing left to fit."""
    if s["n"] < MIN_READS:
        return False
    return s["budget_s"] is None or s["predicted_s"] > s["budget_s"]


def _trigger(now, context: dict) -> bool:
    return over_budget(once(context, "p90", survey))


def _enough(context: dict) -> bool:
    s = once(context, "p90", survey)
    return s["n"] >= 10 * MIN_READS and not over_budget(s)


def _carry(context: dict) -> dict:
    s = once(context, "p90", survey)
    return {
        "finding": f"the live-reader proof predicts {s['predicted_s']} s ({READS_PER_RESEAL} reads "
                   f"x p90 {s['p90_s']} s over n={s['n']} reads) against its PROOF_TIMEOUT_S "
                   f"{s['budget_s']} s",
        **s,
        "ticket": owning_ticket(_OWNING_TICKET),
        "suggests": "a slower reader is a model or thinking change (its own question); a budget "
                    "raised past it is CC's hypothesis rewritten from this p90",
    }


PROBE = Probe(
    why="does the outline check's live-reader proof still fit its budget? 3f544e08a783's ran "
        "1842 s on an 1800 s budget written against 25 s reads the reader never made",
    trigger=_trigger,
    to="codemother",
    body={"nexus": "hypothesize", "kind": "efficacy"},
    verb="machines/watchme/watch",
    carry=watch_carry(_TICKET_ID, _carry, fails=_trigger),
    enough=_enough,
    thresholds=(
        Threshold(READS_PER_RESEAL, "reads one reseal of the live-reader proof makes",
                  set_by="ticket f9a4c17044c8 (2 tickets x N=3 checks x UNION=3 reads)"),
        Threshold(MIN_READS, "reads carrying duration_api_ms before the p90 is judged",
                  set_by="ticket f9a4c17044c8"),
    ),
    horizon=_HORIZON,
)


if __name__ == "__main__":
    print(json.dumps(survey(), indent=2))
