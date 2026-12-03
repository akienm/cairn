#!/usr/bin/env python3
"""Refuse, before any crossing, the two hollow shapes clearance would find at the PROVED ask.

    hollow_ready.py <ticket-id> <commons> seal|proved     (cwd = the house tree)

Ticket f4d289446dba. Measured 2026-11-29: 3f544e08a783, 39f238fe4767, 8c829d9b38b8 and c64c5b034099
went back to FIXME at the PROVED ask, for one of two lacks. Clearance reads both off records that
were already on disk before anything crossed (cairn/devices/codemother/machines/clearance/clearance.py,
``hollow_lacks``). This reads the same records, so the builder's own scripts stop first.

  seal    (prove.sh, before the reflection step, exit 7): a proofs-only build. Every decompose
          writes_to sits under proofs/ or validations/, so the hollow reverts nothing and can only
          seal {"approved": "plan"}. It does that only for a file the plan's TOP-LEVEL writes_to
          names (ticket bf1cd5d79805). Each file the plan does not name is refused here.
  proved  (close.sh, before the cross, exit 6): every plan-named proof whose PROVES declares this
          ticket must have a latest seal carrying a non-empty evidence.hollow[<id>]. An absent
          reading is clearance's hollow_evidence_absent; an empty one is hollow_nothing_measured.
          An unsealed proof is skipped, as clearance skips it: other rules already red it. A
          reading judged as a retirement (7d2c7178ee9f) is ready only when its retire record
          resolves under the commons and names no caller (clearance: hollow_retirement_unproven).

This reads records and crosses nothing. Clearance stays the gate (Law 6). It imports no
codemother or tester code (RULE 1); latest_seal is a tool.

Exit 0 ready, 1 refused (each lack printed), 2 the records could not be read.
"""
from __future__ import annotations

import ast
import glob
import json
import os
import sys
from pathlib import Path

_HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))))
from house_paths import _named, _plan  # noqa: E402

_INSTRUMENT_DIRS = ("proofs", "validations")


def _state(tid: str, commons: str) -> dict:
    hits = glob.glob(os.path.join(commons, "tickets", f"{tid}-*.state.json"))
    if len(hits) != 1:
        return {}
    with open(hits[0], encoding="utf-8") as f:
        return json.load(f)


def _decompose_writes(tid: str, commons: str) -> list[str] | None:
    berth = (_state(tid, commons).get("chart_claim") or {}).get("decompose_berth")
    if not berth:
        return None
    try:
        packet = json.loads(Path(berth).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    out: list[str] = []
    for piece in packet.get("sub_problems") or []:
        for f in piece.get("writes_to") or []:
            if isinstance(f, str) and f not in out:
                out.append(f)
    return out


def seal_lacks(tid: str, commons: str) -> list[str]:
    plan = _plan(tid, commons)
    if plan is None:
        raise LookupError(f"no single plan for {tid} under {commons}/tickets")
    writes = _decompose_writes(tid, commons)
    if not writes:
        return []  # the hollow itself names a missing berth; this check has nothing to add
    if not all(any(d in Path(f).parts for d in _INSTRUMENT_DIRS) for f in writes):
        return []  # some file is source: the hollow reverts it
    top = plan.get("writes_to") if isinstance(plan.get("writes_to"), list) else []
    return [f"{f}: a proofs-only build, and the plan's top-level writes_to does not name it, so "
            f"the hollow measures nothing and clearance reds hollow_nothing_measured (bf1cd5d79805). "
            f"FIX: add it to the ticket's top-level writes_to through the artifact door"
            for f in writes if f not in top]


def _declares(proof: Path, tid: str) -> bool:
    try:
        tree = ast.parse(proof.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return False
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "PROVES" for t in node.targets):
            try:
                proves = ast.literal_eval(node.value)
            except ValueError:
                return False
            return isinstance(proves, dict) and tid in proves
    return False


def _retirement_unproven(reading: dict, commons: str) -> str | None:
    """Why a reading judged as a retirement (ticket 7d2c7178ee9f) is not ready, or None. Its
    record must stand under the commons and name no caller, and the reading must name none."""
    rec, callers = reading.get("record"), reading.get("callers")
    if not isinstance(rec, str) or not rec or not (Path(commons) / rec).is_file():
        return f"names a retire record {rec!r} that does not resolve under {commons}"
    if not isinstance(callers, list) or callers:
        return f"names callers {callers!r}"
    try:
        body = json.loads((Path(commons) / rec).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return f"names a retire record {rec} that does not parse ({e})"
    if isinstance(body, dict) and body.get("callers"):
        return f"names a retire record {rec} whose callers are {body.get('callers')!r}"
    return None


def proved_lacks(tid: str, commons: str) -> list[str]:
    from cairn.tools.base.validation import latest_seal
    plan = _plan(tid, commons)
    if plan is None:
        raise LookupError(f"no single plan for {tid} under {commons}/tickets")
    out = []
    for rel in sorted(_named(plan)):
        p = Path(rel)
        if "proofs" not in p.parts or p.suffix != ".py" or not p.is_file() or not _declares(p, tid):
            continue
        seal = latest_seal(str(p.resolve()))
        if seal is None:
            continue
        reading = ((seal.get("evidence") or {}).get("hollow") or {}).get(tid)
        if not isinstance(reading, dict):
            out.append(f"{rel}: no hollow reading for {tid} on its seal (clearance: hollow_evidence_absent). "
                       f"FIX: `bin/cairn test --hollow {tid} --seal`")
        elif reading.get("judged_as") == "retirement":
            why = _retirement_unproven(reading, commons)
            if why:
                out.append(f"{rel}: the retirement reading for {tid} {why} (clearance: "
                           f"hollow_retirement_unproven). FIX: `cairn codemother retire --restored "
                           f"<anchor> --ticket {tid} <deleted paths>`, then re-seal the hollow")
        elif not reading:
            out.append(f"{rel}: an empty hollow reading for {tid} on its seal (clearance: "
                       f"hollow_nothing_measured). FIX: name the files the build writes, then re-seal the hollow")
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 4 or argv[3] not in ("seal", "proved"):
        print(__doc__.splitlines()[2].strip(), file=sys.stderr)
        return 2
    tid, commons, step = argv[1], argv[2], argv[3]
    try:
        lacks = (seal_lacks if step == "seal" else proved_lacks)(tid, commons)
    except (LookupError, OSError, ValueError) as e:
        print(f"HOLLOW NOT READY ({step}): the records could not be read: {e}", file=sys.stderr)
        return 2
    if lacks:
        print(f"HOLLOW NOT READY ({step}) for {tid}; nothing crossed:")
        for one in lacks:
            print(f"  - {one}")
        return 1
    print(f"hollow ready ({step}) for {tid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
