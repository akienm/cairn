"""Proof for ticket f7400b0ddb15 — the bare `cairn outlinecheck` is the cairn device's shortcut to codemother's verb.

Outline 5.4.3.7: repo-root bin/ holds only the launcher. 5.4.3.3: a shortcut calls the long form, and the
top-level shortcuts are the cairn device's bin/. Measured 2026-12-06 on bin/cairn.py: a bare word that names
no device resolves cairn/devices/cairn/bin/<word> before the transitional bin/cmd/<word>. So the word
`outlinecheck` answers from cairn/devices/cairn/bin/outlinecheck, which hands its words to
`cairn codemother outline_check outlinecheck` (ticket c0684f4335ff) through the launcher, and bin/cmd/outlinecheck retires.

Every tooth reaches bin only through the launcher, its public mouth. It never reads bin/cmd's files.

  1. `cairn outlinecheck --help`, with the launcher's bin/cmd fallback (CAIRN_CMD_DIR) pointed at an empty
     folder, exits 0 and prints `usage: cairn outlinecheck`;
  2. the shortcut is executable, hands its words to the launcher as `codemother outline_check outlinecheck`, and imports
     nothing from cairn.devices.codemother (RULE 1);
  3. the launcher's own listing of the legacy verbs left in bin/cmd (`cairn` with no words) no longer names
     outlinecheck;
  4. every repo file this proof reads as text is declared;
  5. every declared read lies in cairn/devices/cairn/.

    bin/cairn test cairn/devices/cairn/proofs/test_the_bare_outlinecheck_word_is_the_cairn_devices_shortcut.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "f7400b0ddb15": {
        "1": "test_the_bare_word_answers_help_with_bin_cmd_emptied",
        "2": "test_the_shortcut_hands_off_through_the_launcher_and_imports_no_codemother",
        "3": "test_the_launcher_lists_no_legacy_outlinecheck",
        "4": "test_it_declares_every_file_it_reads_as_text",
        "5": "test_it_reads_only_its_own_component",
    },
}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = ["cairn/devices/cairn/bin/outlinecheck"]
COMP = "cairn/devices/cairn"
SHORTCUT = REPO / SCANS[0]


def _cairn(*words: str, env: dict | None = None) -> subprocess.CompletedProcess:
    bash = [shutil.which("bash") or "bash"] if os.name == "nt" else []   # a shebang script cannot be exec'd on Windows
    launcher = (REPO / "bin" / "cairn").as_posix() if bash else str(REPO / "bin" / "cairn")
    return subprocess.run(bash + [launcher, *words], capture_output=True, text=True, cwd=REPO, timeout=120,
                          env={**os.environ, "PYTHONPATH": str(REPO), **(env or {})})


def test_the_bare_word_answers_help_with_bin_cmd_emptied():
    r = _cairn("outlinecheck", "--help", env={"CAIRN_CMD_DIR": str(scratch_dir("bare-outlinecheck-no-cmd-"))})
    assert r.returncode == 0 and "usage: cairn outlinecheck" in r.stdout, (r.returncode, r.stdout[-200:], r.stderr[-300:])


def test_the_shortcut_hands_off_through_the_launcher_and_imports_no_codemother():
    assert SHORTCUT.is_file(), f"{SCANS[0]} is missing"
    assert os.name == "nt" or os.access(SHORTCUT, os.X_OK), f"{SCANS[0]} is not executable"
    text = SHORTCUT.read_text(encoding="utf-8")
    assert '"codemother", "outline_check", "outlinecheck"' in text, "the shortcut does not hand its words to `cairn codemother outline_check outlinecheck`"
    assert "cairn.devices.codemother" not in text, "the shortcut reaches into codemother's code (RULE 1)"


def test_the_launcher_lists_no_legacy_outlinecheck():
    # An unknown word reaches bin/cairn.py _usage, which lists bin/cmd; no words launches the librarian instead.
    r = _cairn("testing-no-such-word-for-the-legacy-listing")
    assert "legacy verbs" in r.stderr, ("the launcher printed no legacy listing", r.returncode, r.stderr[-400:])
    legacy = r.stderr.split("legacy verbs", 1)[1].splitlines()[1:]
    names = [ln.strip() for ln in legacy if ln.startswith("  ")]
    assert names, r.stderr[-400:]
    assert "outlinecheck" not in names, f"bin/cmd still holds outlinecheck: {names}"


def test_it_declares_every_file_it_reads_as_text():
    """Every repo file this proof reads as text is declared, read through cairn/tools/proof_reads (d039c5541d1a)."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """RULE 1 (outline 19.6): every declared read lies in cairn/devices/cairn/."""
    outside = [x for x in SCANS if not x.startswith(COMP + "/")]
    assert outside == [], f"declared reads outside {COMP}/: {outside}"


def main() -> int:
    teeth = [fn for name, fn in sorted(globals().items()) if name.startswith("test_") and callable(fn)]
    failed = []
    for tooth in teeth:
        try:
            tooth()
        except Exception as e:                       # noqa: BLE001 — the reason is the record
            failed.append(tooth.__name__)
            print(f"  FAIL  {tooth.__name__}: {type(e).__name__}: {str(e)[:300]}")
            continue
        print(f"  PASS  {tooth.__name__}")
    if failed:
        print(f"red — {len(failed)} of {len(teeth)} teeth: {', '.join(failed)}")
        return 1
    print(f"green — {len(teeth)} teeth: the bare `cairn outlinecheck` answers from the cairn device's bin, "
          "hands off to codemother through the launcher, and bin/cmd no longer holds it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
