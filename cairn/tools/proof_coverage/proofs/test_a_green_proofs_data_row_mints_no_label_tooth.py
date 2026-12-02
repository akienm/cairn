#!/usr/bin/env python3
"""Proof that proof_coverage's label fallback mints a tooth only from the report words proofs
print as tooth markers (ticket 9ac5f5e882f1).

Measured 2026-11-22: the GREEN seal cairn/devices/cc/validations/test_a_close_over_a_diverged_repo_rebases_or_stops.json
carried teeth_red ['pull: rc 5, named, no crossing, 1 ahead, no rebase left open'], parsed from
its indented data row '    failed pull: rc 5, ...' by _MARKER_LABEL. Over 900 sealed stdout
tails the label markers that occur as tooth markers are ok, pass, green and red (and their
casings); fail is the red a helper prints. So the label fallback resolves its marker against
that set, and any other red- or green-vocabulary word opening a data row mints nothing.

  (1) a fixture proof this proof writes and runs, printing four PASS teeth around an indented
      data row of that seal's shape ('    failed pull: rc 5, ...'), reads as its four teeth
      green, red empty;
  (2) over fixture stdout tails of every shape the corpus prints (marker-first, marker-last,
      report-word labels, path rows, plain data rows), teeth_printed returns the same green
      and red lists as the pre-change parser (copied below as the baseline);

Clauses 1 and 2 first read live seals: cc's seal (its tooth names hard-coded) and every
validations/*.json tail in the repo. Both re-tested neighbours: 557e115bdff5 renamed a cc
tooth and clause 1 went red with this ticket's code unchanged. A proof validates its own
contract against stand-ins it builds and never re-tests a neighbour (Akien, 2026-12-01), and
a red is first a question of code or tooth (outline 9.4.2.3.7.6): the tooth was wrong, and
the decision is recorded on this ticket in the same act.
  (3) a label line under ok, pass, green, red or fail still mints its tooth in either indented
      or colon form, and one under failed, error, errored, broken, passed or good mints none.

    PYTHONPATH=. python3 cairn/tools/proof_coverage/proofs/test_a_green_proofs_data_row_mints_no_label_tooth.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO))

from cairn.tools.proof_coverage import proof_coverage as pc  # noqa: E402

PROVES = {"9ac5f5e882f1": {
    "1": "test_clause_1_the_cc_data_row_mints_no_red",
    "2": "test_clause_2_every_other_seal_reads_as_before",
    "3": "test_clause_3_only_the_report_words_mint_a_label_tooth",
}}


FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


# THE BASELINE: teeth_printed as it stood before this ticket (cairn main at e77c3bc5d), copied
# whole so clause 2 compares against bytes the build cannot reach.
_B_GREEN = frozenset({"ok", "pass", "passed", "green", "good"})
_B_RED = frozenset({"fail", "failed", "red", "error", "errored", "broken"})
_B_FIRST = re.compile(r"^\s*([A-Za-z]+)[\s:]+(test_[A-Za-z0-9_]+)")
_B_LAST = re.compile(r"(test_[A-Za-z0-9_]+)\s+([A-Za-z]+)\s*$")
_B_LABEL = re.compile(r"^(?:[ \t]+([A-Za-z]+)[ \t]+|([A-Za-z]+)[ \t]*:[ \t]+)(\S.*?)[ \t]*$")
_B_PATH = re.compile(r"^(?:/|~[/\\]|[A-Za-z]:[/\\])")


def _baseline(stdout: str) -> dict:
    green: list[str] = []
    red: list[str] = []
    for line in (stdout or "").splitlines():
        for pattern, marker_group, name_group in ((_B_FIRST, 1, 2), (_B_LAST, 2, 1), (_B_LABEL, None, 3)):
            m = pattern.search(line)
            if not m:
                continue
            marker = pc.fold(m.group(marker_group) if marker_group is not None
                             else (m.group(1) or m.group(2)))
            name = m.group(name_group)
            if pattern is _B_LABEL and _B_PATH.match(name):
                break
            if marker in _B_RED:
                red.append(name)
            elif marker in _B_GREEN:
                green.append(name)
            break
    red_set = set(red)
    return {"green": [t for t in dict.fromkeys(green) if t not in red_set],
            "red": list(dict.fromkeys(red))}


# Clause 1's stand-in: four teeth in the shape the cc close proof prints, around the one
# indented data row the pre-change label fallback read as a red tooth.
FIXTURE_TEETH = ["test_fixture_a_diverged_repo_rebases", "test_fixture_a_failed_pull_stops_the_close",
                 "test_fixture_a_repo_in_sync_closes", "test_fixture_an_unlanded_commit_stops_prove"]
FIXTURE_DATA_ROW = "    failed pull: rc 5, named, no crossing, 1 ahead, no rebase left open"


def _fixture_stdout() -> str:
    import subprocess
    from cairn.tools.scratch.scratch import scratch_dir
    proof = scratch_dir("data-row-fixture-") / "test_fixture_data_row.py"
    lines = [f"print('  PASS  {FIXTURE_TEETH[0]}')", f"print({FIXTURE_DATA_ROW!r})"]
    lines += [f"print('  PASS  {t}')" for t in FIXTURE_TEETH[1:]]
    lines.append("print('all teeth green')")
    proof.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    done = subprocess.run([sys.executable, str(proof)], capture_output=True, text=True, timeout=60)
    return done.stdout


# Clause 2's stand-ins: one tail per shape the corpus prints, none opening a data row with a
# word this change stops reading, so the pre-change parser and this one must agree on each.
FIXTURE_TAILS = [
    "  PASS  test_a\n  FAIL  test_b  — detail\nall teeth green",
    "ok test_one\npassed test_two\nfailed test_three\nerror: test_four\n",
    "test_alpha passed\ntest_beta FAILED\ntest_gamma ok\n",
    "    pass  a labelled tooth\nred: another labelled tooth\nGREEN: a third\n",
    "    ok  /tmp/scratch/fixture.txt\nok: ~/dev/src/x\n    pass  C:\\x\\y\n",
    "  PASS  test_dup\n  FAIL  test_dup\n",
    "measured 12 files\n    rc 0, nothing caught\nsummary: 3 of 3\n",
    "",
]


def test_clause_1_the_cc_data_row_mints_no_red() -> None:
    out = _fixture_stdout()
    got = pc.teeth_printed(out)
    check("test_clause_1_the_cc_data_row_mints_no_red",
          got == {"green": FIXTURE_TEETH, "red": []} and FIXTURE_DATA_ROW in out, f"got {got}")


def test_clause_2_every_other_seal_reads_as_before() -> None:
    differ = [(t, pc.teeth_printed(t), _baseline(t)) for t in FIXTURE_TAILS
              if pc.teeth_printed(t) != _baseline(t)]
    check("test_clause_2_every_other_seal_reads_as_before", not differ,
          f"{len(FIXTURE_TAILS)} tails read, {len(differ)} differ: {differ[:3]}")


def test_clause_3_only_the_report_words_mint_a_label_tooth() -> None:
    wrong = []
    for word, side in (("ok", "green"), ("pass", "green"), ("PASS", "green"), ("green", "green"),
                       ("GREEN", "green"), ("red", "red"), ("RED", "red"), ("fail", "red"), ("FAIL", "red")):
        for line in (f"    {word}  a labelled tooth", f"{word}: a labelled tooth"):
            got = pc.teeth_printed(line)
            if got[side] != ["a labelled tooth"] or got["green" if side == "red" else "red"]:
                wrong.append((line, got))
    for word in ("failed", "error", "errored", "broken", "passed", "good", "Failed", "ERROR"):
        for line in (f"    {word} a data row: rc 5", f"{word}: a data row"):
            got = pc.teeth_printed(line)
            if got != {"green": [], "red": []}:
                wrong.append((line, got))
    check("test_clause_3_only_the_report_words_mint_a_label_tooth", not wrong, f"wrong: {wrong[:4]}")


if __name__ == "__main__":
    for tooth in (test_clause_1_the_cc_data_row_mints_no_red,
                  test_clause_2_every_other_seal_reads_as_before,
                  test_clause_3_only_the_report_words_mint_a_label_tooth):
        try:
            tooth()
        except Exception as exc:  # noqa: BLE001 — a tooth that cannot run is a red, loudly
            check(tooth.__name__, False, f"raised {type(exc).__name__}: {exc}")
    print(f"{len(FAILURES)} failed" if FAILURES else "all teeth green")
    raise SystemExit(1 if FAILURES else 0)
