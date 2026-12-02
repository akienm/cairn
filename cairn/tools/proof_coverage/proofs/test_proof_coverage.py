"""Teeth for proof_coverage — the join that stops a ticket naming any green proof.

Charter: cairn/tools/proof_coverage/intention+why.json
Ticket:  CairnCommons/tickets/feeb4c786b14-proof-coverage-is-declared-and-a-proveme-ticket-without-it-reads-red.json

Run: python3 cairn/tools/proof_coverage/proofs/test_proof_coverage.py

THIS FILE DECLARES ITS OWN COVERAGE, which is the smallest honest test of the feature:
if the mechanism could not be pointed at the ticket that built it, it would be a mechanism
for other people's tickets. The PROVES block below is read by the same AST reader the
sieve uses over every other proof in the corpus.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT))

from cairn.tools import proof_coverage as pc  # noqa: E402

# Two teeth read the live corpus, so the run grows with it (one since a6410c9364dc). Measured 2026-11-19 on akiendelllinux:
# runs of 174 s and 166 s, a sealed hollow of 270 s; the 120 s default timed it out in a walk's
# hollow and again in its seal step (ticket c0af67679fed).
PROOF_TIMEOUT_S = 900
_MEASURED_HOLLOW_S = 270


# ── The tester's run verb, asked of a bus on THIS box (ticket ae0d88a55edb) ──────────────
# MEASURED 2026-11-13 on akienasus: the session's CAIRN_BUS_HOME names akiendelllinux, so
# reach("tester") asked the Dell's tester, which refused this box's tmp path and the tooth
# died on KeyError 'record'. The ask runs in a child under a scratch HOME (scratch.home_env
# drops every CAIRN_BUS_*), whose reach lazy-inits a throwaway bus there. One HOME per proof
# process, its bus shut down at exit. d66f2e18fc5c's helper, proof_coverage's own copy.
_ASK_HOME = None


def _shutdown_ask_bus(home) -> None:
    from cairn.tools.bus_client.remote import RemoteBus
    try:
        RemoteBus(Path(home) / ".cairn/devices/cairn/machines/bus/0").shutdown()
    except OSError:
        pass


def _ask_run_on_this_box(path: str, *, sender: str, caller: str, why: str,
                         home=None) -> dict:
    """The run verb's reply, asked from a child whose bus is this box's own. ``home`` names
    the scratch HOME to ask under (its bus is then the caller's to shut down); without it,
    the one per-process HOME, shut down at exit."""
    global _ASK_HOME
    import atexit
    import subprocess as _sp
    from cairn.tools.scratch.scratch import home_env, scratch_dir
    if home is None:
        if _ASK_HOME is None:
            _ASK_HOME = scratch_dir("testing-ae0d88a55edb-")
            atexit.register(_shutdown_ask_bus, _ASK_HOME)   # LIFO: runs before the scratch sweep
        home = _ASK_HOME
    done = _sp.run([sys.executable, str(Path(__file__).resolve()), "--ask-run",
                    json.dumps({"path": path, "sender": sender, "caller": caller, "why": why})],
                   env=home_env(home, PYTHONPATH=str(REPO_ROOT)),
                   capture_output=True, text=True, timeout=240, cwd=str(REPO_ROOT))
    assert done.returncode == 0, (
        f"the scratch-HOME ask exited {done.returncode}: {done.stderr[-1500:]}")
    return json.loads(done.stdout.strip().splitlines()[-1])


def _ask_run_child(spec: str) -> int:
    """The child half of ``_ask_run_on_this_box``: one ask, its reply on the last stdout line."""
    from cairn.tools.bus_client.bus_client import reach
    a = json.loads(spec)
    reply = reach("tester").request(
        sender=a["sender"], to="tester", verb="run", why=a["why"],
        body={"path": a["path"], "caller": a["caller"]}, timeout=180)
    print(json.dumps(reply))
    return 0


if sys.argv[1:2] == ["--ask-run"]:
    raise SystemExit(_ask_run_child(sys.argv[2]))

PROVES = {
    "c0af67679fed": {
        "1": "test_this_proof_declares_a_budget_over_its_measured_run",
    },
    "feeb4c786b14": {
        "1": "test_a_sealed_run_records_every_tooth_it_printed_not_just_the_tail",
        "2": "test_an_undeclared_clause_is_named_by_its_number",
        "3": "test_a_fully_covered_ticket_produces_no_finding",
        "4": "test_a_fixture_corpus_names_or_clears_every_ticket_in_proven_space",
        "5": "test_a_concept_piece_with_no_review_record_reds",
    },
    # ticket c5b6b128a376 (2026-09-14): the binding sieve RIDES THIS LIST — clause (4)'s
    # "the lack rides lacks()" has its red half in test_call_time_binding.py and its green
    # half here: a covered ticket the sieve has nothing to say about is still no finding.
    "c5b6b128a376": {
        "4": "test_the_binding_sieve_rides_lacks_and_is_silent_where_the_build_added_nothing",
    },
    # ticket ae0d88a55edb (2026-11-13): the forty-teeth ask goes to a tester on this box.
    "ae0d88a55edb": {
        "1": "test_a_sealed_run_records_every_tooth_it_printed_not_just_the_tail",
        "2": "test_the_scratch_bus_goes_with_its_home",
    },
    # ticket a6410c9364dc (2026-12-01): the corpus tooth reads a fixture corpus, never the live
    # one — a proof validates its own contract and never re-tests a neighbour (Akien, 12-01).
    "a6410c9364dc": {
        "1": "test_the_corpus_tooth_asks_no_bus_and_reads_no_house_commons",
        "2": "test_a_fixture_corpus_names_or_clears_every_ticket_in_proven_space",
        "3": "test_a_lacks_that_clears_everything_reds_the_partition",
    },
    # ticket 8e2018855b31 (2026-11-14): a green proof's printed DATA row is not a tooth.
    "8e2018855b31": {
        "1": "test_a_printed_path_row_mints_no_tooth_either_color",
        "2": "test_NO_GREEN_SEAL_IN_THE_CORPUS_PARSES_TO_A_RED_TOOTH",
        "3": "test_prose_label_teeth_still_read_and_a_real_red_still_reds",
    },
}

TICKET = "feeb4c786b14"


# ── fixtures ─────────────────────────────────────────────────────────────────────────

def _roots(tmp: Path) -> dict:
    """The world a fixture ticket's CROSSINGS are derived from.

    Since the crossings stopped being an array on the ticket, a fixture ticket dict carries
    no evidence of its own — the derivation reads journals off disk. Handing ``lacks`` only
    ``repo_root`` would point the proof-reads at the fixture and the crossing-reads at the
    live corpus, where ``fixture01`` has never crossed anything.
    """
    return {"repo": tmp, "commons": tmp / "CairnCommons", "instance": tmp / ".cairn"}


def _journal(tmp: Path, entries: list[dict], *, at: str = "cairn/fixture/history.json") -> Path:
    """A history.json in the fixture world — the shape ``emit`` writes and the ONLY shape
    the crossings derivation reads. Writing the crossing here rather than onto the ticket
    is the point of the migration: a gate reads what physics wrote."""
    path = tmp / at
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"entries": entries}, indent=2), encoding="utf-8")
    return path


def _ticket(tmp: Path, clauses_text: str, *, proven_by: str | None,
            node_class: str = "code-seam", cursor: str = "PROVEME",
            crossings: list | None = None) -> dict:
    """A fixture ticket, plus the JOURNAL its crossing lives in.

    ``crossings`` is still the parameter a tooth varies — an empty list means "this ticket
    has journalled nothing", which is how the ``crossing_record_absent`` split is exercised
    — but the entries land in a history.json under ``tmp`` rather than on the returned dict.
    The ticket itself carries no crossings key at all, because no ticket in the corpus does.
    """
    wf = ("code-seam@v2: THINKME -> TICKETME -> BUILDME -> "
          f"[{cursor}:waiting] -> PROVED")
    if crossings is None:
        crossings = [{"to": "BUILDME", "direction": "forward", "actor": "CC",
                      **({"proven_by": proven_by} if proven_by else {})}]
    entries = []
    for i, one in enumerate(crossings):
        entry = {"ticket": "fixture01", "at": f"2026-09-07T10:0{i}:00",
                 "direction": "forward", "actor": "CC"}
        entry.update(one)
        entries.append(entry)
    _journal(tmp, entries)
    return {"id": "fixture01", "node_class": node_class, "workflow_and_state": wf,
            "falsifier": {"proves_green": "the fixture is green",
                          "proves_red": clauses_text}}


def _component(tmp: Path, *, proof_body: str, name: str = "widget") -> Path:
    """A component dir with proofs/ and validations/ — the shape a seal is derived from."""
    comp = tmp / name
    (comp / "proofs").mkdir(parents=True)
    (comp / "validations").mkdir(parents=True)
    proof = comp / "proofs" / "test_widget.py"
    proof.write_text(proof_body, encoding="utf-8")
    return proof


def _seal(proof: Path, *, teeth_green: list[str], fingerprint: str | None = None) -> None:
    from cairn.tools.base.validation import source_fingerprint
    fp = fingerprint if fingerprint is not None else source_fingerprint(str(proof))
    record = {"claim": f"proof {proof.name} passes", "date": "2026-09-07T00:00:00Z",
              "method": "ran the proof as a subprocess", "verdict": "green",
              "evidence": {"returncode": 0, "source_fingerprint": fp,
                           "teeth_green": teeth_green, "teeth_red": []},
              "falsifier": "re-run reds", "horizon": "until the code changes"}
    (proof.parent.parent / "validations" / (proof.stem + ".json")).write_text(
        json.dumps([record], indent=2), encoding="utf-8")


# ── clause (1) ───────────────────────────────────────────────────────────────────────

def test_a_sealed_run_records_every_tooth_it_printed_not_just_the_tail():
    """FORTY TEETH, AND ALL FORTY IN THE SEAL — the tail must not bound the reading.

    ``evidence.stdout_tail`` is twenty lines by design. If teeth_green were read from the
    tail, a forty-tooth proof would seal twenty and the other twenty would read as
    unproved — a red for the wrong reason, which is worse than no reading at all because
    the fix it suggests (write a tooth that already exists) never converges. Forty is
    chosen to be exactly twice the tail so the failure would be unmistakable rather than
    marginal.

    This runs the REAL tester through the REAL door, not a parser over a canned string:
    the claim is about what the tester records, and a canned string would prove only that
    the parser works on strings I wrote.
    """
    # The tester's interface is the bus (RULE 1), asked of a bus on this box (ae0d88a55edb):
    # the fixture path names this box's disk, so a far tester could not read it.
    proof = _forty_teeth_fixture()
    reply = _ask_run_on_this_box(str(proof), sender="proof_coverage",
                                 caller="test_proof_coverage", why="the forty-teeth record")
    record = (reply.get("body") or {}).get("record")
    assert isinstance(record, dict), f"the tester returned no record: {reply!r}"

    assert record["verdict"] == "green", record
    green = record["evidence"]["teeth_green"]
    assert len(green) == 40, f"the seal recorded {len(green)} of 40 teeth — the tail bounded it"
    assert green[0] == "test_tooth_00" and green[-1] == "test_tooth_39", green[:3] + green[-3:]
    # And the tail really is shorter, so the tooth above is not vacuously true.
    assert len(record["evidence"]["stdout_tail"].splitlines()) <= 20


def _forty_teeth_fixture() -> Path:
    """Forty green teeth in a scratch dir the child (and the tester it asks) can read."""
    from cairn.tools.scratch.scratch import scratch_dir
    proof = Path(scratch_dir("testing-ae0d88a55edb-forty-")) / "test_forty.py"
    proof.write_text(
        "\n".join([f'print("  ok   test_tooth_{i:02d}")' for i in range(40)])
        + "\nraise SystemExit(0)\n", encoding="utf-8")
    return proof


def test_the_scratch_bus_goes_with_its_home():
    """ae0d88a55edb clause 2: the bus a scratch-HOME ask lazy-inits answers no longer once it
    is shut down, which is what the exit hook does to the per-process one."""
    from cairn.tools.bus_client.remote import _answers
    from cairn.tools.scratch.scratch import scratch_dir
    home = scratch_dir("testing-ae0d-")
    bus = Path(home) / ".cairn/devices/cairn/machines/bus/0"
    reply = _ask_run_on_this_box(str(_forty_teeth_fixture()), sender="proof_coverage",
                                 caller="test_proof_coverage", why="the bus tooth asks once",
                                 home=home)
    assert isinstance((reply.get("body") or {}).get("record"), dict), (
        f"the ask returned no record, so no scratch bus was measured: {reply!r}")
    assert bus.is_dir(), f"the ask lazy-inited no bus under its scratch HOME at {bus}"
    _shutdown_ask_bus(home)
    assert _answers(bus) is None, f"the scratch bus at {bus} still answers after shutdown"


def test_a_red_tooth_is_never_recorded_green():
    """The safe direction. A name printed on a red-marked line is red even if the same
    name also appears green — a proof that reports one tooth twice with two verdicts has
    not proved it, and resolving that toward green is the only direction a hollow build
    ever needs."""
    printed = pc.teeth_printed(
        "  ok   test_flappy\n  FAIL test_flappy: boom\n  ok   test_solid\n")
    assert printed["green"] == ["test_solid"], printed
    assert printed["red"] == ["test_flappy"], printed


def test_every_printing_style_in_the_corpus_is_read():
    """Five markers, measured 2026-09-07 across 189 proof files: ok, PASS, GREEN, green,
    and pytest's trailing PASSED. The extractor keys on a marker word beside a test_-shaped
    name rather than on the five styles, because a hand roster of styles beside the corpus
    it lists is the same shape that let two teeth go unrun while test_trouble.py printed
    '16/16 green'."""
    printed = pc.teeth_printed(
        "  ok   test_a\n  PASS  test_b\n  GREEN  test_c\n  green  test_d\n"
        "x/y.py::test_e PASSED\nx/y.py::test_f FAILED\n")
    assert printed["green"] == ["test_a", "test_b", "test_c", "test_d", "test_e"], printed
    assert printed["red"] == ["test_f"], printed


def test_a_marker_word_in_prose_does_not_mint_a_tooth():
    """WRONG-INTENT TOOTH. If any line containing 'ok' or 'green' produced a tooth, the
    summary lines every proof prints ('all teeth green', '13 passed in 0.18s') would seal
    teeth nobody wrote — and coverage would go green on names that do not exist."""
    printed = pc.teeth_printed(
        "green - the widget holds under load\n"
        "\n6/6 green\n13 passed in 0.18s\nok, moving on\n")
    assert printed["green"] == [], printed
    assert printed["red"] == [], printed


# ── clause (2) ───────────────────────────────────────────────────────────────────────

def test_an_undeclared_clause_is_named_by_its_number():
    """THE LACK IS A CLAUSE, NOT A TICKET. A two-clause falsifier whose proof declares only
    clause (1) reds naming clause (2) — because 'this ticket is not covered' tells a builder
    nothing he can act on, and a report he cannot act on is one he learns to skip."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proof = _component(tmp, proof_body=(
            'PROVES = {"fixture01": {"1": "test_first_half"}}\n'
            'print("  ok   test_first_half")\n'))
        _seal(proof, teeth_green=["test_first_half"])
        ticket = _ticket(tmp, "DONE when (1) the first half holds and (2) the second half holds.",
                         proven_by=str(proof))

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    kinds = {f["kind"] for f in found}
    assert kinds == {"clause_declared"}, found
    assert len(found) == 1, found
    assert found[0]["values"]["clause"] == "2", found[0]
    assert "(2)" in found[0]["why"], found[0]["why"]


def test_a_declared_tooth_that_never_ran_green_is_named():
    """Declaring is not proving. A clause may name a tooth that the seal never recorded
    green — the tooth was renamed, or deleted, or never written — and a check that stopped
    at 'a tooth is declared' would pass exactly that."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proof = _component(tmp, proof_body=(
            'PROVES = {"fixture01": {"1": "test_renamed_yesterday"}}\n'
            'print("  ok   test_the_new_name")\n'))
        _seal(proof, teeth_green=["test_the_new_name"])
        ticket = _ticket(tmp, "DONE when the widget holds.", proven_by=str(proof))
        # a falsifier with no (N) markers is one clause, keyed WHOLE
        ticket["falsifier"]["proves_red"] = "DONE when (1) the widget holds."

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert [f["kind"] for f in found] == ["declared_tooth_green"], found
    assert found[0]["values"]["tooth"] == "test_renamed_yesterday", found[0]


def test_a_proof_that_declares_nothing_for_this_ticket_is_named():
    """The measured defect, in miniature: three PROVEME tickets named test_trouble_panel.py,
    a green-sealed proof containing no tooth about any of them."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proof = _component(tmp, proof_body=(
            'PROVES = {"someone_elses_ticket": {"1": "test_unrelated"}}\n'
            'print("  ok   test_unrelated")\n'))
        _seal(proof, teeth_green=["test_unrelated"])
        ticket = _ticket(tmp, "DONE when (1) the widget holds.", proven_by=str(proof))

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert "proof_declares_the_ticket" in {f["kind"] for f in found}, found


def test_a_flat_falsifier_is_one_clause_and_still_needs_a_tooth():
    """A falsifier with no (N) markers is not exempt — it is ONE clause named 'all'. An
    exemption here would make 'write the falsifier as a paragraph' the way past the gate."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proof = _component(tmp, proof_body='print("  ok   test_something")\n')
        _seal(proof, teeth_green=["test_something"])
        ticket = _ticket(tmp, "DONE when the widget holds under load.", proven_by=str(proof))

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert pc.clauses(ticket) == [pc.WHOLE]
    assert "clause_declared" in {f["kind"] for f in found}, found


def test_wrong_intent_clauses_are_not_demanded_as_teeth():
    """Everything after WRONG INTENT describes what would make the ticket the wrong thing
    to have built — a disposition, not a condition a tooth can go green on. Demanding a
    tooth for 'this was a bad idea' would make every well-written falsifier redder than a
    lazy one, which is the incentive exactly backwards."""
    with tempfile.TemporaryDirectory() as tmp:
        ticket = _ticket(
            Path(tmp),
            "DONE when (1) the widget holds. WRONG INTENT if (2) nobody ever uses the widget.",
            proven_by=None)
    assert pc.clauses(ticket) == ["1"], pc.clauses(ticket)


def test_a_lettered_falsifier_enumerates_its_clauses_and_prose_letters_do_not():
    """THE SIEVE READ DIGITS ONLY, so a falsifier that enumerated with LETTERS collapsed to
    one clause named 'all' — and one tooth anywhere in the proof discharged the whole thing.
    Measured 2026-09-10 over all 272 tickets: 107 mark clauses with digits, 146 mark nothing,
    15 mark with letters ONLY, and 4 carry both. The 15 were each reading as a single clause.

    A bare letter regex is the WRONG fix and this tooth pins why. Five of those tickets
    parenthesise a letter as PROSE — 'clause (c)', 'half (b)', 'edge (b) ... edge (e)',
    'before (d)' — pointing back at an enumeration written somewhere else. A naive reader
    mints phantom clauses on all five and demands teeth for conditions nobody wrote.

    So the reader asks whether the letters form an ENUMERATION: two or more, starting at
    'a', consecutive. That predicate accepts every genuine lettered falsifier in the corpus
    and rejects all five prose cases. Digits win outright where both appear, because a
    ticket that numbered its clauses has already said how it enumerates."""
    def _clauses(text: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            return pc.clauses(_ticket(Path(tmp), text, proven_by=None))

    # (i) a real lettered enumeration is four clauses, not one
    assert _clauses(
        "DONE when (a) the reader calls the derivation, (b) no ticket carries a stored "
        "copy, (c) a missing berth raises the named lack, and (d) the derived berth "
        "equals a stored one.") == ["a", "b", "c", "d"]

    # (ii) the four measured prose shapes stay ONE clause — no phantom teeth demanded
    for prose in (
        "DONE when the migration satisfies clause (c) of the ruling it implements.",
        "DONE when the second half (b) of the falsifier is instrumented.",
        "DONE when edge (b) and edge (e) of the graph are both walked.",
        "DONE when the gate fires before (d) rather than after it.",
    ):
        assert _clauses(prose) == [pc.WHOLE], prose

    # (iii) a lone letter is not an enumeration
    assert _clauses("DONE when option (a) is the one that ships.") == [pc.WHOLE]

    # (iv) a gapped run is not an enumeration either — it is prose citing two labels
    assert _clauses("DONE when (a) holds and (c) holds.") == [pc.WHOLE]

    # (v) digits win outright when a ticket marks both ways
    assert _clauses(
        "DONE when (1) the door refuses, per clause (a), and (2) the sieve reds.") == ["1", "2"]

    # (vi) WRONG INTENT still splits off first, letters or not
    assert _clauses(
        "DONE when (a) the widget holds and (b) the gate fires. "
        "WRONG INTENT if (c) nobody ever uses it.") == ["a", "b"]


# ── clause (3) ───────────────────────────────────────────────────────────────────────

def test_a_fully_covered_ticket_produces_no_finding():
    """THE GREEN HALF, and it is the half that makes the rest falsifiable. A check that only
    ever reds is not a measurement of anything — it is a constant. Every clause declared,
    every declared tooth green in the seal, fingerprint matching the tree: no finding."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proof = _component(tmp, proof_body=(
            'PROVES = {"fixture01": {"1": "test_first", "2": "test_second"}}\n'
            'print("  ok   test_first")\nprint("  ok   test_second")\n'))
        _seal(proof, teeth_green=["test_first", "test_second"])
        ticket = _ticket(tmp, "DONE when (1) the first holds and (2) the second holds.",
                         proven_by=str(proof))

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert found == [], found


def test_the_binding_sieve_rides_lacks_and_is_silent_where_the_build_added_nothing():
    """Since 2026-09-14 ``lacks()`` extends its list with ``proof_binds_its_subject_at_call_time``.
    A world with no berth, no crossing to diff against and no ``.git`` is a world the sieve can
    say nothing about — and saying nothing is ``[]`` on the same list, never a lack of its own
    kind and never a crash of the join. The red half (a proof that binds an added file at
    module level IS named, by line) lives in test_call_time_binding.py over a git-backed world."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proof = _component(tmp, proof_body=(
            'PROVES = {"fixture01": {"1": "test_first"}}\n'
            'from fixture.subject import thing  # module level, and the sieve cannot know it was added\n'
            'print("  ok   test_first")\n'))
        (tmp / "cairn/fixture").mkdir(parents=True, exist_ok=True)
        (tmp / "cairn/fixture/subject.py").write_text("thing = 1\n", encoding="utf-8")
        _seal(proof, teeth_green=["test_first"])
        ticket = _ticket(tmp, "DONE when (1) the first holds.", proven_by=str(proof))

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))
        direct = pc.proof_coverage.proof_binds_its_subject_at_call_time(
            ticket, repo_root=tmp, roots=_roots(tmp))

    assert found == [], found
    assert direct == [], direct


def test_a_seam_ticket_is_covered_by_teeth_in_more_than_one_proof():
    """A SEAM HAS ENDS IN MORE THAN ONE COMPONENT. Measured on 9579a6f9cec6 (a device
    reaches trouble over the bus, never by import): its six clauses are served by teeth in
    three proofs — trouble's own, tools/base's fixture-device raise, and the panel probe —
    because that is where the seam's ends are. If a crossing could name only one proof, the
    honest options would be a crossing that lies about two thirds of the evidence, or
    inlining other components' teeth into trouble's proof, which is the tighter coupling
    that ticket exists to remove. So `proven_by` reads as one-or-many, and a clause is
    covered if ANY named proof declares a green tooth for it."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        near = _component(tmp, name="near", proof_body=(
            'PROVES = {"fixture01": {"1": "test_this_end"}}\nprint("  ok   test_this_end")\n'))
        far = _component(tmp, name="far", proof_body=(
            'PROVES = {"fixture01": {"2": "test_that_end"}}\nprint("  ok   test_that_end")\n'))
        _seal(near, teeth_green=["test_this_end"])
        _seal(far, teeth_green=["test_that_end"])
        ticket = _ticket(tmp, "DONE when (1) this end holds and (2) that end holds.",
                         proven_by=None, crossings=[{"date": "2026-09-07", "to": "PROVEME",
                                                     "by": "CC",
                                                     "proven_by": [str(near), str(far)]}])

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert found == [], found


def test_each_proof_in_a_list_is_still_checked_on_its_own_terms():
    """One-or-many relaxes WHERE a tooth may live, nothing else. A second named proof that
    declares this ticket nothing is still named — otherwise 'name more proofs' would be the
    way to dilute the check, and a list would be a loophole rather than a shape."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        near = _component(tmp, name="near", proof_body=(
            'PROVES = {"fixture01": {"1": "test_this_end", "2": "test_that_end"}}\n'
            'print("  ok   test_this_end")\nprint("  ok   test_that_end")\n'))
        bystander = _component(tmp, name="bystander", proof_body='print("  ok   test_x")\n')
        _seal(near, teeth_green=["test_this_end", "test_that_end"])
        _seal(bystander, teeth_green=["test_x"])
        ticket = _ticket(tmp, "DONE when (1) this end holds and (2) that end holds.",
                         proven_by=None,
                         crossings=[{"date": "2026-09-07", "to": "PROVEME", "by": "CC",
                                     "proven_by": [str(near), str(bystander)]}])

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert [f["kind"] for f in found] == ["proof_declares_the_ticket"], found
    assert found[0]["values"]["proof"].endswith("bystander/proofs/test_widget.py"), found[0]


def test_a_stale_fingerprint_reds_a_ticket_that_is_otherwise_covered():
    """Coverage expires with the seal. The declaration and the teeth can both be perfect
    and still describe code that no longer exists (Law 3 — a VALIDATION has a horizon)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proof = _component(tmp, proof_body=(
            'PROVES = {"fixture01": {"1": "test_first"}}\nprint("  ok   test_first")\n'))
        _seal(proof, teeth_green=["test_first"], fingerprint="0" * 64)
        ticket = _ticket(tmp, "DONE when (1) the first holds.", proven_by=str(proof))

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert [f["kind"] for f in found] == ["seal_fingerprint_current"], found


def test_a_ticket_below_proveme_is_not_asked_for_coverage():
    """Scope. A ticket at BUILDME has not claimed to be proved, so demanding coverage of it
    would red the whole backlog for not having finished — Law 9 reds what claims green, not
    what is honestly under way."""
    from cairn.tools.inspect_wire.inspect_wire import ask
    _workflow_cursor = (lambda *a, **k: ask("_workflow_cursor", *a, **k))
    _PROVEN_SPACE = frozenset(ask("proven_space"))
    with tempfile.TemporaryDirectory() as tmp:
        below = _ticket(Path(tmp), "x", proven_by=None, cursor="BUILDME")
    assert _workflow_cursor(below["workflow_and_state"]) == "BUILDME"
    assert "BUILDME" not in _PROVEN_SPACE
    assert {"PROVEME", "WATCHME", "PROVED"} == set(_PROVEN_SPACE)


# ── clause (4) ───────────────────────────────────────────────────────────────────────

# THE CORPUS TOOTH READS A FIXTURE CORPUS (ticket a6410c9364dc). It used to ask build_inspector's
# proof_covers_the_ticket over the bus across the live commons — measured 2026-12-01: 354 s at
# 1492 tickets, and a 300 s bus timeout redded a neighbour's validate. That tooth re-tested the
# inspector's sieve, not this module's contract. What THIS module owes is that ``lacks()`` names
# every uncovered ticket in proven-space and clears a covered one; the sieve's selection of
# proven-space is the inspector's, proved at its own address. The invariant the old tooth carried
# stands, over a world the proof builds: no ticket in proven-space is silently absent — each is
# named with a lack, or ``lacks()`` returns [] for it — and a ticket below PROVEME is never asked.
# REMOVED TOOTH (outline 19.14.8.3): test_the_live_corpus_reds_every_ticket_at_proveme, the
# live-corpus walk above; the three teeth below replace it (tooth change: question
# open-6ea5d2ee365a, answered from a measurement).

# The stages from PROVEME on — the fixture's own copy of the set the sieve asks about, so the
# tooth reads no device to learn it.
_FIXTURE_PROVEN_SPACE = frozenset({"PROVEME", "WATCHME", "PROVED"})
_FIXTURE_TICKETS = (("fxuncoveredproveme", "PROVEME", False),
                    ("fxcoveredproveme", "PROVEME", True),
                    ("fxuncoveredproved", "PROVED", False),
                    ("fxbelowbuildme", "BUILDME", False))


def _fixture_corpus(tmp: Path) -> list[dict]:
    """Four tickets in one scratch world: each its own component, proof and journal, filed as a
    ticket in the world's commons and read back through ``load_tickets``. The covered one's
    proof declares its one clause and is sealed green; the rest name a proof that declares
    nothing for them."""
    commons = _roots(tmp)["commons"]
    (commons / "tickets").mkdir(parents=True)
    stages = ("THINKME", "TICKETME", "BUILDME", "PROVEME", "PROVED")
    for tid, stage, covered in _FIXTURE_TICKETS:
        body = (f'PROVES = {{"{tid}": {{"1": "test_first"}}}}\nprint("  ok   test_first")\n'
                if covered else 'PROVES = {}\n')
        proof = _component(tmp, proof_body=body, name=tid)
        if covered:
            _seal(proof, teeth_green=["test_first"])
        _journal(tmp, [{"ticket": tid, "at": "2026-09-07T10:00:00", "to": "BUILDME",
                        "direction": "forward", "actor": "CC", "proven_by": str(proof)}],
                 at=f"cairn/{tid}/history.json")
        wf = "code-seam@v2: " + " -> ".join((f"[{x}]" if x == "PROVED" else f"[{x}:waiting]") if x == stage else x for x in stages)
        (commons / "tickets" / f"{tid}.json").write_text(json.dumps({
            "id": tid, "node_class": "code-seam", "workflow_and_state": wf,
            "falsifier": {"proves_green": "the fixture is green",
                          "proves_red": "DONE when (1) the first holds."}}), encoding="utf-8")
    return pc.load_tickets(commons)


def _ask_proven_space(tickets: list[dict], lacks_of) -> dict:
    """Ask ``lacks_of`` of every ticket whose cursor stands in proven-space, and of no other."""
    from cairn.tools.base.workflow_grammar import parse_workflow
    return {t["id"]: lacks_of(t) for t in tickets
            if parse_workflow(t["workflow_and_state"]).here in _FIXTURE_PROVEN_SPACE}


def _partition_holds(asked: dict) -> None:
    """The invariant: every uncovered ticket in proven-space is named, each lack with a kind and
    a why; the covered one comes back []; the BUILDME ticket was never asked."""
    silent = [tid for tid, _, covered in _FIXTURE_TICKETS
              if tid in asked and not covered and not asked[tid]]
    assert not silent, f"uncovered tickets in proven-space came back with no lack: {silent}"
    for tid, found in asked.items():
        for f in found:
            assert f.get("kind") and f.get("why"), (tid, f)
    assert asked["fxcoveredproveme"] == [], asked["fxcoveredproveme"]
    assert "fxbelowbuildme" not in asked, sorted(asked)


def test_the_corpus_tooth_asks_no_bus_and_reads_no_house_commons():
    """Clause 1: the corpus tooth and its helpers name no inspect_wire and no house commons
    path. Read from source, so a future edit that re-reaches the live corpus reds here before
    it times out anywhere."""
    import ast
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    names = {"_fixture_corpus", "_ask_proven_space", "_partition_holds",
             "test_a_fixture_corpus_names_or_clears_every_ticket_in_proven_space",
             "test_a_lacks_that_clears_everything_reds_the_partition"}
    src = {n.name: ast.get_source_segment(Path(__file__).read_text(encoding="utf-8"), n)
           for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names}
    assert set(src) == names, sorted(names - set(src))
    for name, seg in src.items():
        body = seg.split(chr(34) * 3)[-1] if seg.count(chr(34) * 3) >= 2 else seg
        for word in ("inspect_wire", "CairnCommons", "REPO_ROOT"):
            assert word not in body, f"{name} names {word}"


def test_a_fixture_corpus_names_or_clears_every_ticket_in_proven_space():
    """Clause 2: over the four-ticket fixture corpus, the uncovered PROVEME and PROVED come back
    named, the covered PROVEME clears, and the BUILDME ticket is never asked."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        tickets = _fixture_corpus(tmp)
        assert {t["id"] for t in tickets} == {t[0] for t in _FIXTURE_TICKETS}, tickets
        asked = _ask_proven_space(
            tickets, lambda t: pc.lacks(t, repo_root=tmp, roots=_roots(tmp)))
    _partition_holds(asked)
    assert set(asked) == {"fxuncoveredproveme", "fxcoveredproveme", "fxuncoveredproved"}


def test_a_lacks_that_clears_everything_reds_the_partition():
    """Clause 3: the partition check bites. A ``lacks`` that returns [] for every ticket is the
    hollow evaluator; the check must red, naming both uncovered tickets."""
    with tempfile.TemporaryDirectory() as tmp:
        asked = _ask_proven_space(_fixture_corpus(Path(tmp)), lambda t: [])
    try:
        _partition_holds(asked)
    except AssertionError as e:
        assert "fxuncoveredproveme" in str(e) and "fxuncoveredproved" in str(e), str(e)
    else:
        raise AssertionError("a lacks() returning [] for every ticket passed the partition")


def test_this_very_proof_declares_the_ticket_that_built_it():
    """Dogfood, and it is not decoration: it is the one tooth that fails if the AST reader
    stops finding PROVES blocks at all — which every other tooth here would survive,
    because they all hand the reader a string they wrote."""
    mine = pc.declared(Path(__file__))
    assert TICKET in mine, mine
    assert set(mine[TICKET]) == {"1", "2", "3", "4", "5"}, mine[TICKET]
    for clause, tooth in mine[TICKET].items():
        assert tooth in globals(), f"clause ({clause}) declares {tooth}, which does not exist"


def test_a_proof_is_never_imported_to_read_its_declaration():
    """The reader must not execute what it reads. A proof imported to fetch one dict would
    run its teeth — the instrument seeding the tree it measures, which is the same defect
    the tester's instance seal exists to remove."""
    with tempfile.TemporaryDirectory() as tmp:
        bomb = Path(tmp) / "test_bomb.py"
        bomb.write_text(
            'import pathlib\n'
            f'pathlib.Path({str(Path(tmp) / "DETONATED")!r}).write_text("x")\n'
            'PROVES = {"t1": {"1": "test_x"}}\n', encoding="utf-8")

        got = pc.declared(bomb)

        assert got == {"t1": {"1": "test_x"}}, got
        assert not (Path(tmp) / "DETONATED").exists(), "reading the declaration ran the proof"


# ── clause (5) ───────────────────────────────────────────────────────────────────────

def test_a_concept_piece_with_no_review_record_reds():
    """A concept-piece is proved by people reading it, so its coverage question is whether
    a review VALIDATION sits beside the artifact. No clause-by-clause join applies — a
    reader does not go green per numbered clause — and demanding a PROVES block inside a
    markdown file would be the mechanism outrunning its own subject."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        piece = tmp / "press_office" / "the-method.md"
        piece.parent.mkdir(parents=True)
        piece.write_text("# The method\n", encoding="utf-8")
        ticket = _ticket(tmp, "DONE when (1) three readers say it lands.",
                         proven_by=str(piece), node_class="concept-piece")

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert [f["kind"] for f in found] == ["review_record"], found
    assert "no review record" in found[0]["why"], found[0]["why"]


def test_a_concept_piece_with_a_review_record_is_covered():
    """The green half of clause (5) — without it the concept-piece branch is a constant."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        piece = tmp / "press_office" / "the-method.md"
        (piece.parent / "validations").mkdir(parents=True)
        piece.write_text("# The method\n", encoding="utf-8")
        (piece.parent / "validations" / "the-method.json").write_text(json.dumps([{
            "claim": "the method transfers", "date": "2026-09-07T00:00:00Z",
            "method": "review by 3 readers", "verdict": "green", "evidence": {},
            "falsifier": "a reader says it does not land", "horizon": "until it is rewritten",
        }]), encoding="utf-8")
        ticket = _ticket(tmp, "DONE when (1) three readers say it lands.",
                         proven_by=str(piece), node_class="concept-piece")

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert found == [], found


def test_a_seal_that_is_not_a_reading_does_not_prove_a_concept_piece():
    """A subprocess run beside a markdown file is a seal about something, but not about
    anyone having read it — and 'a seal exists' is exactly the check the whole ticket was
    written against."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        piece = tmp / "press_office" / "the-method.md"
        (piece.parent / "validations").mkdir(parents=True)
        piece.write_text("# The method\n", encoding="utf-8")
        (piece.parent / "validations" / "the-method.json").write_text(json.dumps([{
            "claim": "x", "date": "2026-09-07T00:00:00Z",
            "method": "ran the proof as a subprocess", "verdict": "green", "evidence": {},
            "falsifier": "x", "horizon": "x",
        }]), encoding="utf-8")
        ticket = _ticket(tmp, "DONE when (1) three readers say it lands.",
                         proven_by=str(piece), node_class="concept-piece")

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert [f["kind"] for f in found] == ["review_record"], found


# ── the two shapes of "no proof named" ───────────────────────────────────────────────

def test_a_ticket_with_no_crossings_is_named_differently_from_one_that_forgot():
    """Measured 2026-09-07: of 230 tickets in proven-space, 215 name no proof — but 196 of
    those carry no crossings array at all, because they were resolved before the crossing
    record existed. Both are red; collapsing them into one line would bury nineteen
    actionable tickets under two hundred archaeological ones."""
    # TWO WORLDS, NOT TWO TICKETS IN ONE. Both fixtures are ``fixture01``, and the crossings
    # derivation indexes journals BY TICKET ID across the whole world — so a single tmp would
    # merge "journalled nothing" into "journalled without a proof" and the split under test
    # would silently stop being a split.
    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        t1, t2 = Path(t1), Path(t2)
        absent = _ticket(t1, "DONE when (1) x.", proven_by=None, crossings=[])
        forgot = _ticket(t2, "DONE when (1) x.", proven_by=None,
                         crossings=[{"to": "PROVEME"}])

        a = pc.lacks(absent, repo_root=t1, roots=_roots(t1))
        f = pc.lacks(forgot, repo_root=t2, roots=_roots(t2))

    assert [x["kind"] for x in a] == ["crossing_record_absent"], a
    assert [x["kind"] for x in f] == ["proof_named"], f
    assert a[0]["why"] != f[0]["why"]


def test_the_latest_crossing_wins_when_a_ticket_was_kicked_back():
    """A ticket kicked back to BUILDME and re-crossed names a NEW proof. Reading from the
    beginning would check the abandoned one forever — and the abandoned one is exactly the
    proof least likely to still cover anything.

    THE FORWARD BUILDME IN THE MIDDLE IS THE WHOLE FIXTURE, and leaving it out is what made
    this tooth red on 2026-09-10. The read stopped being "the latest crossing that names
    any" and became "the union since the latest forward BUILDME"
    (``crossings.proven_by_since_buildme``, under ruling
    2026-09-10-crossings-are-derived-never-written), because one crossing ACT journals at
    every component address it touches and a last-record read loses the other addresses'
    share of the evidence. Under that rule the BUILDME cut carries the kick-back protection
    by itself — so a fixture with two bare PROVEME crossings and no BUILDME is not a
    kick-back at all, it is two proofs of one build, and the union is the CORRECT answer
    over it. The fixture now crosses BUILDME the way a real kick-back does, which is what
    the tooth's own name always said it did.

    IT STILL BITES: revert the cut to index 0 and the abandoned ``test_old.py`` comes back
    into the union, which is exactly the ``proof_on_disk`` lack this asserts away."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proof = _component(tmp, proof_body=(
            'PROVES = {"fixture01": {"1": "test_first"}}\nprint("  ok   test_first")\n'))
        _seal(proof, teeth_green=["test_first"])
        ticket = _ticket(tmp, "DONE when (1) the first holds.", proven_by=None, crossings=[
            {"date": "2026-09-01", "to": "PROVEME", "by": "CC",
             "proven_by": str(tmp / "gone" / "proofs" / "test_old.py")},
            {"date": "2026-09-05", "to": "BUILDME", "direction": "forward", "by": "CC"},
            {"date": "2026-09-07", "to": "PROVEME", "by": "CC", "proven_by": str(proof)},
        ])

        found = pc.lacks(ticket, repo_root=tmp, roots=_roots(tmp))

    assert found == [], found


# ── the printer and the reader are one component ─────────────────────────────────────

def test_the_printer_writes_names_THIS_MODULE_can_read_back():
    """``print_teeth_main`` exists because a pytest-shaped proof prints dots, and a seal
    over dots records ``teeth_green: []`` — every clause declared against it reds, for a
    proof that actually ran everything. So the printer and the reader ship in one
    component, and this is the tooth that makes that mean something: run the printer for
    real, feed its stdout to ``teeth_printed``, and check the three verdicts land where
    they belong.

    THE FAILURE THIS CAUGHT ON THE DAY IT WAS WRITTEN, and the reason the printer emits a
    leading newline: pytest writes its progress dot to the same line with no newline, so
    the first draft produced ``.  ok   test_x``. Both marker patterns are anchored, so
    every tooth was invisible to the reader while looking perfectly correct to a human —
    a hollow green wearing the output of a real run.

    Run as a SUBPROCESS, not by calling ``print_teeth_main`` in this process: pytest
    inside pytest shares a terminal reporter, and the point of the tooth is the bytes a
    proof actually writes when the tester runs it as ``python3 <proof>``."""
    import subprocess

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "test_fixture_teeth.py"
        target.write_text(
            "import pytest\n"
            "def test_one_that_passes(): assert True\n"
            "def test_one_that_fails(): assert False, 'on purpose'\n"
            "@pytest.mark.skip(reason='on purpose')\n"
            "def test_one_that_skips(): pass\n"
            "if __name__ == '__main__':\n"
            "    import sys; sys.path.insert(0, %r)\n" % str(REPO_ROOT) +
            "    from cairn.tools.proof_coverage import print_teeth_main\n"
            "    raise SystemExit(print_teeth_main(__file__))\n",
            encoding="utf-8")
        out = subprocess.run([sys.executable, str(target)], capture_output=True,
                             text=True, timeout=120)

    printed = pc.teeth_printed(out.stdout)
    assert printed["green"] == ["test_one_that_passes"], (printed, out.stdout)
    assert printed["red"] == ["test_one_that_fails"], (printed, out.stdout)
    assert "test_one_that_skips" not in printed["green"], (
        "a SKIPPED tooth was counted green — it did not prove and it did not fail, and "
        "counting it either way is the direction a hollow build wants")
    assert "test_one_that_skips" not in printed["red"], printed
    assert out.returncode != 0, "a proof with a failing tooth exited 0"


def test_a_proof_with_NO_main_block_is_a_GREEN_over_ZERO_teeth():
    """THE DEFECT ``print_teeth_main`` WAS BUILT FOR, stated as a tooth so it cannot come
    back quietly. The tester runs a proof as ``python3 <proof>`` and reads the exit code,
    so a proof file with no ``__main__`` block defines its functions, runs none of them,
    and exits 0 — a green seal over nothing at all, inside the machinery Law 8 exists to
    be. Measured 2026-09-07: ten of the corpus's 158 proofs were in exactly this state.

    Asserted against a fixture rather than against the live corpus, because the live
    count is a number that will change and this is a claim about the SHAPE: a run that
    named no teeth is not evidence, whatever its exit code says."""
    import subprocess

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "test_no_main.py"
        target.write_text("def test_that_would_have_failed(): assert False\n",
                          encoding="utf-8")
        out = subprocess.run([sys.executable, str(target)], capture_output=True,
                             text=True, timeout=120)

    assert out.returncode == 0, "the fixture no longer demonstrates the defect"
    assert pc.teeth_printed(out.stdout) == {"green": [], "red": []}, out.stdout


def test_an_ok_style_PROSE_LABEL_is_recorded_as_a_tooth_not_only_a_test_identifier():
    """HALF THE CORPUS'S TEETH WERE INVISIBLE, AND THE TICKET HAD ALREADY SAID SO.

    feeb4c786b14's HOW: "a tooth name is the ok() label for ok-style proofs (18 in the
    corpus) or the test_ function name for pytest-style proofs (152)". The test_ half was
    built; the ok() half was not, because both marker patterns anchored on a ``test_``
    name. The anchor's REASON was sound — a marker word in prose must not mint a tooth —
    it was simply spent on one of the two shapes that occur.

    MEASURED 2026-09-09: 31 of 131 green seals recorded ZERO teeth, and SEVENTEEN of those
    print their teeth in plain sight (``  ok the backdate refusal wrote no slate``,
    ``PASS: status returns 0 and reads liveness``). This matters beyond tidiness because
    the sieve reds when a DECLARED tooth is absent from teeth_green, and every declared
    tooth is absent from an empty list — so those seventeen proofs were structurally
    unable to serve as coverage evidence for any ticket, while reading green.
    """
    printed = pc.teeth_printed(
        "  ok the backdate refusal wrote no slate\n"
        "PASS: status returns 0 and reads liveness\n"
        "  PASS  a unified line is the answer\n"
        "  FAIL the door committed the real repo\n")
    assert printed["green"] == ["the backdate refusal wrote no slate",
                                "status returns 0 and reads liveness",
                                "a unified line is the answer"], printed
    assert printed["red"] == ["the door committed the real repo"], printed


def test_a_marker_word_at_the_LEFT_MARGIN_mints_no_tooth():
    """THE ANCHOR THAT REPLACES ``test_`` FOR THE PROSE CASE, and the tooth that keeps it.

    Widening the parser to prose labels gives up the ``test_`` anchor, so it needs another
    one or a proof narrating "ok so the next thing" would mint a tooth named after its own
    aside — and a fabricated GREEN tooth is the one direction a hollow build wants (Law 8).
    The replacement anchor is punctuation, not vocabulary: the marker must OPEN the line
    AND the line must be INDENTED or the marker followed by a COLON, which is what every
    per-tooth report line in the corpus does and what a sentence does not.

    Measured against every stored proof output in the corpus (192 seals): zero green seals
    parse to a red tooth under the widened rule. The summary lines proofs actually print at
    the left margin — ``GREEN - 35 teeth``, ``green - validation_store: one record`` — mint
    nothing, and they are in the fixture below because they are the real near-misses.
    """
    printed = pc.teeth_printed(
        "ok so the next thing we do is check the door\n"
        "GREEN - 35 teeth\n"
        "green - validation_store: one current record beside its proof\n"
        "error occurred while reading the tree\n")
    assert printed["green"] == [], printed
    assert printed["red"] == [], printed


def test_NO_GREEN_SEAL_IN_THE_CORPUS_PARSES_TO_A_RED_TOOTH():
    """The invariant that guards the widening, over the real corpus rather than a fixture.

    An INVARIANT, never a snapshot count: seal contents change every time a proof re-seals,
    so asserting "17 seals gain teeth" would red on the next reseal for the right reason and
    teach nothing. What must hold forever is the DIRECTION — a proof that ran green must not
    have its own output read back as a failing tooth, because that red would be manufactured
    by the reader rather than measured by the proof.
    """
    import json as _json
    bad = []
    for v in sorted(REPO_ROOT.rglob("validations/*.json")):
        try:
            d = _json.loads(v.read_text())
        except Exception:
            continue
        rec = d[0] if isinstance(d, list) else d
        if not isinstance(rec, dict) or rec.get("verdict") != "green":
            continue
        tail = (rec.get("evidence") or {}).get("stdout_tail") or ""
        if tail and pc.teeth_printed(tail)["red"]:
            bad.append((str(v.relative_to(REPO_ROOT)), pc.teeth_printed(tail)["red"][:3]))
    assert not bad, (
        "a GREEN seal's own output parses to a red tooth — the parser is minting a red the "
        f"proof never reported: {bad[:5]}")


# The row dfe6c1432fc8's proof prints, measured on akiendelllinux 2026-11-14 inside the GREEN
# seal cairn/devices/tester/validations/test_a_host_seam_seals_on_this_box_only.json.
_DFE6_ROW = ("         red  /tmp/dfe6-host-seam-scratch.4026531836-481112-mw9s8so2/"
             "host-testing-dfe6c1432fc8.json on akiendelllinux")


def test_a_printed_path_row_mints_no_tooth_either_color():
    """Clause 1: an indented 'red  /tmp/...json on host' is data the proof printed about its
    fixture, not a verdict on a tooth. Neither color, and the sealed-arrow row beside it neither."""
    for row in (_DFE6_ROW, _DFE6_ROW.replace(" red  ", " green  "),
                "         sealed red -> /tmp/dfe6-host-seam-scratch.x/validations/h/akiendelllinux.json",
                "  red  ~/.cairn/devices/tester/0/scratch.json on akiendelllinux",
                "  red  C:\\Users\\x\\scratch.json on akiendell"):
        printed = pc.teeth_printed(row)
        assert printed == {"green": [], "red": []}, (row, printed)


def test_prose_label_teeth_still_read_and_a_real_red_still_reds():
    """Clause 3: the prose-label shapes the parser was widened for still read, and a genuinely
    red tooth line, prose or test_-named, still parses red."""
    printed = pc.teeth_printed(
        "  ok the backdate refusal wrote no slate\n"
        "PASS: status returns 0 and reads liveness\n"
        "  PASS  a unified line is the answer\n"
        "  FAIL  the door refused the forward\n"
        "  red  test_a_red_verify_seals_red\n")
    assert printed["green"] == ["the backdate refusal wrote no slate",
                                "status returns 0 and reads liveness",
                                "a unified line is the answer"], printed
    assert printed["red"] == ["the door refused the forward",
                              "test_a_red_verify_seals_red"], printed


def test_this_proof_declares_a_budget_over_its_measured_run():
    import ast
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    found = [n.value.value for n in tree.body
             if isinstance(n, ast.Assign) and any(getattr(x, "id", None) == "PROOF_TIMEOUT_S" for x in n.targets)
             and isinstance(n.value, ast.Constant)]
    assert len(found) == 1, f"one module-level PROOF_TIMEOUT_S int literal expected, found {found}"
    assert isinstance(found[0], int) and found[0] > _MEASURED_HOLLOW_S, (
        f"PROOF_TIMEOUT_S {found[0]!r} must exceed the measured {_MEASURED_HOLLOW_S} s hollow run")


TESTS = [fn for name, fn in sorted(globals().items())
         if name.startswith("test_") and callable(fn)]

if __name__ == "__main__":
    failures = 0
    for t in TESTS:
        try:
            t()
            print(f"  ok   {t.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"  FAIL {t.__name__}: {e}")
    print(f"\n{len(TESTS) - failures}/{len(TESTS)} green")
    sys.exit(1 if failures else 0)
