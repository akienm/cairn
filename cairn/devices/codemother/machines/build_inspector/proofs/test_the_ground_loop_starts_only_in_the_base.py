"""Proof that build_inspector holds the one starter of the ground loop, one component at a time: no
device shim calls ensure_ground_loop beside the base shim, and no device launcher spawns the loop
module itself.

Ticket 303ff0ff7bf5. Base's test_shim_starts_the_loop held this by reading every device's shim.py and
every launcher under cairn/devices/<d>/<i>/bin/ (test_check_lives_in_the_base_only); the sieve
``the_ground_loop_starts_only_in_the_base`` holds it per component, each second starter landing on
the row that holds it.

Hermetic: every tooth reads a fixture tree under scratch, never the live tree.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_the_ground_loop_starts_only_in_the_base.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROVES = {"303ff0ff7bf5": {"1": "test_a_device_shim_that_starts_the_loop_reds_its_device",
                        "2": "test_a_launcher_that_starts_the_loop_reds_its_device",
                        "3": "test_a_launcher_the_scan_cannot_read_reds"}}

PROOF_TIMEOUT_S = 600

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

SIEVE = "the_ground_loop_starts_only_in_the_base"
# Every string the retired tooth read as a second starter in a launcher.
STARTS = ("-m cairn.devices.ground_loop", "-m cairn.devices.cairn.machines.ground_loop", "_ensure_loop")


def _component(root: Path, rel: str) -> Path:
    """The smallest thing the census calls a component: a dir with a charter, code and a proof."""
    d = root / rel
    (d / "proofs").mkdir(parents=True)
    rung = Path(rel).parts[-2].rstrip("s")
    charter = {"component": Path(rel).name, "runtime_role": rung, "gated_by": ["CC"],
               "how_it_learns": "fixture component, does not learn", "public_interface": [],
               "claim_provenance": {"role": "cc-read", "what": "cc-read", "why": "cc-read"}}
    (d / "intention+why.json").write_text(json.dumps(charter))
    (d / "code.py").write_text("def helper():\n    return 1\n")
    (d / "proofs" / "test_x.py").write_text("assert True\n")
    return d


def _found(root: Path, component: str) -> list[str]:
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    r = inspect(root=root, component=component)
    assert SIEVE in r["sieves_run"], f"{SIEVE} did not run against {component}: {r['sieves_run']}"
    return [f["about"] for f in r["findings"] if f["method"] == SIEVE]


def _tree(tag: str) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir(f"loop-start-{tag}-") / "cairn"


def _launcher(d: Path, name: str, body: str) -> None:
    (d / "0" / "bin").mkdir(parents=True, exist_ok=True)
    (d / "0" / "bin" / name).write_text(f"#!/bin/bash\n# a fixture launcher\n{body}\n")


def test_a_device_shim_that_starts_the_loop_reds_its_device():
    """A device shim calling ensure_ground_loop( reds its own device's row, naming the line. The
    control: a device shim that only subclasses the base shim reds nowhere."""
    root = _tree("shim")
    alpha = _component(root, "devices/alpha")
    beta = _component(root, "devices/beta")
    (alpha / "shim.py").write_text("from cairn.tools.base.shim import Shim, ensure_ground_loop\n\n\n"
                                   "class AlphaShim(Shim):\n    def __init__(self):\n"
                                   "        ensure_ground_loop(self)\n")
    (beta / "shim.py").write_text("from cairn.tools.base.shim import Shim\n\n\nclass BetaShim(Shim):\n    pass\n")
    got = _found(root, "alpha")
    assert len(got) == 1 and got[0].startswith(
        "cairn/devices/alpha/shim.py:6 starts the ground loop beside the base shim (shim: ensure_ground_loop("), (
        f"one call in a device shim, one finding on its row naming the line: {got}")
    assert _found(root, "beta") == [], "a shim that leaves the loop to the base reds"


def test_a_launcher_that_starts_the_loop_reds_its_device():
    """A launcher under cairn/devices/<d>/<i>/bin/ carrying each start string the retired tooth read
    reds its own device's row, one finding per string. The control: a launcher in the bystander
    device that runs the device's shim reds nowhere."""
    root = _tree("launcher")
    alpha = _component(root, "devices/alpha")
    beta = _component(root, "devices/beta")
    for n, s in enumerate(STARTS):
        _launcher(alpha, f"start{n}", f"python3 {s} &" if s.startswith("-m") else f"{s}() {{ :; }}")
    _launcher(beta, "beta", "exec python3 -m cairn.devices.beta.shim \"$@\"")
    got = sorted(_found(root, "alpha"))
    want = sorted(f"cairn/devices/alpha/0/bin/start{n}:3 starts the ground loop beside the base shim "
                  f"(launcher: {s})" for n, s in enumerate(STARTS))
    assert got == want, f"each start string in a launcher, one finding on its device's row: {got}"
    assert _found(root, "beta") == [], "a launcher that starts no loop reds"


def test_a_launcher_the_scan_cannot_read_reds():
    """A launcher the scan cannot open reds as unreadable on its device's row, never passes."""
    root = _tree("unread")
    alpha = _component(root, "devices/alpha")
    _launcher(alpha, "locked", "_ensure_loop")
    locked = alpha / "0" / "bin" / "locked"
    locked.chmod(0)
    try:
        got = _found(root, "alpha")
    finally:
        locked.chmod(0o644)
    assert len(got) == 1 and got[0].startswith(
        "cairn/devices/alpha/0/bin/locked:0 starts the ground loop beside the base shim (unreadable: PermissionError"), (
        f"a launcher the scan cannot read reds, never passes: {got}")


def main() -> int:
    failed = 0
    teeth = PROVES["303ff0ff7bf5"]
    for name in teeth.values():
        try:
            globals()[name]()
            print(f"  ok    {name}")
        except Exception as e:  # noqa: BLE001 — the reason is the record
            failed += 1
            print(f"  FAIL  {name}\n        {type(e).__name__}: {str(e)[:400]}")
    print(f"{'RED' if failed else 'GREEN'} — {len(teeth) - failed}/{len(teeth)} teeth")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
