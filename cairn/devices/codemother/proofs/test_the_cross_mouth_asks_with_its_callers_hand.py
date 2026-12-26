"""Proof for ticket 22ed27bf2fa8 — `cairn codemother cross` asks with its caller's measured hand.

The mouth, cairn/devices/codemother/0/bin/cross, named itself ('cairn-codemother-cli') as the asker,
so the clearance gate's asker's-hand rule (f76d01d3170c) never saw CC, and a boat whose owner admits
only CC and Akien was refused Unauthorized (measured on 10e514a6990b, 2026-12-26). Now it sends
``asker()``: the artifact door's measured caller class when it is a hand, its own name otherwise.

  1. asker() returns 'cc' and 'akien' for those measured classes, and 'cairn-codemother-cli' when
     caller() raises or reads any other class (caller() is patched on the artifact module; asker is
     imported inside the tooth, so a hollow build reds the tooth, not the import);
  2. the mouth builds its Voice with sender=asker() and carries no literal sender.

Run: bin/cairn test cairn/devices/codemother/proofs/test_the_cross_mouth_asks_with_its_callers_hand.py
"""

from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO))

PROVES = {
    "22ed27bf2fa8": {
        "1": "test_asker_returns_the_measured_hand_or_the_mouths_name",
        "2": "test_the_mouth_sends_with_asker",
    },
}

SCANS = ["cairn/devices/codemother/0/bin/cross"]

MOUTH = _REPO / "cairn/devices/codemother/0/bin/cross"


def test_asker_returns_the_measured_hand_or_the_mouths_name():
    from cairn.tools.artifact import artifact
    mod = importlib.import_module("cairn.devices.codemother.asker")
    real = artifact.caller

    def raising():
        raise OSError("no cgroup to read")

    cases = [(lambda: {"class": "cc"}, "cc"), (lambda: {"class": "akien"}, "akien"),
             (lambda: {"class": "unknown"}, "cairn-codemother-cli"),
             (lambda: {"class": "gate"}, "cairn-codemother-cli"),
             (lambda: {}, "cairn-codemother-cli"), (raising, "cairn-codemother-cli")]
    bad = []
    try:
        for fake, want in cases:
            artifact.caller = fake
            try:
                got = mod.asker()
            except Exception as exc:  # noqa: BLE001 — a raise is a red, named
                got = f"raised {type(exc).__name__}: {exc}"
            if got != want:
                bad.append(f"caller() -> {fake.__name__ if fake is raising else fake()!r}: asker() "
                           f"returned {got!r}, want {want!r}")
    finally:
        artifact.caller = real
    assert bad == [], "; ".join(bad)


def test_the_mouth_sends_with_asker():
    text = MOUTH.read_text(encoding="utf-8")
    bad = []
    if not re.search(r"Voice\(\s*bus\s*,\s*sender\s*=\s*asker\(\)\s*\)", text):
        bad.append("the mouth does not build its Voice with sender=asker()")
    if not re.search(r"from cairn\.devices\.codemother\.asker import asker", text):
        bad.append("the mouth does not import asker from cairn.devices.codemother.asker")
    literal = re.findall(r"sender\s*=\s*['\"][^'\"]*['\"]", text)
    if literal:
        bad.append(f"the mouth still names a literal sender: {literal}")
    assert bad == [], "; ".join(bad)


TEETH = (test_asker_returns_the_measured_hand_or_the_mouths_name, test_the_mouth_sends_with_asker)


def main() -> int:
    failures = 0
    for tooth in TEETH:
        try:
            tooth()
            print(f"PASS {tooth.__name__}")
        except Exception as exc:  # noqa: BLE001 — a tooth that cannot run is a red, loudly
            failures += 1
            print(f"FAIL {tooth.__name__} {type(exc).__name__}: {exc}")
    print("GREEN" if not failures else f"RED — {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
