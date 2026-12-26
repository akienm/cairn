"""Who is asking: the hand a codemother mouth sends with, measured rather than typed (ticket 22ed27bf2fa8).

`cairn codemother cross` named itself ('cairn-codemother-cli') as the asker, so the clearance gate's
asker's-hand rule (f76d01d3170c) never saw CC, and a boat whose owner admits only CC and Akien was
refused Unauthorized (measured on 10e514a6990b, 2026-12-26). The hand is read off the artifact
door's caller(), the one measure the question and diagnostic doors already read (c2172127d7a4):
'cc' or 'akien'. The gate folds case against gated_by (a738aabc7bf7), so the lowercase class is sent
as measured. Anything else, or a measure that fails, keeps the mouth's own name, and the gate
crosses with its own hand as before.
"""

from __future__ import annotations

FALLBACK = "cairn-codemother-cli"
_HANDS = frozenset({"cc", "akien"})


def asker() -> str:
    """The measured caller class when it is a hand ('cc', 'akien'); the mouth's own name otherwise."""
    try:
        from cairn.tools.artifact import artifact
        cls = (artifact.caller() or {}).get("class")
    except Exception:  # noqa: BLE001 — an unmeasurable hand asks as the mouth, never crashes it
        return FALLBACK
    return cls if isinstance(cls, str) and cls in _HANDS else FALLBACK
