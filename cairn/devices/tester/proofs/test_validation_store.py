"""Proof for tester/validation_store — a VALIDATION lands as git-JSON beside the proof it seals.

This is the beside-code home that REPLACED db_domain's `validations` table (ruling in
tickets/charter-state-history-split.json child b; migration 2026-07-22). It closes the
tester's long-standing open edge (a): VALIDATIONS were produced but not persisted. Teeth a
hollow store could not pass:

  - A REAL VALIDATION ROUND-TRIPS AS STRUCTURE. A genuine record from TesterDevice.run_proof
    persists and greps back with exactly the ratified eight fields, its `evidence` (seal +
    returncode) intact as a dict, not a stringified blob.
  - PLACEMENT IS DERIVED, NOT CHOSEN (Law 5). A proof at .../proofs/<stem>.py seals into
    .../validations/<stem>.json — beside the code it explains. The caller never picks the
    path, so the seal cannot drift away from the thing it seals.
  - ONE CURRENT RECORD (2026-08-16, ticket a-validation-is-one-current-record-not-a-trail).
    A second persist REPLACES the first: the file holds one record, because a VALIDATION
    expires (Law 3) and what verifies the survivor is its fingerprint, not the pile beneath it.
  - AND THE REPLACE IS LOUD, which is what makes it legal under Law 7. A verdict that CHANGES
    fires out of TroubleDevice before the replace lands; a re-run that agrees fires nothing.
    Six teeth cover that door, including the one that proves it does not swallow the new
    measurement when the trouble store is unreachable.
  - DRIFT IS REFUSED (physics, mirroring the Postgres CHECK it replaced). A record that is not
    exactly the eight fields is rejected, so a malformed dict cannot land and pass for a seal.

WHAT THIS FILE NO LONGER CLAIMS, AND THE MEASUREMENT THAT TOOK IT AWAY. Ten teeth here used
to rest on the hash chain, and one of them —``test_a_FORCED_write_cannot_pass_for_a_seal`` —
said in its own docstring that a forger "cannot fake the link". That was tested against a
forger who did not bother to try: ``_link_for`` was a pure importable function over
(trail, record), so calling it produced a trail that verified and stood green. Run on
2026-08-16, not reasoned. What the chain actually bought was append-only-ness — a DELETION
was detectable — and that is the property this ticket deliberately gives up, so the chain
retired with it. The tamper story that survives is narrower and true, and it is asserted
here rather than asserted about: the mode bit, the corpus second-writer census, the source
fingerprint, and git.

Self-cleaning: writes into a throwaway temp component tree, so no real component's
`validations/` is touched — and the announcement door is injected with a temp trouble root,
so proving the loud half never writes a trouble into the commons.

    python3 cairn/devices/tester/proofs/test_validation_store.py     # exit 0 = green
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

# Measured 2026-12-03 on akiendelllinux: 310 s alone (df5bc66e8afa), past the 120 s reseal default;
# its closure takes in the tester seals, so every tester seal commit reruns it at this limit.
PROOF_TIMEOUT_S = 900
_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.validation_store import validation_store as vs
from cairn.devices.tester.device import VALIDATION_FIELDS, TesterDevice
from cairn.tools.base.address import log_path
from cairn.tools.base.diagnostic import ModuleRaiser


def _roots(tmp: str) -> dict:
    """A whole temp WORLD, not a chosen address — ``set_diagnostic_roots``'s vocabulary.

    ``Path``, not ``str``: ``address.resolve`` joins with ``/``, so a string root fails at
    the operator rather than at the door, several frames from the caller that wrote it."""
    return {k: Path(tmp) for k in ("repo", "commons", "instance")}


def _raiser(tmp: str) -> ModuleRaiser:
    """The tester's announcement door, pointed at a temp world.

    WHY THIS IS NOT A ``TroubleDevice`` ANY MORE (ticket 9579a6f9cec6, 2026-09-07): the
    tester does not hold the trouble store. It raises a breadcrumb under its own log home
    and the trouble device folds it, in the one process that owns the store. That moved
    a line through this file, and the line is an OWNERSHIP line rather than a convenience:
    what the tester is answerable for is the half it controls — that a change is announced
    at all, before the replace, carrying both verdicts, under a STABLE IDENTITY so fifty
    flaps present as one defect. Whether the fold then counts to fifty is trouble's
    property, is proved at trouble's address
    (``cairn/devices/trouble/proofs/test_trouble.py``), and asserting it from here was the
    tester re-proving somebody else's device through a handle it should not have had."""
    return ModuleRaiser("tester", roots=_roots(tmp))


def _raised(tmp: str) -> list[dict]:
    """Every raise emission the tester made into this temp world, write-order.

    Filename order IS write order — the stamp leading each name is UTC to the microsecond —
    so this needs no sort key of its own beyond the name."""
    home = Path(log_path("tester", 0, _roots(tmp)))
    if not home.exists():
        return []
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(home.glob("*.raise_trouble.json"))]

_GREEN_FIXTURE = _REPO_ROOT / "cairn" / "devices" / "tester" / "proofs" / "fixtures" / "green_proof.py"

# A POPULATION FLOOR, NOT A CENSUS. The corpus-wide tooth below asserts a property over
# every real validations file, and the failure mode it is most exposed to is passing
# because it found nothing to check — a broken glob and a clean corpus look identical from
# the outside. 90 files were measured on 2026-08-16; the floor sits under that with room
# for ordinary churn, so it bites on a lost population rather than on a deleted component.
# It is deliberately NOT the count: asserting 90 would red the moment a legitimate new
# validations file appeared, which is the snapshot-instead-of-invariant failure.
_CORPUS_FLOOR = 70


def _fake_proof(tmp: str) -> str:
    """A stand-in proof at <tmp>/somecomp/proofs/test_thing.py — its parent tree is real dirs
    so the derived validations/ path is a real place to write, but nothing real is touched."""
    proofs = os.path.join(tmp, "somecomp", "proofs")
    os.makedirs(proofs, exist_ok=True)
    p = os.path.join(proofs, "test_thing.py")
    Path(p).write_text("# stand-in proof\nprint('  ok   test_the_stand_in_ran')\n", encoding="utf-8")
    return p


def _sealable(proof: str) -> dict:
    """A real eight-field VALIDATION whose fingerprint describes THIS temp component.

    Without the re-fingerprint every seal here would be born expired — ``standing`` would
    refuse on a closed horizon before reaching whatever the tooth is actually asking about,
    which is a green (or a red) earned for the wrong reason."""
    real = TesterDevice().run_proof(_GREEN_FIXTURE, sink="none", isolation="none")
    return dict(real, evidence=dict(real["evidence"],
                                    source_fingerprint=vs.source_fingerprint(proof)))


def test_a_real_validation_round_trips_beside_its_proof():
    v = TesterDevice().run_proof(_GREEN_FIXTURE, sink="none", isolation="none")
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        path = vs.persist_validation(v, proof_path=proof)

        # PLACEMENT: validations/<stem>.json beside proofs/, name derived from the proof.
        assert path == os.path.join(tmp, "somecomp", "validations", "test_thing.json"), path
        assert os.path.exists(path)

        back = vs.read_validations(proof)
        assert len(back) == 1, "the persisted VALIDATION must grep back"
        stored = back[0]
        assert set(stored) == set(VALIDATION_FIELDS), f"exactly the 8 fields, got {sorted(stored)}"
        assert stored["verdict"] == v["verdict"]
        # evidence must survive as STRUCTURE, seal and all.
        assert isinstance(stored["evidence"], dict)
        assert stored["evidence"]["seal"]["verdict"] == v["evidence"]["seal"]["verdict"]
        # AND NOTHING WAS ADDED ON THE WAY THROUGH. The door used to mint a `trail_link` into
        # evidence, so what came back was not what was handed in. It does not any more.
        assert stored["evidence"] == v["evidence"], (
            "the door must persist the caller's evidence unchanged — a door that decorates "
            "the record makes the returned dict and the stored one two different things")


def test_a_RERUN_REPLACES_the_standing_record():
    """THE INVERSION, and the ticket's whole subject. This tooth asserted the opposite until
    2026-08-16 (`a second seal APPENDS — the trail is a record of truth (Law 7)`), and it is
    left standing here in its new direction rather than deleted, so the reversal is visible in
    the file's own history instead of only in a charter.

    Akien's ruling is what turned it: *"the validation is a single record. so is the preceeding
    one. so a ticket should accumulate them? and all we need to keep of a proof is enough data
    to verify it. So do we need it's whole history? no, in fact it tends to create noise."*

    The shape is asserted as well as the length — the file stays a LIST holding one record,
    because every reader in the corpus opens it with ``[-1]`` and a bare dict would red them
    all at once."""
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        first = _sealable(proof)
        vs.persist_validation(first, proof_path=proof)
        second = dict(first, date="2030-01-01T00:00:00", claim="the re-run's claim")
        path = vs.persist_validation(second, proof_path=proof)

        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        assert isinstance(raw, list) and len(raw) == 1, (
            f"a re-run REPLACES — one record per proof, in a list: {raw}")
        assert raw[0]["claim"] == "the re-run's claim", "the survivor is the NEWEST seal"
        assert vs.read_validations(proof)[-1]["date"] == "2030-01-01T00:00:00"


def test_a_drifted_record_is_refused():
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        missing_a_field = {k: "x" for k in VALIDATION_FIELDS if k != "horizon"}
        try:
            vs.persist_validation(missing_a_field, proof_path=proof)
        except ValueError:
            pass
        else:
            raise AssertionError("a record that is not exactly the 8 fields must be REFUSED (Law 7)")
        # and nothing landed — a refused write leaves nothing behind
        assert vs.read_validations(proof) == []


def test_evidence_that_is_not_a_STRUCTURE_is_refused():
    """`evidence` is where the fingerprint rides, and the fingerprint is the entire tamper
    story now that the chain is gone. A stringified blob has nowhere to carry it, so a record
    whose evidence is not a dict cannot be checked against the world at read time — it would
    stand green forever on a claim nothing could expire."""
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        blob = dict(_sealable(proof), evidence="a stringified blob")
        try:
            vs.persist_validation(blob, proof_path=proof)
        except ValueError as err:
            assert "structure, not a blob" in str(err), err
        else:
            raise AssertionError("evidence that cannot carry a fingerprint must be refused")
        assert vs.read_validations(proof) == [], "a refused write leaves nothing behind"


def test_the_NAIVE_overwrite_cannot_land_bytes():
    """THE ORIGINAL TICKET'S FALSIFIER, first half: 'a test that writes the validation file by
    a path OTHER than persist_validation and is NOT refused.'

    The lived symptom, verbatim from the trouble: a hand-write 'destroys a proof's whole seal
    history silently and permanently, and looks exactly like a fresh seal.' This is that
    hand-write — the plainest one, the one nobody meant to do — and it raises at the ``open``
    because the door left the file at 0444. This tooth is UNTOUCHED by the collapse: the mode
    bit protects one record exactly as it protected a trail."""
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        path = vs.persist_validation(_sealable(proof), proof_path=proof)
        assert oct(os.stat(path).st_mode & 0o777) == "0o444", oct(os.stat(path).st_mode)

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump([{"gotcha": True}], f)
        except PermissionError:
            pass
        else:
            raise AssertionError(
                "a second path landed bytes on the record — the gate is not physics")
        assert len(vs.read_validations(proof)) == 1, "the record must be untouched"


def test_the_FINGERPRINT_is_what_a_FORCED_write_cannot_fake_and_the_LIMIT_is_asserted_too():
    """THE HONEST REPLACEMENT for ``test_a_FORCED_write_cannot_pass_for_a_seal``, which
    claimed more than it measured.

    The old tooth chmod'd the file, wrote a plausible green over it WITHOUT a trail_link, and
    concluded that a hand-write cannot pass for a seal. It proved only that a hand-write
    lacking a link cannot — and the link was mintable by anyone who imported ``_link_for``.
    A tolerance is a forger's costume whenever the forger can produce the thing being
    tolerated, and that was one.

    So this measures BOTH ENDS, and the second is the point:

      (a) a forced write whose fingerprint does not describe the component REFUSES, and the
          refusal names the file, the two fingerprints and the remedy in one pass.
      (b) a forced write whose fingerprint DOES describe the component STANDS. That is the
          residue, and it is asserted rather than admitted in prose, so nobody can quietly
          re-acquire the old overclaim: the store cannot tell a correct hand-write from a
          seal, and what tells them apart is git, one directory up.
    """
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        v = _sealable(proof)
        path = vs.persist_validation(v, proof_path=proof)
        assert vs.standing(proof)["proven"], vs.standing(proof)["why"]

        # (a) the forger who does not do the work: a stale fingerprint.
        stale = dict(v, evidence=dict(v["evidence"], source_fingerprint="00" * 32))
        os.chmod(path, 0o644)
        with open(path, "w", encoding="utf-8") as f:
            json.dump([stale], f)
        verdict = vs.standing(proof)
        assert verdict["proven"] is False, "a stale fingerprint must not clear"
        assert "HORIZON HAS CLOSED" in verdict["why"], verdict["why"]
        assert proof in verdict["why"], "the refusal must name what it read"
        assert "000000000000" in verdict["why"] and "re-run the proof" in verdict["why"].lower(), (
            f"one report, no second call: both fingerprints and the remedy: {verdict['why']}")

        # (b) THE LIMIT. A hand-write that gets the fingerprint right is indistinguishable
        # from a seal, and saying so out loud is the whole reason this half exists.
        os.chmod(path, 0o644)
        with open(path, "w", encoding="utf-8") as f:
            json.dump([dict(v, claim="written by hand, not by the door")], f)
        stands = vs.standing(proof)
        assert stands["proven"] is True, (
            "if this ever reds, the store has grown a new tamper-detection layer and this "
            "tooth's docstring is stale — say what the new layer is, do not just flip the "
            "assertion")
        assert vs.read_validations(proof)[0]["claim"] == "written by hand, not by the door"


def test_standing_answers_all_FOUR_outcomes_and_says_which():
    """``standing`` is the reader that replaced MethodRegistry, and its one consumer turns a
    False straight into a refusal a human must act on — so every False names which of the
    reasons it was, in one pass (I-complete-diagnostic-on-first-pass).

    Four outcomes, and the fourth is the one the in-memory registry could not reach: a green
    seal whose fingerprint has moved is EXPIRED, because the code changed underneath it
    (Law 3). A cache holding a bool has no way to notice that."""
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)

        never = vs.standing(proof)
        assert never["proven"] is False and never["seal"] is None
        assert "no VALIDATION has ever sealed" in never["why"], never["why"]

        v = _sealable(proof)
        vs.persist_validation(dict(v, verdict="red"), proof_path=proof)
        red = vs.standing(proof)
        assert red["proven"] is False and "did not pass" in red["why"], red["why"]

        vs.persist_validation(v, proof_path=proof)
        assert vs.standing(proof)["proven"] is True, vs.standing(proof)["why"]

        # THE HORIZON: move the code, not the record. The seal is still green and still says
        # so; it is the world that changed.
        Path(tmp, "somecomp", "extra.py").write_text("# the code moved\n", encoding="utf-8")
        expired = vs.standing(proof)
        assert expired["proven"] is False, "a green seal over moved code is not green (Law 3)"
        assert expired["seal"]["verdict"] == "green", "the SEAL is untouched — the horizon closed"
        assert "HORIZON HAS CLOSED" in expired["why"], expired["why"]


def test_a_CHANGED_verdict_is_ANNOUNCED_before_the_replace_lands():
    """THE PERMISSION SLIP FOR THE WHOLE COLLAPSE, and the tooth that would have to red for
    the collapse to be illegal.

    Law 7 lets a presentation surface collapse an error into a coherent shape and never lets a
    record of truth do it. Replacing a record IS collapsing it. The only argument that survives
    is that the error gets LOUDER — so the loudness is a route to a surface, asserted here, not
    a sentence in a charter.

    BEFORE, not after: the announcement carries the OLD verdict, and the old record is about to
    stop existing in the working tree. Announcing afterwards would mean a crash between the two
    acts loses the change and the record together."""
    with tempfile.TemporaryDirectory() as tmp:
        device = _raiser(tmp)
        proof = _fake_proof(tmp)
        v = _sealable(proof)

        standing_trail = [dict(v, verdict="green", date="2026-08-01T00:00:00", caller="the-past")]
        incoming = dict(v, verdict="red", date="2026-08-16T00:00:00", caller="the-present")

        change = vs.verdict_change(standing_trail, incoming)
        assert change is not None, "green -> red is a change"
        assert change["from"] == "green" and change["to"] == "red"
        assert change["was_caller"] == "the-past" and change["now_caller"] == "the-present"

        vs.announce_verdict_change(vs.validations_path_for(proof), change, device=device)
        raised = _raised(tmp)
        assert len(raised) == 1, raised
        why = raised[0]["values"]["why"]
        for needed in ("'green'", "'red'", "2026-08-01T00:00:00", "the-past", "git"):
            assert needed in why, f"the announcement must carry {needed!r}: {why}"
        # A STABLE IDENTITY IS THE TESTER'S HALF OF THE DAMPING, and it is the half this
        # file can honestly assert. A proof that flaps for a week must reach the lane as ONE
        # defect named the same way every time — three raises, three emissions, one
        # identity. That the fold then counts to three is trouble's property and is proved
        # at trouble's address; asserting it here meant holding trouble's store to say so
        # (ticket 9579a6f9cec6).
        vs.announce_verdict_change(vs.validations_path_for(proof), change, device=device)
        vs.announce_verdict_change(vs.validations_path_for(proof), change, device=device)
        raised = _raised(tmp)
        assert len(raised) == 3, raised
        assert len({r["pointer"] for r in raised}) == 1, (
            f"three flaps must carry ONE identity for the lane to fold them: "
            f"{[r['pointer'] for r in raised]}")


def test_an_AGREEING_rerun_announces_NOTHING():
    """The overwhelmingly common case, and the one that decides whether this door is usable at
    all: 52 of the 54 multi-record files measured on 2026-08-16 held nothing but re-runs
    agreeing with themselves. A door that announced those would raise a trouble on every
    green proof run in the corpus — the noise Akien's ruling was about, re-created in the
    place built to prevent it."""
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        v = _sealable(proof)
        assert vs.verdict_change([], v) is None, "a first seal changes nothing — there is no was"
        assert vs.verdict_change([v], dict(v, date="later")) is None, \
            "a re-run that agrees with itself is silence"
        assert vs.verdict_change(["not a record at all"], v) is None, \
            "an unreadable standing entry is not a verdict change — it is a different defect"


def test_the_announcement_fires_in_BOTH_directions():
    """A red going green destroys the red, and 'this was failing on <date> and passes now' is
    the same fact read from the other end. Firing only on green->red would make the store's
    memory asymmetric in exactly the direction that flatters the builder."""
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        v = _sealable(proof)
        recovering = vs.verdict_change([dict(v, verdict="red")], dict(v, verdict="green"))
        assert recovering is not None and recovering["from"] == "red" and recovering["to"] == "green"


def test_a_FAILING_announcement_does_not_lose_the_NEW_measurement():
    """THE ORDERING'S COST, asserted rather than hoped for. Announce-then-write means the
    write can be reached with the announcement already failed — and the disposition is that
    the seal lands anyway, because refusing would throw away the freshly proved fact to
    protect the superseded one, which is in git either way.

    The residue this tooth pins: the door cannot report its own silence. That is why the
    announcement is a durable trouble rather than a log line — the NEXT change announces, and
    the record on disk still shows the verdict that got there."""
    class Unreachable:
        def raise_trouble(self, *a, **k):
            raise OSError("the trouble store is unreachable")

    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        v = _sealable(proof)
        vs.persist_validation(dict(v, verdict="green"), proof_path=proof)
        # Force the announce path to be reached even though this is a tmpdir: call it directly,
        # the way persist_validation does, and assert the raise it would have to swallow.
        change = vs.verdict_change(vs.read_validations(proof), dict(v, verdict="red"))
        assert change is not None
        try:
            vs.announce_verdict_change(vs.validations_path_for(proof), change,
                                       device=Unreachable())
        except OSError:
            pass
        else:
            raise AssertionError("the injected device must actually fail — else this proves nothing")
        # ...and the door still seals, swallowing it.
        vs.persist_validation(dict(v, verdict="red"), proof_path=proof,
                              trouble_device=Unreachable())
        assert vs.read_validations(proof)[-1]["verdict"] == "red", (
            "an unreachable trouble store must not cost us the new measurement")


def test_a_FIXTURE_seal_under_the_TEMP_ROOT_announces_NOTHING():
    """Proofs and tester fixtures seal into tmpdirs by the dozen, and a verdict change inside a
    fixture is the fixture DOING ITS JOB. Announcing those would fill the trouble store with
    the noise of its own tests — the damped door's failure mode arriving by a different route.

    THE PREDICATE IS THE TEMP ROOT, NOT CLASS-SPACE, and the first draft had it the other way
    round. ``quorum.seal`` addresses human-proved concept-pieces that live in CairnCommons, so
    a class-space test would have silenced every review verdict that ever flipped — in the one
    half of this store that has no tester to catch it. This tooth exists at all because the
    narrower guard passed its own proofs and was still wrong.

    It is the reason every other tooth in this file can seal freely: it asserts that the
    default (uninjected) path is never taken for a temp address. Proved against the REAL
    default destination, read before and after — an injected device here would be proving
    the injection, not the guard.

    THE WITNESS MOVED WITH THE DOOR (ticket 9579a6f9cec6, 2026-09-07). The uninjected path
    used to write ``CairnCommons/troubles/``; it now emits into ``~/.cairn/logs/tester/0/``,
    so that is where a leak would land and that is what is read here.

    AND THE NON-VACUITY ARGUMENT HAD TO CHANGE WITH IT, which is the part worth reading.
    ``before == after`` passes trivially against an empty directory — the coin-toss green
    this file exists to refuse — and the old tooth bought its way out of that by leaning on
    the commons being git-tracked, so a clone guaranteed a population. A log home carries no
    such guarantee: it is instance-space, absent on a fresh machine, and the same assertion
    there would have been the leak-scan failure wearing the old tooth's clothes. So the
    control is now POSITIVE and self-establishing: the same change, announced through an
    injected temp world, must actually produce an emission. That proves the instrument can
    see a write at all, on this machine, this run — which is the thing a pre-populated
    directory was only ever standing in for."""
    real_home = Path(log_path("tester", 0, None))

    def _population() -> list[str]:
        if not real_home.exists():
            return []
        return sorted(p.name for p in real_home.glob("*.raise_trouble.json"))

    before = _population()
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        v = _sealable(proof)
        vs.persist_validation(dict(v, verdict="green"), proof_path=proof)
        vs.persist_validation(dict(v, verdict="red"), proof_path=proof)   # a real change
        assert vs.read_validations(proof)[-1]["verdict"] == "red"
    after = _population()
    assert before == after, (
        f"a tmpdir seal wrote into the real trouble lane: {sorted(set(after) - set(before))}")

    # THE POSITIVE CONTROL — see the docstring. Without it the assertion above is satisfied
    # by an instrument that cannot see anything.
    with tempfile.TemporaryDirectory() as tmp:
        proof = _fake_proof(tmp)
        v = _sealable(proof)
        change = vs.verdict_change(
            [dict(v, verdict="green", date="2026-08-01T00:00:00", caller="the-past")],
            dict(v, verdict="red"))
        assert change is not None
        vs.announce_verdict_change(vs.validations_path_for(proof), change,
                                   device=_raiser(tmp))
        assert len(_raised(tmp)) == 1, (
            "the witness reads nothing even when a change IS announced — the guard tooth "
            "above would pass by blindness")


def test_NO_SECOND_WRITER_EXISTS_IN_THE_CORPUS():
    """The layer that keeps the mode bit honest over time: the mode bit acts at RUNTIME, on a
    bypass that already happened. This one refuses the bypass at BUILD time — a module that
    writes a validations/ path and is not the store itself reds the corpus on arrival.

    Censused by the SHAPE OF USE, not by an identifier: what is scanned for is an open/write
    aimed at a ``validations/`` address, however it is spelled. A scan keyed on a constant's
    NAME misses every instance that wrote the path inline as a literal."""
    repo = Path(__file__).resolve().parents[4]
    store = (repo / "cairn" / "devices" / "tester" / "validation_store.py").resolve()
    offenders, scanned = [], 0
    for path in sorted(repo.glob("**/*.py")):
        if "__pycache__" in str(path) or path.resolve() == store:
            continue
        if "/proofs/" in str(path):
            continue          # a proof MUST be able to forge one — that is how it proves this
        src = path.read_text(encoding="utf-8", errors="replace")
        if "validations" not in src:
            continue
        scanned += 1
        for lineno, line in enumerate(src.splitlines(), 1):
            if "validations" not in line or line.lstrip().startswith("#"):
                continue
            if re.search(r'open\s*\([^)]*validations|json\.dump\s*\([^)]*validations', line):
                offenders.append(f"{path.relative_to(repo)}:{lineno}: {line.strip()}")
    assert scanned >= 3, f"only {scanned} file(s) mention validations — the scan lost its corpus"
    assert not offenders, (
        "a second writer to the validation record exists in the corpus — persist_validation is "
        "not the only path (Law 6):\n" + "\n".join(offenders))


def test_EVERY_VALIDATIONS_FILE_IN_THE_CORPUS_HOLDS_EXACTLY_ONE_RECORD():
    """THE CLAUSE-(3) CENSUS — the tooth that measures the WORLD rather than a fixture, over
    the exact property the collapse claims.

    ``persist_validation`` writes a one-element list, always. So a validations file holding two
    or more records is a write that did not come through this door — and unlike a hash link,
    that is not a number a bypassing hand can compute its way past: producing it requires doing
    the exact thing being watched for. This is strictly harder to fake than what it replaced.

    THE VACUOUS GREEN IS THE REAL RISK HERE, not the assertion: a corpus scan that passes
    because it found nothing looks identical to one that passed on the merits. So the
    population floor is asserted, and the check is first pointed at a known-bad fixture corpus
    and an empty one, and required to red on both."""
    repo = Path(__file__).resolve().parents[4]

    def multi_record(root: Path) -> tuple[list[str], int]:
        """-> (files holding more than one record, files read)."""
        bad, seen = [], 0
        for path in sorted(root.glob("**/validations/*.json")):
            if "__pycache__" in str(path):
                continue
            trail = vs.read_validations(path=str(path))
            if not trail:
                continue
            seen += 1
            if len(trail) > 1:
                bad.append(f"{path.relative_to(root).as_posix()}: {len(trail)} records")
        return bad, seen

    # (1) A KNOWN-BAD FIXTURE CORPUS — the check must find the planted one and name it.
    with tempfile.TemporaryDirectory() as tmp:
        good_proof = _fake_proof(os.path.join(tmp, "good"))
        bad_proof = _fake_proof(os.path.join(tmp, "bad"))
        for p in (good_proof, bad_proof):
            vs.persist_validation(_sealable(p), proof_path=p)
        planted = vs.validations_path_for(bad_proof)
        record = vs.read_validations(bad_proof)[0]
        os.chmod(planted, 0o644)
        with open(planted, "w", encoding="utf-8") as f:
            json.dump([record, record], f)          # the shape the door cannot write

        found, seen = multi_record(Path(tmp))
        assert seen == 2, f"the fixture corpus should hold 2 files, read {seen}"
        assert len(found) == 1 and "bad/" in found[0], (
            f"the census must find the planted file and name it: {found}")

    # (2) AN EMPTY CORPUS MUST NOT PASS. A glob that matched nothing is not evidence that
    # everything holds one record — it is evidence the scan lost its population, and the two
    # look exactly alike from the outside.
    with tempfile.TemporaryDirectory() as tmp:
        _, seen = multi_record(Path(tmp))
        assert seen == 0, "sanity: an empty tree holds no validations files"
        try:
            assert seen >= _CORPUS_FLOOR
        except AssertionError:
            pass
        else:
            raise AssertionError("an empty corpus passed the population floor — vacuous green")

    # (3) THE REAL CORPUS.
    found, seen = multi_record(repo)
    assert seen >= _CORPUS_FLOOR, (
        f"only {seen} validations file(s) read in class-space — the census lost its "
        f"population, and a census that passes by finding nothing proves nothing")
    assert not found, (
        "a validations file in class-space holds more than one record — a shape "
        "persist_validation cannot produce, so something wrote around the door:\n  "
        + "\n  ".join(found))
    print(f"    ({seen} validations files; every one holds exactly one current record)")


def test_CENSUS_INVARIANTS_over_the_real_corpus():
    """THE CENSUS TOOTH — asserts invariants over every proof in class-space, not snapshot values.

    The ticket's falsifier (proves_green clause i): the census asserts INVARIANTS rather than
    the snapshot value 6, because the number legitimately moves. Two invariants:

      (1) Every non-standing proof carries a non-empty ``why`` naming which of the four ways it
          failed (never_sealed, fingerprint_stale, red_seal, other). A standing() that refuses
          without saying why makes clearance.py's Unproven refusal uninvestigable.

      (2) Every standing proof has a non-None seal — standing is a subset of sealed. This is by
          design (standing() checks the seal's verdict and fingerprint), but the tooth asserts
          the output rather than trusting the design, because the whole ticket is about trusting
          outputs rather than designs.

    VACUOUS GREEN GUARD: the population floor catches a broken glob that finds nothing to check.
    An empty corpus passes both invariants trivially, which is why the floor is NOT vacuous."""
    from cairn.devices.tester.probes.proven_space_stays_populated import survey_the_corpus

    # (1) Run the census
    s = survey_the_corpus()
    total = s["total"]
    assert total >= _CORPUS_FLOOR, (
        f"only {total} proofs found in class-space — the census lost its population "
        f"(floor is {_CORPUS_FLOOR}), and invariants over nothing are vacuously true")

    # (2) Every non-standing proof carries a non-empty why
    for entry in s["not_proven"]:
        assert entry.get("why"), (
            f"proof {entry['proof']} is not standing but carries no why — "
            "standing() must explain every refusal")
        assert entry.get("category") in ("never_sealed", "fingerprint_stale", "red_seal", "other"), (
            f"proof {entry['proof']} has unrecognized category {entry.get('category')!r}")

    # (3) Every standing proof has a seal (standing subset of sealed)
    in_proven = s["in_proven"]
    not_proven_count = len(s["not_proven"])
    assert in_proven + not_proven_count == total, (
        f"census arithmetic: {in_proven} standing + {not_proven_count} not standing != {total} total")
    standing_proofs = total - not_proven_count
    assert standing_proofs == in_proven, (
        f"standing count mismatch: {standing_proofs} by subtraction vs {in_proven} by census")

    # (4) Verify standing subset of sealed by spot-checking via standing() directly
    all_proofs = sorted(_REPO_ROOT.glob("**/proofs/test_*.py"))
    all_proofs = [p for p in all_proofs if "__pycache__" not in str(p)]
    standing_with_no_seal = []
    for p in all_proofs:
        result = vs.standing(str(p))
        if result["proven"] and result["seal"] is None:
            standing_with_no_seal.append(os.path.relpath(p, _REPO_ROOT))
    assert not standing_with_no_seal, (
        "proofs standing without a seal — standing is not a subset of sealed:\n  "
        + "\n  ".join(standing_with_no_seal))

    print(f"    ({total} proofs censused; {in_proven} standing ({s['fraction']*100:.1f}%); "
          f"every non-standing carries a why; standing is subset of sealed)")


# ---------------------------------------------------------------------------------------
# THE IMPORT CLOSURE (ticket 675ab0daa171, 2026-09-08). Six teeth about the seal's SCOPE.
#
# WHAT THEY MEASURE, AND WHY THE CONTRAST IS INSIDE THE TOOTH RATHER THAN BESIDE IT: the
# claim is not "the closure recipe produces a hash" — any recipe does that, and a tooth
# asserting it would be green on a build that hashed the empty string. The claim is that
# the closure recipe DISCRIMINATES where the directory recipe could not: an edit to a file
# the proof never loads must leave one number still and move the other. So both numbers are
# taken across the same edit, in the same tooth, and both are asserted. A hollow build that
# quietly kept the directory walk fails on the first assertion; one that quietly hashed
# nothing at all fails on the second.
# ---------------------------------------------------------------------------------------

import contextlib  # noqa: E402


@contextlib.contextmanager
def _repo_root_is(root):
    """Point the store's notion of "the repo" at a fixture tree, for the length of a tooth.

    Closure entries are repo-relative BY DESIGN — a seal must survive the repo being checked
    out at a different path — so a closure tooth cannot run on files outside the repo without
    either writing into the real tree (which a proof may not do) or moving the root. Moving
    the root is the honest one: it is the module's own constant, and pointing it at a
    throwaway tree is what makes the files editable without touching anything real.
    """
    was = vs._REPO_ROOT
    vs._REPO_ROOT = str(root)
    try:
        yield
    finally:
        vs._REPO_ROOT = was


def _closure_fixture(tmp):
    """A component with a file the proof imports and one it does not — the whole question."""
    root = Path(tmp)
    comp = root / "comp"
    (comp / "proofs").mkdir(parents=True)
    (comp / "used.py").write_text("X = 1\n", encoding="utf-8")
    (comp / "unused.py").write_text("Y = 1\n", encoding="utf-8")
    proof = comp / "proofs" / "test_thing.py"
    proof.write_text("import comp.used\n", encoding="utf-8")
    return root, comp, proof, ["comp/proofs/test_thing.py", "comp/used.py"]


def test_an_edit_to_a_file_the_proof_never_IMPORTS_leaves_the_fingerprint_STILL():
    """THE HEART OF THE TICKET, and the contrast is asserted, not described.

    Measured 2026-09-05: one edit to ``transitions.py`` expired 60 of 154 seals. Measured
    2026-09-08, inside the voyage that built this: the 35 seals under ``tools/base`` were
    taken twice, ~22 minutes each, because a one-line edit to ONE PROOF FILE expired all 35
    — including the 34 proofs that cannot load it. The recipe was hashing every ``*.py``
    that shared a directory, which is a stand-in for "the code it proves" and not the thing.

    Both recipes are run across the same two edits. The unused edit must move the directory
    number and NOT the closure number — that is the fix. The used edit must move the closure
    number — that is the fix not having thrown the baby out: a seal that stops expiring when
    its own code changes is a false green, which Law 8 rates worse than a red.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root, comp, proof, closure = _closure_fixture(tmp)
        with _repo_root_is(root):
            closure_before = vs.source_fingerprint(str(proof), closure=closure)
            dir_before = vs.directory_fingerprint(str(comp))

            (comp / "unused.py").write_text("Y = 2\n", encoding="utf-8")
            assert vs.source_fingerprint(str(proof), closure=closure) == closure_before, (
                "an edit to a file the proof never imports MOVED the closure fingerprint — "
                "the seal is still coupled to its neighbours and the ticket bought nothing")
            assert vs.directory_fingerprint(str(comp)) != dir_before, (
                "the directory recipe did NOT move on that same edit — the contrast this "
                "tooth rests on is not there, so it is measuring nothing")

            (comp / "used.py").write_text("X = 2\n", encoding="utf-8")
            assert vs.source_fingerprint(str(proof), closure=closure) != closure_before, (
                "an edit to a file the proof DOES import left the closure fingerprint still "
                "— the seal would stand green over code it never measured (Law 8)")


def test_the_CLOSURE_names_only_repo_files_and_always_names_its_own_proof():
    """Falsifier from the chart's hypothesize berth, asserted directly.

    site-packages and ``~/.cairn`` move when the interpreter is upgraded or a log is written,
    not when this system changes; a seal that expired on a python patch release would teach a
    reader to ignore expiry. And the proof itself must always be in — ``runpy`` restores
    ``sys.modules['__main__']`` before ``atexit`` fires, so the one file the raw report is
    most likely to be missing is the one file the closure certainly must name.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root, comp, proof, _ = _closure_fixture(tmp)
        with _repo_root_is(root):
            raw = [str(comp / "used.py"), "/usr/lib/python3.11/json/__init__.py",
                   str(Path.home() / ".cairn" / "devices" / "x.py"),
                   "/usr/lib/python3/dist-packages/yaml/__init__.py"]
            got = vs.repo_relative_closure(raw, str(proof))
        assert got == ["comp/proofs/test_thing.py", "comp/used.py"], got
        assert not [g for g in got if g.startswith("..") or os.path.isabs(g)], (
            f"a path outside the repo survived the filter: {got}")


def test_a_file_that_VANISHED_from_the_closure_MOVES_the_digest_rather_than_raising():
    """A deletion is the loudest kind of change, and it must not arrive as an exception.

    Three callers re-take this fingerprint — ``standing`` here, ``component_color`` in the
    build inspector, ``_fingerprint_stale`` in proof_coverage — and a raise inside any of
    them turns "this seal expired" into "the inspector crashed". The seal must expire; the
    reader must keep reading.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root, comp, proof, closure = _closure_fixture(tmp)
        with _repo_root_is(root):
            before = vs.source_fingerprint(str(proof), closure=closure)
            (comp / "used.py").unlink()
            after = vs.source_fingerprint(str(proof), closure=closure)
        assert after != before, "a deleted file left the fingerprint still — it is unnoticed"


def test_a_closure_that_does_not_name_THIS_proof_is_DISCARDED_not_compared():
    """The pair must move together, and when it has not, the directory recipe answers.

    ``source_fingerprint`` and ``fingerprint_closure`` are two halves of one statement. A
    hand — or a fixture — that re-points one at a different component and leaves the other
    behind produces a seal that compares this proof against somebody else's files, silently.
    THIS IS NOT HYPOTHETICAL: this file's own ``_sealable`` did exactly that, and the seal
    it built read expired for a reason no one could have explained from the record. Since
    every real closure names its own proof, one that does not is provably not this proof's,
    and the answer is the conservative recipe rather than a comparison against the wrong tree.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root, comp, proof, _ = _closure_fixture(tmp)
        with _repo_root_is(root):
            foreign = {"evidence": {"fingerprint_closure": ["comp/used.py"]}}
            assert vs.sealed_fingerprint_now(str(proof), foreign) == \
                vs.directory_fingerprint(str(comp)), (
                    "a closure that never names this proof was used to judge it — the seal "
                    "is being compared against files it has no relationship to")


def test_a_proof_OUTSIDE_the_repo_SEALS_no_closure_rather_than_an_EMPTY_one():
    """THE TWO ENDS MUST AGREE ABOUT THE RECIPE, and for one afternoon they did not.

    The re-check discards a closure that does not name its own proof (the tooth above). The
    seal-taking end had no such guard, on the reasoning that ``repo_relative_closure`` unions
    the proof in unconditionally — it does, and then drops it again, because the filter keeps
    only files under this repo and a proof run from a fixture directory is not one. So a
    stand-in proof under ``/tmp`` sealed a closure of ZERO files, whose sha256 is the sha256
    of no input at all, and the re-check then answered under the DIRECTORY recipe and read a
    mismatch. Measured 2026-09-08 by ``test_tester.py``'s sink tooth: a green proof that had
    just been sealed read expired, against code that had not moved.

    A false red is the same defect as a false green pointed the other way — worse here,
    because it is unattributable: nothing in the record says which recipe produced which
    number. The guard is the same predicate at both ends, which is the only way two ends
    cannot drift apart (Law 1).
    """
    from cairn.devices.tester.device import _read_closure
    with tempfile.TemporaryDirectory() as tmp:
        outside = Path(tmp) / "somecomp" / "proofs" / "test_thing.py"
        outside.parent.mkdir(parents=True)
        outside.write_text("# a proof the repo has never heard of\n", encoding="utf-8")
        report = Path(tmp) / "closure.json"
        report.write_text(json.dumps([str(outside)]), encoding="utf-8")

        assert _read_closure(str(report), str(outside)) is None, (
            "a proof outside the repo sealed a closure — and an empty closure digests to the "
            "hash of nothing, which no re-check can ever reproduce")

    # ...and the inside case is unharmed: a real proof still reports a real closure naming
    # itself. Asserting only the None would pass on a guard that returned None for everything.
    with tempfile.TemporaryDirectory() as tmp:
        root, comp, proof, _ = _closure_fixture(tmp)
        with _repo_root_is(root):
            report = Path(tmp) / "closure.json"
            report.write_text(json.dumps([str(proof), str(comp / "used.py")]),
                              encoding="utf-8")
            got = _read_closure(str(report), str(proof))
            assert got and vs.repo_relative_closure([], str(proof))[0] in got, (
                f"a real closure must survive the guard and name its own proof: {got}")


def test_a_PRE_CLOSURE_seal_is_still_re_checked_the_way_it_was_TAKEN():
    """The two recipes are never mixed, and the older one is not deprecated.

    Every seal in the corpus on the day this shipped was taken over a component directory.
    Asking the new question of an old seal would expire all of them at once and call it
    drift — a corpus-wide false red, which is the same defect as a false green pointed the
    other way. Which recipe applies is a property of the SEAL, never of the reader.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root, comp, proof, _ = _closure_fixture(tmp)
        with _repo_root_is(root):
            old_seal = {"evidence": {"source_fingerprint": "irrelevant"}}
            assert vs.closure_of(old_seal) is None, "a seal with no closure must read None"
            assert vs.sealed_fingerprint_now(str(proof), old_seal) == \
                vs.directory_fingerprint(str(comp)), (
                    "a pre-closure seal was re-checked under the closure recipe — every seal "
                    "in the corpus would read stale at once")


def test_the_RUNNER_actually_REPORTS_a_closure_end_to_end():
    """The instrument, fired for real — the half no unit tooth can reach.

    Everything above measures the recipe over a closure handed to it. This measures that a
    closure ARRIVES at all: the wrapper runs the subject the way ``python <proof>`` does,
    reads ``sys.modules`` at exit, and the seal carries the result. The named risk is that
    the wrapper changes the reading — so the fixture's verdict is asserted too, because an
    instrument that turns a green proof red has not measured the proof.
    """
    record = TesterDevice().run_proof(_GREEN_FIXTURE, sink="none", isolation="none")
    assert record["verdict"] == "green", (
        f"the closure wrapper changed a green fixture's verdict: {record['evidence']}")
    closure = record["evidence"].get("fingerprint_closure")
    assert isinstance(closure, list) and closure, (
        f"no closure came back from a real run: {record['evidence'].get('fingerprint_closure_absent')}")
    mine = os.path.relpath(str(_GREEN_FIXTURE), str(_REPO_ROOT)).replace(os.sep, "/")
    assert mine in closure, f"the closure does not name the proof it is about: {closure}"
    assert all(not c.startswith("..") and c.endswith(".py") for c in closure), closure
    assert record["evidence"]["source_fingerprint"] == vs.source_fingerprint(
        str(_GREEN_FIXTURE), closure=closure), (
        "the sealed fingerprint is not the hash of the closure the seal records — the two "
        "halves of the pair disagree at the moment they are written")


def _main() -> int:
    # THE ROSTER IS DERIVED, NOT TYPED. It was a hand-maintained list, and the 2026-08-13
    # sweep walked straight into what that costs: two teeth were added and neither ran,
    # and the file printed the same triumphant line it prints when everything runs. A
    # check nobody listed is a check that did not run, which is the exact silence the
    # proof-record ruling names — so the list is now the module's own declaration order.
    checks = [v for k, v in globals().items()
              if k.startswith("test_") and callable(v)]
    # THE FLOOR IS THE COUNT, NOT THE COUNT MINUS SLACK. It was written 13 against 14
    # declared teeth — off by one, from a hand's miscount rather than a rule — and a floor
    # one below the roster is a floor with room for exactly the disappearance it exists to
    # catch. Raised to 14 the moment the criterion's own instrument measured the gap.
    assert len(checks) >= 22, (
        "the derived roster collapsed — teeth are being counted by a broken rule, and a "
        f"roster that shrinks silently is the defect it replaced: {len(checks)}")
    for check in checks:
        check()
        print(f"  PASS  {check.__name__}")
    print("green — validation_store: one current record beside its proof, drift refused, "
          "a changed verdict announced before the replace")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
