"""WATCHME probe: fleet_scratch_stays_off_akiens_dir (ticket d87f262cbb99, outcome 4).

THE MEASUREMENT. MEASURED 2026-12-17 on akiendelllinux: ~/.akien held 453,869 files, 451,587 of
them under ~/.akien/temp, almost all CC-made cairn/CairnCommons copies, and nothing named them
until the census blew its budget (826 s against 300). Fleet scratch now berths at
scratch.fleet_scratch_root(), so a cairn or CairnCommons checkout found under ~/.akien is a stray:
some session's habit put it back. On the beat this reads scratch.stray_checkouts(~/.akien) and
fires on the edge to a non-empty list, carrying the list.

AUTHORITY: none (Law 6). It names; it never moves. The move is scratch.sweep_strays, run by the
holder, through the trash door. No ``enough`` and no ``horizon``: Akien's dir is watched for as long
as the fleet writes scratch.
"""
from __future__ import annotations

from pathlib import Path

from cairn.tools.base.probe import Probe, once, watch_carry
from cairn.tools.scratch.scratch import account_home, stray_checkouts

_TICKET_ID = "d87f262cbb99"
_SHOWN = 30


def AKIEN_DIR() -> Path:
    return account_home() / ".akien"


def survey() -> dict:
    root = AKIEN_DIR()
    strays = [str(p) for p in stray_checkouts(root)] if root.is_dir() else []
    return {"root": str(root), "strays": strays}


def _trigger(now, context: dict) -> bool:
    return bool(once(context, "survey", survey)["strays"])


def _carry(context: dict) -> dict:
    s = once(context, "survey", survey)
    n = len(s["strays"])
    return {
        "root": s["root"],
        "count": n,
        "strays": s["strays"][:_SHOWN],
        "finding": (
            "%d dir%s under %s hold%s a cairn/CairnCommons checkout: fleet scratch landed in "
            "Akien's dir again; berth it at scratch.fleet_scratch(), and scratch.sweep_strays "
            "moves the quiet ones" % (n, "" if n == 1 else "s", s["root"], "s" if n == 1 else "")
        ) if n else "no cairn/CairnCommons checkout under %s" % s["root"],
    }


PROBE = Probe(
    why="fleet scratch berths outside ~/.akien (ticket d87f262cbb99); a cairn/CairnCommons copy "
        "found there is a session habit writing Akien's scratch dir again. This names each one.",
    trigger=_trigger,
    to="codemother",
    body={"nexus": "d87f262cbb99 outcome 4", "kind": "efficacy"},
    verb="machines/watchme/watch",
    carry=watch_carry(_TICKET_ID, _carry, fails=_trigger),
)
