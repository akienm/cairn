"""The restart skill's WATCHME probe, berthed in cc, is armed (ticket d43799d274d0) — teeth a hollow
build could not pass.

RULE 1 (outline 19.6): a ticket's proofs measure only its own component. The probe
``cairn/devices/cc/probes/a_restart_leaves_a_slate_behind_it.py`` is cc's file, and until this
proof the only teeth over it stood in skills/restart (test_restart_proof_reaches_no_device.py
teeth 2 and 3, test_restart_selector.py check (i)), reading cc's code from outside cc. Q#223
(open-2d8f18a6c515) named that read; the read moves here, to the component whose file it reads.

The measure is the WATCHME gate's own, ``cairn.tools.base.watchme_spec.armed_error`` (a base
tool, published): the berth imports, declares a module-level PROBE that is a real Probe, and that
Probe carries both a ``carry`` and an ``enough``.

  1. the real berth is armed;
  2. a copy of the same berth with its ``enough`` stripped is refused, the refusal naming
     ``enough`` — so tooth 1 passes because the probe is armed, not because the measure passes
     everything.

Run: bin/cairn test cairn/devices/cc/proofs/test_the_restart_probe_is_armed.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

PROVES = {
    "d43799d274d0": {
        "1": "test_the_restart_probe_is_armed",
        "2": "test_the_armed_measure_reds_the_probe_without_its_enough",
    },
}

# Tooth 2 reads the berth as text; declared, so the seal stales when its bytes move.
SCANS = ["cairn/devices/cc/probes/a_restart_leaves_a_slate_behind_it.py"]

_BERTH = "cairn/devices/cc/probes/a_restart_leaves_a_slate_behind_it.py"


def _armed(berth):
    from cairn.tools.base.watchme_spec import armed_error
    return armed_error({"probe": str(berth)}, root=_ROOT)


def test_the_restart_probe_is_armed():
    err = _armed(_BERTH)
    assert err is None, f"the restart probe is not armed: {err}"


def test_the_armed_measure_reds_the_probe_without_its_enough():
    from cairn.tools.scratch.scratch import scratch_dir

    folder = Path(scratch_dir("testing-d43799d274d0-"))
    unarmed = folder / "unarmed.py"
    unarmed.write_text((_ROOT / _BERTH).read_text(encoding="utf-8")
                       + "\nimport dataclasses\nPROBE = dataclasses.replace(PROBE, enough=None)\n",
                       encoding="utf-8")
    err = _armed(unarmed)
    assert isinstance(err, str) and "enough" in err, \
        f"the armed measure passed a copy of the probe with no enough: {err!r}"


if __name__ == "__main__":
    failed = 0
    for _name, _fn in list(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            try:
                _fn()
                print(f"PASS {_name}")
            except BaseException as exc:  # noqa: BLE001 — every tooth reports, red or raising
                failed += 1
                print(f"FAIL {_name}: {type(exc).__name__}: {str(exc)[:300]}")
    sys.exit(1 if failed else 0)
