"""PROOF: the house commons has one writer, codemother's commons machine (ticket 696eac5779a5).

Outline 9.4.15. The machine signs each commit with ``Commons-Writer: codemother``. Measured
2026-12-12: 0051182c3 (/idea), 39e5668a1 and a92dd004f (``cairn artifact write`` then a hand commit)
were house-commons commits without it; their callers now ask the machine (3281fe647e5d,
4b68a7a3ab02), and the charter's ``one_writer_cutover`` is the commons sha where the last landed.

The world is a scratch git repo: hand commits, then a scratch cutover, then signed commits and one
unsigned. No live repo is read.

Run: bin/cairn test cairn/devices/codemother/machines/commons/proofs/test_the_house_commons_has_one_writer.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"696eac5779a5": {
    "1": "an_unsigned_commit_after_the_cutover_is_named",
    "2": "a_history_signed_after_the_cutover_reads_green",
    "3": "hand_commits_before_the_cutover_never_red",
}}

SIGNED = "\n\nAsked-by: cc\nCommons-Writer: codemother"


def _git(cwd: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), "-c", "user.name=scratch", "-c",
                          "user.email=scratch@example.invalid", "-c", "core.hooksPath=/dev/null",
                          *args], capture_output=True, text=True, env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout.strip()


def _commit(repo: Path, name: str, message: str) -> str:
    (repo / name).write_text(name + "\n")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _world():
    """A scratch commons: two hand commits, the cutover (a hand commit), two signed after it."""
    from cairn.tools.scratch.scratch import scratch_dir
    repo = scratch_dir("one-writer-") / "CairnCommons"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    hand = [_commit(repo, "a.json", "a hand commit before the cutover"),
            _commit(repo, "b.json", "another hand commit")]
    cut = _commit(repo, "c.json", "the cutover: the last caller landed")
    signed = [_commit(repo, "d.json", "d through the machine" + SIGNED),
              _commit(repo, "e.json", "e through the machine" + SIGNED)]
    return repo, hand, cut, signed


def an_unsigned_commit_after_the_cutover_is_named():
    from cairn.devices.codemother.machines.commons.one_writer import one_writer_holds
    repo, _, cut, _ = _world()
    stray = _commit(repo, "f.json", "a hand commit after the cutover\n\nAsked-by: cc")
    tail = _commit(repo, "g.json", "g through the machine" + SIGNED)
    named = one_writer_holds(repo, cut)
    assert named == [stray], f"expected only {stray[:9]} named, saw {[s[:9] for s in named]}"
    assert tail not in named
    # a trailer quoted in the subject's paragraph is not a trailer
    quoted = _commit(repo, "h.json", "mentions Commons-Writer: codemother inline")
    assert one_writer_holds(repo, cut) == [stray, quoted], "a quoted trailer read as a signature"


def a_history_signed_after_the_cutover_reads_green():
    from cairn.devices.codemother.machines.commons.one_writer import one_writer_holds
    repo, _, cut, _ = _world()
    assert one_writer_holds(repo, cut) == [], "a signed history after the cutover read red"


def hand_commits_before_the_cutover_never_red():
    from cairn.devices.codemother.machines.commons.one_writer import (CutoverUnreadable,
                                                                      one_writer_holds)
    repo, hand, cut, _ = _world()
    named = one_writer_holds(repo, cut)
    assert not set(hand) & set(named) and cut not in named, f"history before the cutover red: {named}"
    # a cutover the repo does not hold is said, never read as green
    try:
        one_writer_holds(repo, "0" * 40)
    except CutoverUnreadable:
        pass
    else:
        raise AssertionError("an unknown cutover read as green")


TEETH = (an_unsigned_commit_after_the_cutover_is_named,
         a_history_signed_after_the_cutover_reads_green,
         hand_commits_before_the_cutover_never_red)


def main() -> int:
    failed = 0
    for tooth in TEETH:
        try:
            tooth()
            print("  green %s" % tooth.__name__)
        except Exception as exc:  # a tooth's red is any failure, named
            failed += 1
            print("  RED   %s: %s: %s" % (tooth.__name__, type(exc).__name__, exc))
    print("%d passed, %d failed out of %d" % (len(TEETH) - failed, failed, len(TEETH)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
