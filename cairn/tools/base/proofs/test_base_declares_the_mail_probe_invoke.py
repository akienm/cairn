"""base's charter declares the answers_mail invoke a device's three-liner imports (ticket 2e3c14e35bea) — teeth a hollow build could not pass.

The sleep_cycle build wrote the invoke into base's charter, and its proof,
cairn/devices/cairn/machines/sleep_cycle/proofs/test_token_rotation.py, read base's charter from outside. RULE 1 (outline 19.6): a ticket's proofs measure only its own component, so the
check moves here, to the component whose files it reads (the Q#222/223 ruling).

  1. base's charter `invoke` names `from cairn.tools.base.mail_probe import answers_mail`;
  2. the same check reds a charter whose invoke does not;
  3. every repo file this proof reads as text is declared (SCANS or import);
  4. every declared read lies in cairn/tools/base/.

Run: bin/cairn test cairn/tools/base/proofs/test_base_declares_the_mail_probe_invoke.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO))

PROVES = {
    "2e3c14e35bea": {
        "1": "test_the_charter_declares_the_mail_probe_invoke",
        "2": "test_the_check_reds_a_charter_without_it",
        "3": "test_it_declares_every_file_it_reads_as_text",
        "4": "test_it_reads_only_its_own_component",
    },
}

SCANS = ["cairn/tools/base/intention+why.json"]

import json  # noqa: E402

_INVOKE = "from cairn.tools.base.mail_probe import answers_mail"


def _declares(charter: dict) -> bool:
    return _INVOKE in str(charter.get("invoke", ""))


def test_the_charter_declares_the_mail_probe_invoke():
    charter = json.loads((_REPO / "cairn" / "tools" / "base" / "intention+why.json").read_text(encoding="utf-8"))
    assert _declares(charter), "cairn/tools/base/intention+why.json does not declare the mail_probe invoke"


def test_the_check_reds_a_charter_without_it():
    assert not _declares({"invoke": "from cairn.tools.base.other import x"}), "passed an invoke without mail_probe"
    assert not _declares({}), "passed a charter with no invoke"
    assert _declares({"invoke": "x\n" + _INVOKE + "\n"}), "missed the invoke inside a longer field"


def test_it_declares_every_file_it_reads_as_text():
    """Clause 3: every repo file this proof reads as text is named in SCANS or imported, read through
    the one shared reader, cairn/tools/proof_reads (d039c5541d1a)."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Clause 4: every file this proof declares it reads lies in cairn/tools/base/ (RULE 1, outline 19.6)."""
    outside = [s for s in SCANS if not s.startswith("cairn/tools/base/")]
    assert outside == [], f"declared reads outside cairn/tools/base/: {outside}"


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
