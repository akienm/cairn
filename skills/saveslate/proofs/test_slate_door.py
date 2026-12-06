"""PROOF — the slate door refuses complete, writes only what passed, pollutes nothing.

Run bare:  PYTHONPATH=$HOME/dev/src/cairn python3 skills/saveslate/proofs/test_slate_door.py
Run twice; never trust the first green.
"""

from __future__ import annotations

import json
import sys
import subprocess as _sp
import tempfile
from datetime import datetime
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO))

from cairn.machines.learning_block.learning_block import DoorRefused, read_trace  # noqa: E402

sys.path.insert(0, str(_REPO / "skills" / "saveslate"))
import door  # noqa: E402

PASSES = 0
# What this proof reads as text, declared so its seal stales when those bytes move
# (ticket 9a256ba13753; the reader is cairn/tools/proof_reads).
SCANS = ["skills/saveslate/intention+why.json"]
PROVES = {
    "9a256ba13753": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
}


def ok(name, cond, detail=""):
    global PASSES
    if not cond:
        print(f"RED  {name}  {detail}")
        raise SystemExit(1)
    PASSES += 1
    print(f"  ok {name}")


def fields_of(exc): return [l["field"] for l in (getattr(exc, "lacks", None) or [])]


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        slates = tmp / "slates"; slates.mkdir()
        berths = tmp / "berths"; traces = tmp / "traces"
        HEADS = {"cairn": "aaa111", "CairnCommons": "bbb222"}
        roots = dict(heads=HEADS, slates_dir=slates, berths=berths, trace_root=traces)

        GOOD = {
            "slate_id": "2026-08-03-fixture-close",
            "at_sea": "fixture voyage at PROVED",
            "next_direction": "fixture next",
            "open_threads": ["one thread"],
            "instruments_read": {"git_heads": dict(HEADS),
                                 "cursors_touched": "t1 -> PROVED"},
            "bullets": [{"text": "fixture close", "stratum": "code"}],
            "exit": "routed_forward",
        }

        live_trace = Path.home() / ".cairn/devices/learning_block/0/traces/skill:saveslate.jsonl"
        live_before = live_trace.read_bytes() if live_trace.exists() else None

        # 0. THE FIXTURE MUST NOT MOVE THE REAL REPOS. This is the first tooth because it
        # guards every tooth after it: the door's first act used to be an unconditional
        # commit-and-push of ~/dev/src/cairn and ~/dev/src/CairnCommons, fired BEFORE any
        # judging, so every `door.fire(..., **roots)` below was a live write. Measured
        # 2026-09-08: this proof landed commit 8386c43 over 14 files of another voyage's
        # uncommitted work, then died on `git push` exit 128 inside the tester's netns.
        #
        # A HOLLOW BUILD PASSES THE OTHER TOOTH SHAPE, NOT THIS ONE. Asserting "no exception"
        # would go green the moment the network came back, and asserting "the repo is clean"
        # would go green on a clean tree — which is precisely how the August seal was taken.
        # The falsifiable claim is that the two HEADs are the SAME SHA before and after a
        # full fixture fire, on a tree in whatever state the operator left it.
        def _head(repo):
            r = _sp.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                        capture_output=True, text=True, timeout=10)
            return r.stdout.strip() if r.returncode == 0 else None
        heads_before = {r: _head(r) for r in (_REPO, door._COMMONS)}

        # 1. stale heads refuse, naming live vs packet, and write NO slate — twice, same set
        stale = dict(GOOD, instruments_read={"git_heads": {"cairn": "old", "CairnCommons": "bbb222"}})
        for attempt in (1, 2):
            try:
                door.fire(stale, **roots)
                ok(f"stale heads refused (pass {attempt})", False)
            except DoorRefused as exc:
                msg = str(exc)
                ok(f"stale heads refused (pass {attempt})",
                   "never looked at the world" in msg and "old" in msg and "aaa111" in msg, msg)
        ok("refusal wrote no slate", not any(slates.iterdir()))

        # 2. missing git_heads refused with the instrument named
        headless = dict(GOOD, instruments_read={"cursors_touched": "x"})
        try:
            door.fire(headless, **roots)
            ok("headless refused", False)
        except DoorRefused as exc:
            ok("headless refused", "git rev-parse HEAD" in str(exc))

        # 3. extra keys refused naming the reader's closed set
        try:
            door.fire(dict(GOOD, how_this_session_went="great"), **roots)
            ok("extra key refused", False)
        except DoorRefused as exc:
            ok("extra key refused", "CLOSED SET" in str(exc) and
               "how_this_session_went" in str(exc))

        # 4. over-ceiling refused naming the standing cost and the measured corpus
        try:
            door.fire(dict(GOOD, at_sea="x" * (door.CEILING + 1)), **roots)
            ok("ceiling refused", False)
        except DoorRefused as exc:
            ok("ceiling refused", "standing tax" in str(exc) and "6,880" in str(exc))

        # 5. flat + semantic lacks in ONE refusal
        try:
            door.fire({k: v for k, v in stale.items() if k != "bullets"}, **roots)
            ok("flat+semantic one pass", False)
        except DoorRefused as exc:
            f = fields_of(exc)
            ok("flat+semantic one pass", "bullets" in f and "instruments_read" in f, f)

        # 6-8. a conforming close berths AND writes the slate with exactly the template keys
        result = door.fire(dict(GOOD), session="sess-1", **roots)
        ok("conforming close berths", bool(result.get("berth")) and Path(result["berth"]).exists())
        slate_path = Path(result["slate"])
        ok("the slate is written by the same act", slate_path.exists())
        rec = json.loads(slate_path.read_text())
        ok("the slate carries exactly the template keys",
           sorted(rec) == sorted(("id", "date", "written_at", "session", "author", "host",
                                  "at_sea", "next_direction", "open_threads"))
           and rec["session"] == "sess-1" and rec["id"] == GOOD["slate_id"], rec)

        # 8b. written_at is the INSTANT, not the day again. The hollow build stamps
        # when.date() into it: the key exists, the shape looks right, and the reader
        # still cannot rank two slates written the same day — which is the entire
        # defect this field was added for (2026-08-03: three slates, one date, the
        # 15:50 one named current over the 16:41 one). So two fires on the SAME DAY
        # must produce written_at values that differ and order in write order.
        d1, d2 = datetime(2026, 8, 3, 15, 50, 12), datetime(2026, 8, 3, 16, 41, 35)
        r1 = door.fire(dict(GOOD, slate_id="2026-08-03-fixture-earlier"),
                       now=d1, **roots)
        r2 = door.fire(dict(GOOD, slate_id="2026-08-03-fixture-later"),
                       now=d2, **roots)
        e = json.loads(Path(r1["slate"]).read_text())
        l = json.loads(Path(r2["slate"]).read_text())
        ok("same-day writes share a date", e["date"] == l["date"] == "2026-08-03")
        ok("written_at still tells them apart",
           e["written_at"] != l["written_at"], (e["written_at"], l["written_at"]))
        ok("written_at orders in write order", e["written_at"] < l["written_at"],
           (e["written_at"], l["written_at"]))
        ok("written_at is the door's own instant, not a re-derived day",
           l["written_at"] == "2026-08-03T16:41:35", l["written_at"])

        # 8c. an author-supplied stamp is refused WITH THE TRUE WHY. The charter
        # template names written_at, so a packet-composer will plausibly supply it.
        # The refusal must not say "a key nothing reads" — the reader reads it;
        # it is refused because only the door may mint it (an author-supplied
        # value could backdate the record — the two-witness argument again).
        try:
            door.fire(dict(GOOD, slate_id="2026-08-03-fixture-backdate",
                           written_at="1999-01-01T00:00:00"), **roots)
            ok("author-supplied written_at refused", False)
        except DoorRefused as exc:
            ok("author-supplied written_at refused", "written_at" in fields_of(exc))
            ok("...with the true why, not 'a key nothing reads'",
               "backdate" in str(exc) and "nothing reads" not in str(exc), str(exc)[:200])
        ok("the backdate refusal wrote no slate",
           not (slates / "2026-08-03-fixture-backdate.json").exists())

        # 9. id collision refuses (a slate is never an overwrite)
        try:
            door.fire(dict(GOOD), **roots)
            ok("id collision refused", False)
        except DoorRefused as exc:
            ok("id collision refused", "never an overwrite" in str(exc))

        # 10. both edges traced in the injected root, judge named
        recs = read_trace("skill:saveslate", root=traces)
        ok("both edges traced",
           any(r["event"] == "door_pass" for r in recs) and
           any(r["event"] == "send_back" and r["data"].get("judge") == "slate-door"
               for r in recs))

        # 11. the coinage is named at both mouths
        charter = json.loads((_REPO / "skills/saveslate/intention+why.json").read_text())
        ok("the coined convention is written down",
           "coined" in charter["input_contract"]["instruments_read"]
           and "coined" in (door.judge_packet.__doc__ or "") + (door.__doc__ or ""))

        # 12. live default heads read the real repos (shape only — hashes are 40-hex)
        live = door.live_git_heads()
        ok("live heads provider reads the world",
           all(isinstance(v, str) and len(v) == 40 for v in live.values()), live)

        # 13. the live trace is byte-identical across the whole proof run
        live_after = live_trace.read_bytes() if live_trace.exists() else None
        ok("live trace untouched by the proof", live_before == live_after)

    # --- teeth below test the GENERIC CLI path (the side-path ticket) ---
    # _sp is imported at module scope (tooth 0 needs it before this point); a local
    # re-import here made it a LOCAL name and unbound it for the whole function.
    live = door.live_git_heads()
    slate_id = f"proof-fixture-generic-cli-{datetime.now().strftime('%Y%m%dT%H%M%S')}"

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        packet_path = tmp / "cli_packet.json"
        packet_path.write_text(json.dumps({
            "slate_id": slate_id,
            "at_sea": "fixture via generic CLI",
            "next_direction": "fixture next",
            "open_threads": ["one thread"],
            "instruments_read": {"git_heads": live,
                                 "cursors_touched": "t1 -> PROVED"},
            "bullets": [{"text": "generic CLI test", "stratum": "code"}],
            "exit": "routed_forward",
        }))

        # 14. the generic CLI for saveslate produces both a berth AND a slate
        # THE FIXTURE STEERS THE STORE, AND THAT IS WHAT KEEPS IT A FIXTURE. This tooth
        # used to let the CLI write into the real CairnCommons/slates and unlink after —
        # which meant it also reached door.fire's LIVE boundary and auto-committed both
        # real repos (b5423c2, pushed). The env var is the same live/fixture seam
        # `door.fire` already discriminates on, reachable from a subprocess.
        cli_slates = tmp / "slates"
        cli_slates.mkdir()
        r = _sp.run([sys.executable, "-m", "cairn.machines.skill_block",
                     "fire", "saveslate", str(packet_path)],
                    capture_output=True, text=True, timeout=30,
                    env={**__import__("os").environ, "PYTHONPATH": str(_REPO),
                         "CAIRN_SAVESLATE_SLATES_DIR": str(cli_slates)})
        ok("generic CLI exits 0 for saveslate", r.returncode == 0, r.stderr)
        result = json.loads(r.stdout)
        ok("generic CLI berths saveslate", bool(result.get("berth")))
        ok("generic CLI writes the slate file",
           bool(result.get("slate")) and Path(result["slate"]).exists())
        ok("the fixture's slate landed in the FIXTURE store",
           Path(result["slate"]).parent == cli_slates, result["slate"])
        ok("the real slates store never saw the fixture id",
           not (_REPO.parent / "CairnCommons" / "slates" / f"{slate_id}.json").exists())
        slate_data = json.loads(Path(result["slate"]).read_text())
        ok("the slate carries the template keys",
           set(slate_data.keys()) == {"id", "date", "written_at", "session", "author", "host",
                                      "at_sea", "next_direction", "open_threads"})

        # 15. a non-composing-door skill still fires through the generic path
        intent_path = tmp / "intent_packet.json"
        intent_path.write_text(json.dumps({
            "from_idea": "none, because proof fixture — see skills/saveslate/proofs/test_slate_door.py",
            "task_or_ticket": "task",
            "what": "proof fixture", "how": "fixture",
            "traces_to": "nothing — fixture",
            "shape": "aside", "falsifier": "fixture",
            "challenge": {"better_approach": "none", "prior_art": "none",
                          "hidden_assumption": "none", "real_collision": "none",
                          "back_up": "proceed"},
            "exit": "routed_out",
            "bullets": [{"text": "fixture", "stratum": "code"}],
        }))
        # CAIRN_SKILL_BERTHS, and it is the SAME GUARD as the slates dir two teeth up.
        # Without it this fire lands a LIVE berth: the door's root is read from that var
        # at import (skill_block.py:_BERTHS), the fire is a subprocess, and nothing else
        # in the environment redirects it. Measured 2026-09-09 — Akien found FOUR berths
        # titled "proof fixture" sitting in his operator review queue, one per run of this
        # proof, each one asking a human to adjudicate a packet that exists to exercise a
        # wire. The naming discipline held (every field says "fixture", and from_idea names
        # this file), which is the only reason they were closeable on sight rather than
        # investigated. The guard below is what stops them being written at all.
        cli_berths = tmp / "berths"
        r = _sp.run([sys.executable, "-m", "cairn.machines.skill_block",
                     "fire", "intent", str(intent_path)],
                    capture_output=True, text=True, timeout=30,
                    env={**__import__("os").environ, "PYTHONPATH": str(_REPO),
                         "CAIRN_SKILL_BERTHS": str(cli_berths)})
        ok("non-composing skill fires through generic path", r.returncode == 0, r.stderr)
        result = json.loads(r.stdout)
        ok("non-composing skill berths normally", bool(result.get("berth")))
        ok("non-composing skill has no slate key", "slate" not in result)
        ok("the fixture's berth landed in the FIXTURE berth root",
           Path(result["berth"]).is_relative_to(cli_berths), result["berth"])
        ok("the LIVE berth root never saw the fixture firing",
           not any(p.name == Path(result["berth"]).name
                   for p in (Path.home() / ".cairn" / "devices" / "skill_block" / "0"
                             / "berths").rglob("*.json")),
           "a fixture packet reached the operator's review queue — the queue asks a human "
           "to adjudicate a wire test, and the human pays that cost once per run")

        # 0b. THE READ-BACK for tooth 0. Every fire above ran with injected roots; if any
        # one of them reached the live boundary, a HEAD moved. Checked at the END rather
        # than after each fire so the claim covers the whole fixture run, refusals included
        # — a refusal wrote no slate, and it must not have written a commit either.
        for repo, before in heads_before.items():
            ok(f"fixture fires left {repo.name} HEAD unmoved", _head(repo) == before,
               f"{before} -> {_head(repo)} — the door committed the real repo from a "
               f"fixture caller; the live-boundary guard in fire() is gone")

    print(f"GREEN — {PASSES} teeth")
    return 0


def test_it_declares_every_file_it_reads_as_text():
    """Ticket 9a256ba13753 clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal. Read through the one shared reader,
    cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket 9a256ba13753 clause 2: every file this proof declares it reads lies in its own component,
    skills/saveslate/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("skills/saveslate/")]
    assert outside == [], f"declared reads outside skills/saveslate/: {outside}"


if __name__ == "__main__":
    _rc = main()
    # The SCANS teeth run here, after the runner above, which calls a fixed list and would never reach them.
    for _tooth in (test_it_declares_every_file_it_reads_as_text, test_it_reads_only_its_own_component):
        try:
            _tooth()
            print(f"  PASS   {_tooth.__name__}")
        except AssertionError as _exc:
            print(f"  RED    {_tooth.__name__}: {_exc}")
            _rc = 1
    raise SystemExit(_rc)
