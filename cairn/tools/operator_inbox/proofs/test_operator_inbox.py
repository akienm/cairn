"""Proof: operator inbox reads live state and matches independent reads."""

import json
from pathlib import Path

from cairn.tools.operator_inbox.inbox import (
    gather_all,
    format_inbox,
    format_summary,
    read_troubles,
    read_adjudications,
    read_lap,
    read_questions,
    read_tickets,
    read_ideas,
    read_intentions,
    show_artifact,
    SECTION_ORDER,
    TICKETS_DIR,
    IDEAS_DIR,
    QUESTIONS_DIR,
    INTENTIONS_DIR,
    TERMINAL_STATES,
)

# The reader's own label derivation (cursor_of, status_label, with_derived_phase) is bound
# at CALL time inside the tooth that checks it — 3feb201c84ea added those names, and a
# proof that binds them at import cannot reach its first tooth under a hollow reading.
# What this proof reads as text, declared so its seal stales when those bytes move
# (ticket d6f0b65925e7; the reader is cairn/tools/proof_reads).
SCANS = ["cairn/tools/operator_inbox/proofs/fixtures/v1_render_baseline.txt",
         "cairn/tools/operator_inbox/proofs/fixtures/v1_ticket.json"]

PROVES = {
    "d6f0b65925e7": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    # 8bd8b0f0b92e — the relayed-path tooth renders its own fixture path
    "8bd8b0f0b92e": {
        "1": "test_an_indented_relayed_line_naming_an_inbox_path_passes_the_operator_word_check",
        "2": "test_an_indented_relayed_line_naming_an_inbox_path_passes_the_operator_word_check",
    },
    "3feb201c84ea": {"1": "test_tickets_match_independent_read"},
    # 38d10e8650c9 — child A of d421051bc1f7: the renderer reads a ticket of decisions
    "38d10e8650c9": {
        "1": "test_format_ticket_v2_one_screen",
        "2": "test_format_ticket_v1_byte_identical",
    },
    # 3ed960cc402e — an idea past idea is not an open idea (Akien 2026-09-07)
    "3ed960cc402e": {
        "1": "test_read_ideas_reports_only_the_open_one",
        "2": "test_read_intentions_reports_only_the_one_without_a_ticket",
        "3": "test_ideas_match_independent_read",
        "4": "test_the_dead_from_idea_rule_is_gone",
        "5": "test_inbox_and_dashboard_print_the_same_open_idea_and_intention_counts",
    },
    # 0162736f42ed — the operator-word tooth judges only the inbox's own structure (2026-10-11)
    "0162736f42ed": {
        "1": "test_an_indented_relayed_line_naming_an_inbox_path_passes_the_operator_word_check",
        "2": "test_an_unindented_akien_inbox_header_still_fails_the_operator_word_check",
    },
}


def test_troubles_match_independent_read():
    # Independent: count the files at the top of the store (location is liveness), through
    # the tool trouble publishes for its store (RULE 1; ticket 5e1b0c7d2a94).
    from cairn.devices.trouble.tools.store import store
    independent_live = list(store.store_root().glob("*.json"))
    result = read_troubles()
    assert result["live_count"] == len(independent_live)


def test_adjudications_match_independent_read():
    from cairn.machines.skill_block.skill_block import pending_reviews
    independent = pending_reviews()
    result = read_adjudications()
    assert result["count"] == len(independent)
    independent_ids = {f.get("berth_id") for f in independent}
    result_ids = {f.get("berth_id") for f in result["findings"]}
    assert result_ids == independent_ids


def test_questions_match_independent_read():
    """``resolved`` is the discriminator, not the filename: since ticket 9adc6fddf185
    (2026-09-14) an answered question keeps its ``open-`` name and carries ``resolved``.
    The independent read counts what the lane's contract counts — unresolved, plus
    unreadable (which counts as unresolved, Law 7). Stale form found red 2026-09-15
    (1 open against 7 files) while ticket fb988505c5cb sealed this file."""
    result = read_questions()
    if QUESTIONS_DIR.exists():
        independent = 0
        for p in QUESTIONS_DIR.glob("open-*.json"):
            try:
                doc = json.loads(p.read_text())
            except (json.JSONDecodeError, OSError):
                independent += 1
                continue
            if not (isinstance(doc, dict) and doc.get("resolved")):
                independent += 1
        assert result["count"] == independent
    else:
        assert result["count"] == 0


def test_tickets_match_independent_read():
    from cairn.tools.operator_inbox.inbox import cursor_of, status_label, with_derived_phase
    result = read_tickets()
    independent_count = 0
    if TICKETS_DIR.exists():
        for p in TICKETS_DIR.glob("*.json"):
            # 284798998ab0: a ticket is plan + state; the state file is read WITH its plan,
            # by hand rather than through ticket_file, so this read stays independent
            if p.name.startswith("_") or p.name.endswith(".state.json"):
                continue
            try:
                t = json.loads(p.read_text())
                sp = p.with_name(p.name[:-5] + ".state.json")
                if isinstance(t, dict) and sp.is_file():
                    t = {**t, **json.loads(sp.read_text())}
            except (json.JSONDecodeError, OSError):
                continue
            if not isinstance(t, dict) or t.get("role") in ("store-charter", "charter"):
                continue
            if not isinstance(t.get("workflow_and_state"), str):
                continue
            label = status_label(cursor_of(t["workflow_and_state"]))
            if label.split(":")[0] in TERMINAL_STATES:
                continue
            independent_count += 1
    assert result["total_not_done"] == independent_count
    # one status: every record's label IS status_label(cursor_of(its own state string)),
    # with the DERIVED in-process phase overlaid (ruling 2026-09-08: in-process is runtime
    # state, never stored, so the file says :waiting while a live sail says :in-process —
    # found red 2026-09-15 with ticket fb988505c5cb's own voyage in flight).
    for r in result["records"]:
        src = Path(r["source"])  # 284798998ab0: the cursor stands in the plan's state file
        sp = src.with_name(src.name[:-5] + ".state.json")
        own = {**json.loads(src.read_text()),
               **(json.loads(sp.read_text()) if sp.is_file() else {})}["workflow_and_state"]
        assert r["label"] == status_label(with_derived_phase(cursor_of(own), r["id"])), \
            (r["id"], r["label"], own[:80])


# --- moved on (ticket 3ed960cc402e): an artifact past its stage is not reported at it ---

def _fixture_stages(root: Path) -> dict:
    """Four ideas and two intentions with a KNOWN answer: exactly one of each is open.
    A hollow read_ideas (folder census) answers 4; a hollow read_intentions answers 2."""
    ideas = root / "ideas"
    intentions = root / "intentions"
    tickets = root / "tickets"
    firings = root / "skill_block_instance"
    for d in (ideas, intentions, tickets, firings / "berths" / "intent",
              firings / "logs" / "reviewed" / "intent"):
        d.mkdir(parents=True)
    for stem in ("2026-01-01-cited-by-a-ticket", "2026-01-02-named-by-a-firing",
                 "2026-01-03-acted-on", "2026-01-04-still-open"):
        (ideas / f"{stem}.json").write_text(json.dumps({
            "prose": f"idea {stem}", "author": "Akien",
            **({"acted_on": True, "acted_on_note": "hand-set"} if stem.endswith("acted-on") else {}),
        }))
    (ideas / "_store.json").write_text("{}")                    # underscore files are not ideas
    (intentions / "I-with-a-ticket.md").write_text("# with a ticket\n")
    (intentions / "I-no-ticket-yet.md").write_text("# no ticket yet\n")
    (tickets / "aaaaaaaaaaaa-fixture.json").write_text(json.dumps({
        "id": "aaaaaaaaaaaa", "title": "fixture",
        "owning_intention": "intentions-not-beside-code/I-with-a-ticket.md",
        "linked_ideas": ["2026-01-01-cited-by-a-ticket"],
        "workflow_and_state": "code-seam@v2: THINKME -> [TICKETME] -> BUILDME -> PROVED",
    }))
    # one firing per lane shape: a swept (reviewed) one names an idea WITH the .json
    # suffix the way the 2026-08-09 firing did; a fresh berth says "none, because…"
    (firings / "logs" / "reviewed" / "intent" / "intent-1.json").write_text(json.dumps({
        "skill": "intent", "answers": {"from_idea": "2026-01-02-named-by-a-firing.json"}}))
    (firings / "berths" / "intent" / "intent-2.json").write_text(json.dumps({
        "skill": "intent", "answers": {"from_idea": "None, because it came from a chat"}}))
    return {"ideas_dir": ideas, "intentions_dir": intentions,
            "tickets_dir": tickets, "firings_root": firings}


def test_read_ideas_reports_only_the_open_one():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        f = _fixture_stages(Path(td))
        result = read_ideas(ideas_dir=f["ideas_dir"], tickets_dir=f["tickets_dir"],
                            firings_root=f["firings_root"])
        assert result["count"] == 1, result
        assert [i["id"] for i in result["items"]] == ["2026-01-04-still-open"]
        assert result["moved_on"] == 3


def test_moved_on_names_each_voice():
    import tempfile
    from cairn.tools.operator_inbox.inbox import moved_on
    with tempfile.TemporaryDirectory() as td:
        f = _fixture_stages(Path(td))
        gone = moved_on(["2026-01-01-cited-by-a-ticket", "2026-01-02-named-by-a-firing",
                         "2026-01-03-acted-on", "2026-01-04-still-open"],
                        tickets_dir=f["tickets_dir"], firings_root=f["firings_root"],
                        acted_on={"2026-01-03-acted-on"})
        assert gone == {
            "2026-01-01-cited-by-a-ticket": ["a ticket cites it"],
            "2026-01-02-named-by-a-firing": ["an /intent firing names it"],
            "2026-01-03-acted-on": ["its record carries acted_on"],
        }, gone


def test_read_intentions_reports_only_the_one_without_a_ticket():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        f = _fixture_stages(Path(td))
        result = read_intentions(intentions_dir=f["intentions_dir"],
                                 tickets_dir=f["tickets_dir"])
        assert result["count"] == 1, result
        assert result["items"] == ["I-no-ticket-yet"]
        assert result["moved_on"] == 1


def test_gather_all_threads_the_fixture_roots():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        f = _fixture_stages(Path(td))
        data = gather_all(**f)
        assert data["ideas"]["count"] == 1
        assert data["intentions"]["count"] == 1
        text = format_inbox(data)
        assert "IDEAS (1 open, not yet at intent; 3 moved on)" in text, text


def test_ideas_match_independent_read():
    """Live commons: the count equals an INDEPENDENT second read that shares no code
    with the reader — a fresh glob of firings, a fresh scan of ticket text."""
    from cairn.machines.skill_block.skill_block import berth_root
    result = read_ideas()
    if not IDEAS_DIR.exists():
        assert result["count"] == 0
        return
    firings_named = set()
    for p in berth_root().parent.glob("**/intent/*.json"):
        try:
            fi = json.loads(p.read_text()).get("answers", {}).get("from_idea")
        except Exception:
            continue
        if isinstance(fi, str) and fi and not fi.lower().startswith("none"):
            firings_named.add(fi.strip().removesuffix(".json"))
    ticket_text = "\n".join(p.read_text() for p in TICKETS_DIR.glob("*.json")
                            if not p.name.startswith("_"))
    open_stems = []
    for p in IDEAS_DIR.glob("*.json"):
        if p.stem.startswith("_"):
            continue
        rec = json.loads(p.read_text())
        if p.stem in firings_named or p.stem in ticket_text or rec.get("acted_on") is True:
            continue
        open_stems.append(p.stem)
    assert result["count"] == len(open_stems), (result["count"], sorted(open_stems))
    assert sorted(i["id"] for i in result["items"]) == sorted(open_stems)

    # the two probes beside the reader run over the same live commons and must agree
    # with it: the WATCHME(idea-past-idea) probe this ticket carries reads the open
    # ideas through the one reader and, with today pushed far ahead, calls every one
    # of them stale with the same two voices answered "no" this walk answered; and the
    # inbox-matches-live-state probe's independent reads (the review lane walked by
    # hand, questions discriminated by `resolved`, not by filename) match every
    # section the script prints. Both are read from disk, so a reverted or removed
    # probe reds here instead of reading hollow.
    from datetime import date
    from cairn.tools.base.probe import Probe
    from cairn.tools.operator_inbox.probes import an_open_idea_that_went_stale as stale_probe
    from cairn.tools.operator_inbox.probes import operator_inbox_matches_live_state as match_probe
    for mod in (stale_probe, match_probe):
        assert isinstance(mod.PROBE, Probe) and mod.PROBE.carry and mod.PROBE.enough, mod.__name__
    assert stale_probe._OWNING_TICKET == "3ed960cc402e"
    far = stale_probe.survey(today=date(2099, 1, 1))
    assert far["open"] == result["count"] and far["moved_on"] == result["moved_on"], far
    assert len(far["stale"]) == far["open"] and far["would_bite"] == bool(far["open"]), far
    assert sorted(s["stem"] for s in far["stale"]) == sorted(open_stems), far["stale"]
    for entry in far["stale"]:
        assert entry["an /intent firing names it"] is False, entry
        assert entry["a ticket cites it"] is False, entry
    checked = match_probe._check_all()
    assert checked["mismatches"] == [], checked["mismatches"]
    assert checked["current_counts"]["ideas"] == result["count"], checked["current_counts"]
    assert checked["current_counts"]["intentions"] == read_intentions()["count"], checked["current_counts"]


def test_intentions_match_independent_read():
    result = read_intentions()
    if not INTENTIONS_DIR.exists():
        assert result["count"] == 0
        return
    ticket_text = "\n".join(p.read_text() for p in TICKETS_DIR.glob("*.json")
                            if not p.name.startswith("_"))
    open_stems = sorted(p.stem for p in INTENTIONS_DIR.glob("I-*.md")
                        if p.stem not in ticket_text)
    assert result["items"] == open_stems


def test_the_dead_from_idea_rule_is_gone():
    """The rule that read 65 ideas as open matched ticket fields no ticket carries.
    It must not survive beside the new reader (Law 1: one reader)."""
    src = (Path(__file__).resolve().parents[1] / "inbox.py").read_text()
    assert "_acted_on_idea_ids" not in src
    assert 'get("provenance"' not in src


def test_inbox_and_dashboard_print_the_same_open_idea_and_intention_counts():
    """3ed960cc402e clause (5): the inbox and the codemother dashboard print the same
    open-idea count and the same open-intention count — one reader, two surfaces. Read
    over the live commons; the invariant is agreement, never a snapshot of the number."""
    from cairn.tools.base.script_argv import bash_script_argv
    import re
    import subprocess
    data = gather_all()
    inbox, summary = format_inbox(data), format_summary(data)
    # the dashboard as Akien types it — codemother's command, never her module (RULE 1)
    cairn = Path(__file__).resolve().parents[4] / "bin" / "cairn"
    r = subprocess.run([*bash_script_argv(cairn), "codemother", "show", "dashboard"], capture_output=True,
                       text=True, timeout=120)
    assert r.returncode == 0, f"cairn codemother show dashboard exited {r.returncode}: {r.stderr[-400:]}"
    dash = r.stdout

    def one(pattern, text, where):
        hits = re.findall(pattern, text, re.M)
        assert len(hits) == 1, f"{where}: expected one match for {pattern!r}, got {hits}"
        return int(hits[0])

    inbox_ideas = one(r"^-- IDEAS \((\d+) open, not yet at intent; \d+ moved on\)", inbox, "inbox")
    inbox_intents = one(r"^-- INTENTIONS \((\d+) open, no ticket yet; \d+ moved on\)", inbox, "inbox")
    dash_ideas = one(r"^  IDEAS: (\d+) open \(not yet at intent; \d+ moved on\)", dash, "dashboard")
    dash_intents = one(r"^  INTENTIONS: (\d+) open \(no ticket yet; \d+ moved on\)", dash, "dashboard")
    assert inbox_ideas == dash_ideas == data["ideas"]["count"], (inbox_ideas, dash_ideas)
    assert inbox_intents == dash_intents == data["intentions"]["count"], (inbox_intents, dash_intents)
    assert f"{data['intentions']['count']} open intention(s)" in summary, summary
    assert f"{data['ideas']['count']} open idea(s)" in summary, summary
    # the ruled section order carries intentions between tickets and ideas, and the
    # rendered inbox honours it — before this tooth the section was ruled and never printed
    assert 0 < inbox.find("  TICKETS (") < inbox.find("-- INTENTIONS (") < inbox.find("-- IDEAS ("), inbox


def test_format_produces_output():
    data = gather_all()
    output = format_inbox(data)
    assert "OPERATOR INBOX" in output
    assert "ARTIFACT" in output or "artifact" in output.lower() or "review" in output.lower()
    assert "TROUBLES" in output or "troubles" in output.lower()
    assert len(output) > 100


def test_section_order_is_ruled():
    """Troubles moved below the operator's sections 2026-09-15 (ticket fb988505c5cb,
    Akien: "that leaves me ideas and intentions only") — a live trouble is CC's
    deterministic red, rendered so he can see it, after everything that is his.
    The tester's notices joined his sections after the questions 2026-10-04 (ticket
    81c41e528d6f, Akien's answer to open-ed0a56ce6357: an unvouched green completes "AND
    notify me") — above the troubles, because the notice is his to see."""
    assert SECTION_ORDER == [
        "email", "adjudications", "lap", "questions", "notices", "design",
        "troubles", "tickets", "intentions", "ideas",
    ]


def test_troubles_render_under_a_cc_owned_lane_after_the_operators_sections():
    """The lane says who owns it, sits after the review lane and the questions, and the
    live count still rides the summary line at the top (Law 7 loudness kept)."""
    data = gather_all()
    live = [{"id": "trouble-zzzz", "standing": "OPEN", "why": "WHYMARKERZZZZ"}]
    data = dict(data, troubles={"live": live, "live_count": 1, "total_count": 1},
                adjudications={"findings": [{"berth_id": "abc", "skill": "intent",
                                             "title": "t", "when": "", "bullets": []}],
                               "count": 1})
    out = format_inbox(data)
    i_sum = out.find("1 live trouble(s)")
    i_lane = out.find("LIVE TROUBLES (1) — CC owns these")
    i_rev = out.find("ARTIFACTS AWAITING REVIEW")
    i_why = out.find("WHYMARKERZZZZ")
    assert -1 < i_sum < i_rev < i_lane < i_why, (i_sum, i_rev, i_lane, i_why)
    assert "TROUBLES NEEDING OPERATOR ATTENTION" not in out
    zero = format_inbox(dict(data, troubles={"live": [], "live_count": 0, "total_count": 3}))
    assert "TROUBLES: 0 live (3 exist, all CLEARED)" in zero


def test_no_akien_in_headers():
    """The live inbox, judged by the one structural-line reader (0162736f42ed). Measured
    2026-11-11: this tooth stripped each line before testing for '--', so a relayed diff's
    indented '--- a/tickets/...akien...' read as a header and redded (ticket 5e1b0c7d2a94)."""
    reds = _operator_word_reds(format_inbox(gather_all()))
    assert reds == [], f"Header uses 'Akien' instead of 'Operator': {reds}"


def test_adjudication_shows_berth_and_skill():
    finding_a = {
        'berth_id': 'aabbccddee00',
        'skill': 'idea',
        'when': '2026-08-27T12:00:00',
        'bullets': [{'text': 'a note', 'stratum': 'code'}],
    }
    finding_b = {
        'berth_id': 'ff0011223344',
        'skill': 'sorted',
        'when': '2026-08-27T13:00:00',
        'bullets': [{'text': 'sorted note', 'stratum': 'code'}],
    }
    data = gather_all()
    data['adjudications'] = {'findings': [finding_a, finding_b], 'count': 2}
    output = format_inbox(data)
    assert 'aabbccddee00' in output
    assert 'ff0011223344' in output
    assert '[idea]' in output
    assert '[sorted]' in output


def _operator_word_reds(output: str) -> list[str]:
    """Every structural line of a rendered inbox that says 'Akien' where it should say 'Operator'.

    A structural line is the inbox's own (0162736f42ed): it starts, as rendered, with -- or ==, or it is
    unindented and names INBOX. A relayed line — a notice, a trouble's why, a diff — renders indented, and
    may name /home/akien without the inbox saying 'Akien'."""
    reds = []
    for line in output.split("\n"):
        upper = line.upper()
        structural = (line.startswith("--") or line.startswith("==")
                      or (not line[:1].isspace() and "INBOX" in upper))
        if structural and "AKIEN" in upper:
            reds.append(line)
    return reds


def test_format_uses_operator_not_akien():
    reds = _operator_word_reds(format_inbox(gather_all()))
    assert not reds, f"Structural line uses 'Akien' instead of 'Operator': {reds[0]}"


def test_an_indented_relayed_line_naming_an_inbox_path_passes_the_operator_word_check():
    """0162736f42ed (1): a trouble the inbox only relays may name a path under /home/akien —
    measured 2026-10-11, such a line red this proof and the red fed itself through its own seal."""
    path = "/home/akien/dev/src/cairn/cairn/tools/operator_inbox/proofs/test_operator_inbox.py"
    # 8bd8b0f0b92e: the inbox renders a trouble's why as why[:100] (inbox.py), so the fixture's
    # path must end inside that window. The old why ("the verdict standing at {path} changed",
    # 114 chars, path ending at 106) rendered its path only when a LIVE trouble happened to.
    why = f"verdict at {path}"
    assert len(why) <= 100, f"the fixture why is {len(why)} chars, past the inbox's 100-char window"
    live = [{"id": "testing-relayed-path", "standing": "OPEN", "why": why}]
    out = format_inbox(dict(gather_all(), troubles={"live": live, "live_count": 1, "total_count": 1}))
    assert "testing-relayed-path" in out, "the fixture trouble's id line did not render"
    assert path in out, "the fixture trouble did not render"
    assert _operator_word_reds(out) == [], _operator_word_reds(out)


def test_an_unindented_akien_inbox_header_still_fails_the_operator_word_check():
    """0162736f42ed (2): the inbox's own structure still may not say 'Akien'."""
    assert _operator_word_reds("AKIEN INBOX\n  body") == ["AKIEN INBOX"]
    assert _operator_word_reds("-- AKIEN'S QUEUE --") == ["-- AKIEN'S QUEUE --"]


def test_format_summary_carries_ticket_breakdown():
    data = gather_all()
    summary = format_summary(data)
    assert "ticket" in summary.lower()
    if data["tickets"]["total_not_done"]:
        assert "BUILDME" in summary or "TICKETME" in summary or "PROVEME" in summary


def test_show_artifact_unknown_id():
    result = show_artifact("zzz_nonexistent_prefix")
    assert "no pending artifact" in result


def test_show_artifact_known_prefix():
    result = read_adjudications()
    if result["count"] > 0:
        bid = result["findings"][0]["berth_id"]
        output = show_artifact(bid[:6])
        assert "ARTIFACT" in output
        assert bid[:12] in output


def test_read_lap_empty():
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        result = read_lap(adjudications_dir=Path(td))
        assert result["count"] == 0
        assert result["items"] == []


def test_read_lap_surfaces_unresolved():
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "open.json").write_text(json.dumps({
            "id": "test-open", "whose": "akien", "what": "decide this"}))
        (d / "closed.json").write_text(json.dumps({
            "id": "test-closed", "whose": "akien", "what": "done",
            "resolved": {"at": "2026-01-01"}}))
        result = read_lap(adjudications_dir=d)
        assert result["count"] == 1
        assert result["items"][0]["id"] == "test-open"


def test_gather_all_includes_lap():
    data = gather_all()
    assert "lap" in data
    assert "count" in data["lap"]


def test_the_lane_probe_is_armed_and_measures_a_scratch_world():
    """Ticket fb988505c5cb (2026-09-15), falsifier clause (5) + WRONG INTENT: the WATCHME
    probe the_lane_holds_only_his_decisions is armed (module-level PROBE with callable
    trigger/carry/enough) and, handed a scratch world through its pulse context, reads
    the lane as pending_reviews does — a berth named by a [PROVED] ticket drained, one
    named by a [BUILDME] ticket kept, zero terminal-ticket berths left in the lane — and
    reads a LACK the moment a question bound to the ticket is raised by Akien rather than
    by the cc caller class. No read touches the live commons: every root is scratch."""
    from cairn.tools.scratch.scratch import scratch_dir
    from cairn.tools.operator_inbox.probes import the_lane_holds_only_his_decisions as probe_mod

    probe = probe_mod.PROBE
    assert callable(probe.trigger) and callable(probe.carry) and callable(probe.enough)
    # the receiver is CodeMother's WATCHME gate (codemother machines/watchme/watch) since e4138780377a (835b5736bf2b child)
    assert probe.to == "codemother" and probe.verb == "machines/watchme/watch"

    root = scratch_dir("lane-probe-proof-")
    berths, tickets, ideas, questions = (root / "berths", root / "tickets",
                                         root / "ideas", root / "questions")
    for d in (berths / "intent", berths / "sorted", tickets, ideas, questions):
        d.mkdir(parents=True)
    reviewed = root / "reviewed.jsonl"
    reviewed.write_text("")

    def berth(skill, fid):
        p = berths / skill / f"{skill}-20260915T000000-{fid}.json"
        p.write_text(json.dumps({"skill": skill, "finding_id": fid, "title": fid,
                                 "when": "2026-09-15T00:00:00", "exit": "routed_forward",
                                 "bullets": [], "answers": {}}))
        return p

    proved = berth("intent", "proved-intent")
    kept = berth("sorted", "buildme-sorted")
    (tickets / "aaaaaaaaaaaa-scratch.json").write_text(json.dumps({
        "id": "aaaaaaaaaaaa", "intent_berth": str(proved),
        "sorted_berth": "none, because scratch",
        "workflow_and_state": "code-seam@v2: THINKME -> TICKETME -> BUILDME -> PROVEME -> [PROVED]"}))
    (tickets / "bbbbbbbbbbbb-scratch.json").write_text(json.dumps({
        "id": "bbbbbbbbbbbb", "intent_berth": "none, because scratch",
        "sorted_berth": str(kept),
        "workflow_and_state": "code-seam@v2: THINKME -> TICKETME -> [BUILDME:waiting] -> PROVEME -> PROVED"}))

    ctx = {"root": str(berths), "reviewed_path": str(reviewed), "tickets": str(tickets),
           "ideas": str(ideas), "questions": str(questions)}
    m = probe_mod._measure(dict(ctx))
    assert m["census"] == 2 and m["lane"] == 1 and m["drained"] == 1, m
    assert m["terminal_in_lane"] == [] and m["re_raised"] == [] and m["clean"], m
    assert probe_mod._trigger(None, dict(ctx)) is False
    carried = probe_mod._carry(dict(ctx))
    assert "zero terminal in lane" in carried["finding"], carried

    # a cc-raised question on the ticket is CC's own work, not a re-raise
    (questions / "open-000000000001.json").write_text(json.dumps({
        "id": "open-000000000001", "ticket": "fb988505c5cb",
        "raised_by": "cc (superclaude-1.scope)", "question": "any terminal?", "resolved": True}))
    assert probe_mod._measure(dict(ctx))["clean"]

    # a question HE raised on the ticket is the WRONG-INTENT clause: a lack, named
    (questions / "open-000000000002.json").write_text(json.dumps({
        "id": "open-000000000002", "ticket": "fb988505c5cb",
        "raised_by": "Akien, in chat", "question": "why did the sorted for X vanish?"}))
    m2 = probe_mod._measure(dict(ctx))
    assert not m2["clean"] and [q["id"] for q in m2["re_raised"]] == ["open-000000000002"], m2
    assert "re-raised" in probe_mod._carry(dict(ctx))["finding"]

def test_format_ticket_v2_one_screen():
    """d421051bc1f7 D7/D20: a ticket-v2 renders its decisions as a numbered list, its
    intention and berths as addresses, on one screen (<= 60 lines at width 76)."""
    from cairn.tools.operator_inbox.inbox import _format_ticket, ticket_version

    doc = {
        "id": "f" * 12, "title": "a v2 fixture", "node_class": "code-seam",
        "workflow_and_state": "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME",
        "schema_version": "ticket-v2", "owning_intention": "cairn/tools/operator_inbox/intention+why.json",
        "decisions": [{"n": n, "text": f"decision {n} is one line", "by": "CC at cast 2026-11-13"}
                      for n in range(1, 13)],
        "intent_berth": "/fixture/intent.json", "sorted_berth": "/fixture/sorted.json",
        "questions": "none, because fixture", "measurements_since_cast": [],
        "intention": "PROSE THE V2 LAYOUT MUST NOT PRINT", "why": "PROSE", "how": "PROSE",
    }
    assert ticket_version(doc) == "v2" and ticket_version({"schema_version": "ticket-v1"}) == "v1"
    out = _format_ticket(doc, Path("/fixture"))
    assert "DECISIONS:" in out and "BERTHS:" in out and "INTENTION:" in out, out
    entries = [ln for ln in out.splitlines() if ln[:2] == "  " and ln.strip()[:1].isdigit()]
    assert len(entries) == 12, entries
    # no line carries a ' [<by>]' marker (ticket 8f3d61c0ae47): the entry is '<n>. <text>'
    assert all(not ln.strip().endswith("]") and ln.strip().split(". ", 1)[0].isdigit() for ln in entries), entries
    assert "intent_berth: /fixture/intent.json" in out and "chart_claim: none" in out, out
    assert "PROSE" not in out, "a v2 ticket prints no prose field"
    assert len(out.splitlines()) <= 60, len(out.splitlines())


def test_format_ticket_v1_byte_identical():
    """d421051bc1f7 D20: a ticket with no decisions renders byte for byte as it did before
    the v2 branch — the baseline was captured from the unedited renderer, never regenerated."""
    from cairn.tools.operator_inbox.inbox import _format_ticket

    fx = Path(__file__).parent / "fixtures"
    doc = json.loads((fx / "v1_ticket.json").read_text(encoding="utf-8"))
    doc.setdefault("measurements_since_cast", [])  # log-bound field; a bare path has no log
    got = _format_ticket(doc, Path("/fixture")).replace("\\fixture", "/fixture")
    want = (fx / "v1_render_baseline.txt").read_text(encoding="utf-8").replace("\\fixture", "/fixture")
    assert got == want, "the v1 render drifted from its baseline"


def test_it_declares_every_file_it_reads_as_text():
    """Ticket d6f0b65925e7 clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal. Read through the one shared reader,
    cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket d6f0b65925e7 clause 2: every file this proof declares it reads lies in its own component,
    cairn/tools/operator_inbox/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("cairn/tools/operator_inbox/")]
    assert outside == [], f"declared reads outside cairn/tools/operator_inbox/: {outside}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
