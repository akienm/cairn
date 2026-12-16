"""A ticket plan's writes_to, read in one place (ticket 1aae1aacbdad; cause 81cf5c78799b).

A plan is outcomes (outline 9.3.5.1.2.1), and each outcome carries its own ``writes_to``; older
plans, and some proofs-only casts, also carry a top-level ``writes_to``. Two judges read the same
plan: the tester, when it seals a proofs-only build ``{"approved": "plan"}``, and clearance, when
it re-reads that approval at the PROVED crossing. 81cf5c78799b taught the tester the outcomes and
not clearance, and 4877ec2b6cfb was refused at PROVED for it. Both judges read here, so the next
change to the plan's shape is made once.

Holds no state and reads only the dict it is handed.
"""
from __future__ import annotations


def _strings(value, out: list[str]) -> None:
    for f in value if isinstance(value, list) else []:
        if isinstance(f, str) and f not in out:
            out.append(f)


def of_outcomes(ticket) -> list[str]:
    """Every outcome's ``writes_to``, in outcome order, deduped. Only string entries of a
    list-valued ``writes_to`` in a dict outcome count; anything else yields nothing."""
    out: list[str] = []
    outcomes = ticket.get("outcomes") if isinstance(ticket, dict) else None
    for o in outcomes if isinstance(outcomes, list) else []:
        if isinstance(o, dict):
            _strings(o.get("writes_to"), out)
    return out


def of(ticket) -> list[str]:
    """The plan's writes: the top-level ``writes_to`` (when a list), then every outcome's, deduped."""
    out: list[str] = []
    if isinstance(ticket, dict):
        _strings(ticket.get("writes_to"), out)
    _strings(of_outcomes(ticket), out)
    return out
