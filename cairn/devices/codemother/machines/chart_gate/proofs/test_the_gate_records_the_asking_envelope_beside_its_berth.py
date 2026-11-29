"""Proof for ticket e60b4d9c7a13 (child of 210aaaff9723) — the chart gate records the asking
envelope's id beside the berth it writes.

Measured 2026-11-29 on akiendelllinux: 3f544e08a783's verdict ask timed out at 890 s and its ticket
settled on a berth an EARLIER ask wrote. A timed-out ask now settles only on the berth recorded for
its own envelope (``Ticket.berthed(..., request=)``, sibling c3a97b5e1f08); this child is the gate's
half: it passes the asking envelope's id to ``berthed``.

The world is test_the_stage_gates_chart_a_ticket.py's own (loaded by path, so its fixture ticket,
scratch store, drafts and spy participant are reused, not rebuilt). The asking envelope carries an
``id`` as every bus envelope does.

  1. after a stage gate runs a queued ticket, the ticket's chart_claim['<stage>_request'] equals
     the id of the envelope that asked, beside '<stage>_berth' — for each stage asked in turn,
     each with its own envelope.

    python3 cairn/devices/codemother/machines/chart_gate/proofs/test_the_gate_records_the_asking_envelope_beside_its_berth.py
"""

from __future__ import annotations

import importlib.util
import sys
import uuid
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "e60b4d9c7a13": {
        "1": "test_the_gate_records_the_asking_envelope_beside_its_berth",
    },
}

_MODEL = Path(__file__).with_name("test_the_stage_gates_chart_a_ticket.py")


def _model():
    spec = importlib.util.spec_from_file_location("_stage_gates_model", _MODEL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_gate_records_the_asking_envelope_beside_its_berth():
    m = _model()
    with m._world(chart=m._drafts()) as w:
        asked = {}
        for stage in ("orient", "constrain"):
            eid = uuid.uuid4().hex
            asked[stage] = eid
            got = m._gate(w, stage).queueme({"id": eid, "sender": "fixture",
                                             "body": {"fileref": str(w["plan"])}})
            assert got.get("passed") is True, (stage, got)
            claim = m._state(w).get("chart_claim") or {}
            assert claim.get(f"{stage}_berth") == got.get("berth"), (stage, claim)
            assert claim.get(f"{stage}_request") == eid, (
                f"the {stage} gate berthed {got.get('berth')} and recorded "
                f"{stage}_request={claim.get(f'{stage}_request')!r}, not the asking envelope {eid!r}")
        claim = m._state(w).get("chart_claim") or {}
        assert claim.get("orient_request") == asked["orient"], (
            f"the constrain berth lost the orient request: {claim}")
    print("ok test_the_gate_records_the_asking_envelope_beside_its_berth")


def main() -> int:
    failed = 0
    for name in PROVES["e60b4d9c7a13"].values():
        try:
            globals()[name]()
        except Exception as exc:  # noqa: BLE001 — a proof reports every tooth
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print("PASS" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
