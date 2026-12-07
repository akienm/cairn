"""`cairn codemother cross <ticket>` has the ticket queue itself at clearance — teeth a hollow build could not pass.

Ticket 0be964512fb0 (clause 9) thinned codemother's cross mouth, cairn/devices/codemother/0/bin/cross: it
instantiates the ticket and has it queue itself at clearance, fileref only. Its proof was a tooth in
cairn/devices/codemother/machines/clearance/proofs/test_clearance_berths_in_codemother.py, which read the mouth
from outside clearance. RULE 1 (outline 19.6): a ticket's proofs measure only its own component, and clearance's
charter does not name the mouth, so the check moves here, to the device whose file it reads (ticket 025095f44db2).

  1. the mouth sends no `cross` verb, has the ticket queue itself at clearance, and, run bare, refuses with a
     usage line naming `cross <ticket>` and no `<target>`;
  2. the same check names each lack in a mouth text it builds, and passes the thin one;
  3. every repo file this proof reads as text is declared (SCANS or import);
  4. every declared read lies in cairn/devices/codemother/.

Run: bin/cairn test cairn/devices/codemother/proofs/test_the_cross_mouth_has_the_ticket_queue_itself.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO))

PROVES = {
    "025095f44db2": {
        "1": "test_the_cross_mouth_has_the_ticket_queue_itself",
        "2": "test_the_check_names_each_lack_and_passes_a_thin_mouth",
        "3": "test_it_declares_every_file_it_reads_as_text",
        "4": "test_it_reads_only_its_own_component",
    },
    "0be964512fb0": {"9": "test_the_cross_mouth_has_the_ticket_queue_itself"},
}

SCANS = ["cairn/devices/codemother/0/bin/cross"]

MOUTH = _REPO / "cairn/devices/codemother/0/bin/cross"


def _text_lacks(text: str) -> list:
    """What the mouth's text lacks to be thin: it may not send verb 'cross', and must have the ticket
    queue itself at clearance."""
    bad = []
    if re.search(r"verb\s*=\s*['\"]cross['\"]", text):
        bad.append("the mouth still sends verb 'cross'")
    if not re.search(r"\.queueme\(\s*['\"]clearance['\"]", text):
        bad.append("the mouth does not have the ticket queue itself at clearance")
    return bad


def _usage_lacks(returncode: int, usage: str) -> list:
    """What a bare run lacks: it must refuse, naming `cross <ticket>` and never `<target>`."""
    if returncode == 0 or "cross <ticket>" not in usage or "<target>" in usage:
        return [f"bare mouth: exit {returncode}, said {usage.strip()[:200]!r}"]
    return []


def test_the_cross_mouth_has_the_ticket_queue_itself():
    from cairn.tools.base.script_argv import bash_script_argv
    bad = _text_lacks(MOUTH.read_text(encoding="utf-8"))
    r = subprocess.run([*bash_script_argv(MOUTH)], cwd=_REPO, capture_output=True, text=True, timeout=60)
    bad += _usage_lacks(r.returncode, r.stdout + r.stderr)
    assert bad == [], "; ".join(bad)


def test_the_check_names_each_lack_and_passes_a_thin_mouth():
    fat = "bus.ask(verb='cross', target=t)\n"
    assert _text_lacks(fat) == ["the mouth still sends verb 'cross'",
                                "the mouth does not have the ticket queue itself at clearance"], _text_lacks(fat)
    assert _text_lacks("out = ticket.queueme('clearance', participant=v)\n") == [], "the check named a thin mouth"
    assert _usage_lacks(0, "usage: cairn codemother cross <ticket>"), "the check passed a bare run that exited 0"
    assert _usage_lacks(1, "usage: cairn codemother cross <target>"), "the check passed a usage naming <target>"
    assert _usage_lacks(1, "usage: cairn codemother cross <ticket> [--timeout <s>]") == [], "the check named a good usage"


def test_it_declares_every_file_it_reads_as_text():
    """Clause 3: every repo file this proof reads as text is named in SCANS or imported, read through
    the one shared reader, cairn/tools/proof_reads (d039c5541d1a)."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Clause 4: every file this proof declares it reads lies in cairn/devices/codemother/ (RULE 1, outline 19.6)."""
    outside = [s for s in SCANS if not s.startswith("cairn/devices/codemother/")]
    assert outside == [], f"declared reads outside cairn/devices/codemother/: {outside}"


TEETH = (test_the_cross_mouth_has_the_ticket_queue_itself,
         test_the_check_names_each_lack_and_passes_a_thin_mouth,
         test_it_declares_every_file_it_reads_as_text,
         test_it_reads_only_its_own_component)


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
