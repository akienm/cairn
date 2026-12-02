"""PROBE — does the outline check's reader still quote the ticket it names?

Berth for the WATCHME that ticket ``5ff03ddabd17`` (a-kept-conflict-quotes-the-ticket)
carries. Berthed beside ``outline_check`` because that is WHAT IT WATCHES: the ``misquoted``
list each check record now carries.

THE MEASUREMENT THAT BORE IT (2026-12-02): open-151a0b1e6448 held f50ed64d6cdf's build on
words in no field of the ticket, and 213 of 233 recorded conflicts did not quote their
ticket. The check now keeps a conflict only when the ticket holds its words, re-asking once
before it demotes one to ``misquoted``. That rule is code and its proof is deterministic; how
OFTEN the reader fails to quote is the model's behaviour, not the code's, so the ceiling lives
here, over live records, and not in a proof.

THE NUMBER: a share of demoted over kept plus demoted above 0.6 says the reader paraphrases
past what one re-ask recovers. The prompt or the reader is the next change. The replay that
bore the ticket measured 0 of 5 over 20 tickets.

MEMOIZED: the read goes through ``settled()`` on the outline_checks store, so an unmoved store
costs a stat sweep and no parse.

AUTHORITY: none. It deposits and pokes; re-opening the design is the owner's act (Law 6).
"""

from __future__ import annotations

import json
from pathlib import Path

from cairn.tools.base.probe import Probe, Threshold, once, owning_ticket, watch_carry
from cairn.tools.base.settled import settled

_TICKET_ID = "5ff03ddabd17"
_OWNING_TICKET = "a-kept-conflict-quotes-the-ticket"

# THE CEILING — the share of named conflicts no read could quote, after one re-ask.
CEILING = 0.6
# ENOUGH LIVE CHECKS before a clear means anything: a share over three records is noise.
MIN_CHECKS = 20
_HORIZON = 1000


def _store() -> Path:
    from cairn.devices.codemother.machines.outline_check import outline_check as oc
    return oc.records_dir()


def read_records(store: Path) -> list[dict]:
    """Every check record under ``store`` that parses; an unparseable one is skipped, not guessed."""
    out = []
    for p in sorted(Path(store).glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return out


def survey(store: Path | None = None) -> dict:
    """``misquote_share`` over the store, with the count of records that carry the field."""
    from cairn.devices.codemother.machines.outline_check.outline_check import misquote_share
    store = Path(store) if store is not None else _store()

    def _compute():
        recs = read_records(store)
        mis, named, share = misquote_share(recs)
        checks = sum(1 for r in recs if r.get("ran") and "misquoted" in r)
        newest = [m for r in recs[-10:] for m in (r.get("misquoted") or [])][-5:]
        return {"misquoted": mis, "named": named, "share": share, "checks": checks,
                "newest_misquoted": newest}

    if store.is_dir():
        return settled("outline_check_misquote_share", store, _compute)
    return _compute()


def over_ceiling(s: dict) -> bool:
    return s["named"] > 0 and s["share"] > CEILING


def _trigger(now, context: dict) -> bool:
    return over_ceiling(once(context, "share", survey))


def _enough(context: dict) -> bool:
    s = once(context, "share", survey)
    return s["checks"] >= MIN_CHECKS and not over_ceiling(s)


def _carry(context: dict) -> dict:
    s = once(context, "share", survey)
    return {
        "finding": f"the outline check's reader could not quote {s['misquoted']} of "
                   f"{s['named']} named conflicts (share {s['share']:.2f}, ceiling {CEILING})",
        **s,
        "ticket": owning_ticket(_OWNING_TICKET),
        "suggests": "read the newest misquoted rows: a paraphrase the re-ask missed is a prompt "
                    "change; an invented premise is the reader's",
    }


PROBE = Probe(
    why="does the outline check's reader still quote the ticket it names? 213 of 233 recorded "
        "conflicts did not on 2026-12-02, and one held a build on words the ticket never said",
    trigger=_trigger,
    to="codemother",
    body={"nexus": "hypothesize", "kind": "efficacy"},
    verb="machines/watchme/watch",
    carry=watch_carry(_TICKET_ID, _carry, fails=_trigger),
    enough=_enough,
    thresholds=(
        Threshold(CEILING, "share of named conflicts demoted to misquoted, over every live record",
                  set_by="ticket 5ff03ddabd17 (agreed with the orchestrator 2026-12-02)"),
        Threshold(MIN_CHECKS, "live checks carrying a misquoted field before a clear",
                  set_by="ticket 5ff03ddabd17"),
    ),
    horizon=_HORIZON,
)


if __name__ == "__main__":
    print(json.dumps(survey(), indent=2))
