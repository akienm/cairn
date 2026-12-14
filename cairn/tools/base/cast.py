"""cairn cast — the CLI face of the casting door, and the sweep that reads the store's
backlog back (ticket 23089d52d805, 2026-09-18).

Two mouths, one implementation (``transitions.cast_ticket``):

    python3 -m cairn.tools.base.cast <fields.json> --actor <who>   # exit 0 path / exit 1 refusal
    python3 -m cairn.tools.base.cast --sweep [commons_root]         # JSON, exit 0 always

THE SWEEP REPORTS AND FAILS NOTHING. The ticket's hard bound (constraints.out, and
watchme_spec.py's record of the same stone paid for twice): a check that retro-reds every
open boat is a check that gets disabled. So ``sweep_casts`` classifies every standing
ticket by the FIRST journal entry that names it and never raises — the classes are the
vocabulary the WATCHME probe (probes/the_casting_door_has_callers.py) counts arrivals
in, and the ``landing`` is the earliest cast that went through the door, derived from
the journal rather than stored anywhere:

    through_the_door   created (sha_before 'absent') with transitions.py's ``cast_ticket`` frame in the stack,
                       or added by a commons-machine commit whose subject is a cast (``machine_casts``)
    journaled_beside   created through the artifact door by some other frame
    pre_door           first entry is the journal's ``genesis`` of an already-standing file
    past_horizon       the index names the file, but no entry in this box's trail does
    unjournaled        no journal entry names the file at all

THE FIRST ENTRY IS READ FROM THE TRAIL, NOT THE INDEX (ticket 3a977523f644). Since b15da5656579
the commons journal is an INDEX holding only each path's newest entry, and every entry lands in
a day trail under this box's logs for 30 days (``artifact.read_trail``). The index can no longer
say how a ticket was first written, so the trail answers. Its reach is THIS BOX, 30 DAYS: a
ticket cast elsewhere, or longer ago, reads ``past_horizon``, which is a horizon, not a hand.

Measured at the build (2026-09-18): 307 hex-id tickets — 289 pre_door, 18 journaled_beside,
0 unjournaled, 0 through_the_door. The first door-cast is the first row in the first class.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from cairn.tools.base.ticket_file import plans

_CLASSES = ("through_the_door", "journaled_beside", "pre_door", "past_horizon", "unjournaled")
HORIZON = "this box's artifact trail, 30 days (artifact.read_trail)"
# The door's OWN frame, not any function that happens to share its name: a scratch helper
# named cast_ticket wrote 5 tickets on 2026-09-16 (castlib.py:83:cast_ticket) and the bare
# ':cast_ticket' suffix credited them to a door that did not exist yet.
_DOOR_FRAME = re.compile(r"(^|/)transitions\.py:\d+:cast_ticket$")


# A HOUSE CAST CARRIES NO DOOR FRAME (ticket be1746341e9d). Since 53bc5a4f001b the cast door
# hands a house cast to codemother's commons machine, which writes in its own process, so the
# journal's stack shows the machine and not transitions.py. The machine stamps every commit it
# makes with this trailer and uses the asker's why as the subject; the cast door's why begins
# ``cast_ticket: ``. The literal text is matched here so this tool imports nothing of hers.
_MACHINE_TRAILER = "Commons-Writer: codemother"
_CAST_SUBJECT = "cast_ticket: "


def machine_casts(commons_root: Path) -> frozenset[str]:
    """The ``tickets/`` paths the commons machine ADDED in a commit whose subject is a cast.

    One ``git log`` over the commons. Never raises: a commons that is not a git repository, or
    a git that fails, gives the empty set, and every house cast then reads ``journaled_beside``
    as it did before this existed (the sweep reports, it never fails)."""
    import os
    import subprocess
    from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        out = subprocess.run(
            ["git", "-C", str(commons_root), "log", "--grep", _MACHINE_TRAILER, "--fixed-strings",
             "--diff-filter=A", "--name-only", "--format=%x00%s"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
            timeout=120, **windowless_kwargs())
    except (OSError, subprocess.SubprocessError):
        return frozenset()
    if out.returncode != 0:
        return frozenset()
    found: set[str] = set()
    for commit in out.stdout.split("\x00")[1:]:
        subject, _, names = commit.partition("\n")
        if not subject.startswith(_CAST_SUBJECT):
            continue
        found.update(n.strip() for n in names.splitlines() if n.strip().startswith("tickets/"))
    return frozenset(found)


def classify(first: dict | None, by_machine: frozenset[str] = frozenset()) -> str:
    """The class of a ticket whose first journal entry is ``first`` (None: never named).

    ``by_machine`` is ``machine_casts``: a creation at one of those paths went through the door
    by way of the commons machine, though no door frame is on its stack."""
    if first is None:
        return "unjournaled"
    if first.get("verb") == "genesis":
        return "pre_door"
    if first.get("sha_before") == "absent" and (
            first.get("path") in by_machine
            or any(_DOOR_FRAME.search(str(f)) for f in first.get("stack") or ())):
        return "through_the_door"
    return "journaled_beside"


def sweep_casts(commons_root: Path) -> dict:
    """Classify every ``tickets/*.json`` under ``commons_root`` by its first entry in the trail.

    Returns ``{"counts": {class: n}, "tickets": {rel: class}, "landing": entry|None}`` where
    ``landing`` is the earliest ``through_the_door`` entry in journal order. Never raises: an
    unreadable journal reads as empty (every ticket then ``unjournaled``), which is the
    loud reading — a sweep that could not see the journal must not report a green one."""
    commons_root = Path(commons_root)
    tickets_dir = commons_root / "tickets"
    try:
        from cairn.tools.artifact import artifact as door
        entries = door.read_trail(commons_root)
    except Exception:  # noqa: BLE001 — the sweep reports, it never fails
        entries = []
    try:
        indexed = {e.get("path") for e in door.read_journal(commons_root)}
    except Exception:  # noqa: BLE001 — an unreadable index names nothing: unjournaled, the loud side
        indexed = set()
    by_machine = machine_casts(commons_root)
    first: dict[str, dict] = {}
    landing: dict | None = None
    for e in entries:
        rel = e.get("path")
        if not isinstance(rel, str) or not rel.startswith("tickets/"):
            continue
        if rel not in first:
            first[rel] = e
            if landing is None and classify(e, by_machine) == "through_the_door":
                landing = e
    tickets: dict[str, str] = {}
    try:
        files = plans(tickets_dir)
    except OSError:
        files = []
    for p in files:
        rel = "tickets/" + p.name
        cls = classify(first.get(rel), by_machine)
        tickets[rel] = "past_horizon" if cls == "unjournaled" and rel in indexed else cls
    counts = {c: 0 for c in _CLASSES}
    for c in tickets.values():
        counts[c] += 1
    return {"counts": counts, "tickets": tickets, "landing": landing, "horizon": HORIZON}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip().splitlines()[0])
        print("usage: cairn cast <fields.json> --actor <who> | cairn cast --sweep [commons_root]")
        return 0 if argv else 1
    if argv[0] == "--sweep":
        if len(argv) > 1:
            root = Path(argv[1])
        else:
            from cairn.tools.base.ticket_file import _TICKETS
            root = _TICKETS.parent
        print(json.dumps(sweep_casts(root), indent=2, ensure_ascii=False))
        return 0
    fields = Path(argv[0])
    actor = None
    if "--actor" in argv:
        i = argv.index("--actor")
        actor = argv[i + 1] if i + 1 < len(argv) else None
    if not actor:
        print("cairn cast refused: --actor <who> is required — a cast with no actor has no "
              "who on its journal line", file=sys.stderr)
        return 1
    try:
        doc = json.loads(fields.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"cairn cast refused: {fields} is not readable JSON ({e})", file=sys.stderr)
        return 1
    from cairn.tools.base.transitions import CastRefused, cast_ticket
    try:
        path = cast_ticket(doc, actor=actor)
    except CastRefused as e:
        print(str(e), file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
