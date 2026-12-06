"""Proofs for the exemption sieve (every_exemption_cites_a_ruling_or_an_impossibility).

Each tooth is aimed at a clause of the ticket's falsifier, and each is written
against a DELIBERATELY BROKEN set so the instrument is shown capable of failing
before it is trusted on the real one (Law 8 — a hollow green is worse than a red,
because a red is distrusted by construction and a false green gets leaned on).

A hollow implementation that always returned [] would fail teeth 1 through 7.
A set that had been narrowed would fail tooth 4. A set that certified itself
against code that had moved underneath would fail tooth 7.

Provenance: ticket 892a0f9cd925-an-exemption-cites-a-ruling-or-an-impossibility,
discharging ruling 2026-09-10-exemption-reasons-are-not-rulings.
"""

import json
import os
import tempfile
from pathlib import Path

from cairn.tools.scratch.scratch import scratch_dir
from cairn.tools.inspect_wire.inspect_wire import ask


def _sieve_or_none(name):
    """The inspector's sieve ``name`` asked over the bus (RULE 1, ticket 149b9a1ab9c4), or None
    when the live inspector registers none by that name."""
    if name not in ask("sieve_names"):
        return None
    return lambda *a, **k: ask("run_sieve", name, *a, **k)

# THE SAME LESSON, TAKEN AGAIN FOR justification.py (measured 2026-09-14 under ticket
# 9adc6fddf185): justification imports `answered_question` from corrosion/citation at ITS
# module load, so reverting citation.py made a from-import of justification crash this
# proof before its first tooth — UNRAN, not red. Resolved at call time, a subject that
# cannot load is a standing red on every tooth that reaches for it.
_JUSTIFICATION_GONE = None
try:
    from cairn.machines.exemptions.justification import justification_lack, LEGAL_KINDS
except Exception as _exc:  # noqa: BLE001 — the reverted world is the case this handles
    _JUSTIFICATION_GONE = repr(_exc)

    def justification_lack(entry):
        return f"the justification module does not load: {_JUSTIFICATION_GONE}"
    LEGAL_KINDS = ()

_SIEVE_NAME = "every_exemption_cites_a_ruling_or_an_impossibility"

# THE SUBJECT IS RESOLVED AT CALL TIME, NOT BOUND AT IMPORT.
# A proof must survive its subject being taken away. Binding the sieve with a
# from-import made the whole module unimportable the moment the hollow runner
# reverted inspector.py, so it printed NO teeth at all and the reading came back
# "unreadable" rather than "ok" or "HOLLOW" — the instrument could not say whether
# any tooth checks that file. Measured 2026-09-10, and the runner said so itself.
_GONE = [{"about": "the inspector defines no exemption sieve at all",
          "expected": True, "actual": False, "compare": "exact",
          "method": _SIEVE_NAME, "component": "exemptions",
          "values": {"lack": "the live inspector module has no attribute " + _SIEVE_NAME}}]


def SIEVE(row, comp_dir):
    """The sieve as the live inspector currently holds it — or a standing red."""
    fn = _sieve_or_none(_SIEVE_NAME)
    return _GONE if fn is None else fn(row, comp_dir)

PASS = 0
FAIL = 0

REPO = Path(__file__).resolve().parents[4]
REAL_SET = REPO / "cairn" / "machines" / "exemptions" / "exemption_set.json"

# THE CLAUSE KEYS THE GATE ASKS FOR ARE DERIVED FROM THE FALSIFIER, NOT CHOSEN HERE.
# proof_coverage.clauses() reads the ticket's falsifier for (1)(2)(3) or (a)(b)(c)
# markers and falls back to the single clause "all" when it finds none. This ticket's
# falsifier is unnumbered prose, so the gate asks for exactly one key, "all" — and the
# twelve descriptive keys below, which read as thorough coverage, answered a question
# nobody asks. Measured 2026-09-10: the PROVED crossing refused with "clause (all) is
# undeclared" against a map declaring twelve clauses. The descriptive keys stay because
# the hollow runner reads every declared tooth name and uses them to attribute a
# reversion to a file; "all" is what the clearance gate joins on, and it names the
# content tooth because that is the one aimed at the falsifier's subject rather than at
# the sieve's logic.
PROVES = {
    "d2e3a92e6b2d": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "892a0f9cd925": {
        "all": "test_THE_LIVE_SET_CARRIES_THE_SEVEN_MEASURED_SITES",
        "the set exists and is read": "test_AN_ABSENT_SET_REDS",
        "the set is readable": "test_AN_UNREADABLE_SET_REDS",
        "the set is non-empty": "test_AN_EMPTY_SET_REDS",
        "narrowing fires the check on itself": "test_A_SET_THAT_DROPPED_ITS_OWN_ENTRY_REDS",
        "a ruling kind's decision id must resolve": "test_A_RULING_THAT_DOES_NOT_RESOLVE_REDS",
        "a no-other-way kind must state something": "test_AN_EMPTY_IMPOSSIBILITY_REDS",
        "the reason is anchored in the code": "test_A_SYMBOL_THAT_MOVED_REDS",
        "the live set carries every measured site": "test_THE_LIVE_SET_CARRIES_THE_SEVEN_MEASURED_SITES",
        "the component carries its own why": "test_THE_COMPONENT_SAYS_WHAT_IT_IS",
        "the sieve is registered and fires": "test_THE_SIEVE_IS_REGISTERED_AND_IN_THE_NEST",
        "nothing here reaches an inference host": "test_NOTHING_IN_THE_CLOSURE_REACHES_AN_LLM",
        "the watch probe is armed and can fire": "test_THE_WATCH_PROBE_IS_ARMED_AND_CAN_FIRE",
    },
    # ticket 9adc6fddf185 clause 5: an ANSWERED question is same-act evidence; an open
    # one and a cite of neither still red. The triple tooth below reds if the kind is
    # narrowed back to the pair.
    "9adc6fddf185": {
        "5": "test_AN_ANSWERED_QUESTION_IS_EVIDENCE_AND_AN_OPEN_ONE_IS_NOT",
    },
}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
# ticket d2e3a92e6b2d adds what the shared reader (cairn/tools/proof_reads) found undeclared.
SCANS = ["cairn/machines/exemptions/exemption_set.json", "cairn/machines/exemptions/intention+why.json"]


def _check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("  ok   %s" % name)
    else:
        FAIL += 1
        print("  FAIL %s  %s" % (name, detail))


def _lacks(out):
    """The `lack` strings a sieve run produced.

    A finding carries its detail under `values`, not at the top level — reading
    it at the top level is how a tooth quietly stops discriminating, because
    `f.get("lack")` is None for EVERY finding and the `any(...)` is then False
    whether the sieve redded correctly or not at all.
    """
    return [str((f.get("values") or {}).get("lack", "")) for f in out]


def _component(exemptions, *, write=True, raw=None):
    """A temporary repo-like tree holding an exemptions component."""
    root = scratch_dir("exemptions_")
    (root / ".git").mkdir(exist_ok=True)
    comp = root / "cairn" / "machines" / "exemptions"
    comp.mkdir(parents=True, exist_ok=True)
    if raw is not None:
        (comp / "exemption_set.json").write_text(raw, encoding="utf-8")
    elif write:
        (comp / "exemption_set.json").write_text(
            json.dumps({"schema_version": "exemption-set-v1",
                        "exemptions": exemptions}, indent=1), encoding="utf-8")
    return root, comp


def _self_entry(comp_rel="cairn/machines/exemptions/exemption_set.json"):
    return {"id": "self", "path": comp_rel, "description": "the set itself",
            "kind": "set", "justification_kind": "no-other-way",
            "evidence": "nothing discovers an exemption nobody entered",
            "symbol": "exemptions"}


ROW = {"component": "exemptions"}


def test_AN_ABSENT_SET_REDS():
    _root, comp = _component(None, write=False)
    out = SIEVE(ROW, comp)
    _check("an absent set reds", len(out) == 1, out)


def test_AN_UNREADABLE_SET_REDS():
    _root, comp = _component(None, raw="{not json at all")
    out = SIEVE(ROW, comp)
    _check("an unreadable set reds", len(out) == 1, out)


def test_AN_EMPTY_SET_REDS():
    _root, comp = _component([])
    out = SIEVE(ROW, comp)
    _check("an empty set reds", len(out) == 1, out)


def test_A_SET_THAT_DROPPED_ITS_OWN_ENTRY_REDS():
    entry = {"id": "somewhere-else", "path": "cairn/tools/base/transitions.py",
             "description": "x", "kind": "roster",
             "justification_kind": "no-other-way", "evidence": "because",
             "symbol": "_EXEMPT_ROSTER"}
    root, comp = _component([entry])
    (root / "cairn" / "tools" / "base").mkdir(parents=True, exist_ok=True)
    (root / "cairn" / "tools" / "base" / "transitions.py").write_text(
        "_EXEMPT_ROSTER = frozenset()\n", encoding="utf-8")
    out = SIEVE(ROW, comp)
    _check("a set that dropped its own entry reds",
           any("self-membership" in n for n in _lacks(out)), out)


def test_A_RULING_THAT_DOES_NOT_RESOLVE_REDS():
    entry = {"id": "cites-a-ghost", "path": "cairn/machines/exemptions/exemption_set.json",
             "description": "x", "kind": "sieve-scope",
             "justification_kind": "ruling",
             "evidence": "2099-01-01-a-ruling-that-was-never-made",
             "symbol": "exemptions"}
    _root, comp = _component([entry])
    out = SIEVE(ROW, comp)
    _check("a ruling kind naming an unresolvable decision reds",
           any("does not resolve" in n for n in _lacks(out)), out)
    lack = justification_lack(entry)
    _check("and the resolver says why, not just no",
           "no decision file" in lack, lack)


def test_AN_ANSWERED_QUESTION_IS_EVIDENCE_AND_AN_OPEN_ONE_IS_NOT():
    """Ticket 9adc6fddf185: the question lane replaced rulings as the decision's record.
    Over a scratch questions store (CAIRN_QUESTIONS_DIR is read at call time by the
    citation module): an answered question resolves as evidence, an unanswered one is
    the decision still owed, and a kind that is neither is refused as before."""
    import json as _json
    with tempfile.TemporaryDirectory() as d:
        qdir = Path(d)
        (qdir / "open-aaaaaaaaaaaa.json").write_text(_json.dumps(
            {"id": "open-aaaaaaaaaaaa", "ticket": "t", "question": "x?", "resolved": True,
             "answer": "yes", "answered_by": "Akien"}))
        (qdir / "open-bbbbbbbbbbbb.json").write_text(_json.dumps(
            {"id": "open-bbbbbbbbbbbb", "ticket": "t", "question": "y?", "resolved": False,
             "answer": None}))
        old = os.environ.get("CAIRN_QUESTIONS_DIR")
        os.environ["CAIRN_QUESTIONS_DIR"] = str(qdir)
        try:
            base = {"id": "q-site", "path": "cairn/machines/exemptions/exemption_set.json",
                    "description": "x", "kind": "sieve-scope", "symbol": "exemptions"}
            answered = justification_lack(dict(base, justification_kind="question",
                                               evidence="open-aaaaaaaaaaaa"))
            opened = justification_lack(dict(base, justification_kind="question",
                                             evidence="open-bbbbbbbbbbbb"))
            neither = justification_lack(dict(base, justification_kind="neither", evidence="x"))
        finally:
            if old is None:
                os.environ.pop("CAIRN_QUESTIONS_DIR", None)
            else:
                os.environ["CAIRN_QUESTIONS_DIR"] = old
    _check("test_AN_ANSWERED_QUESTION_IS_EVIDENCE_AND_AN_OPEN_ONE_IS_NOT",
           answered == "" and "still open" in opened and "must be one of" in neither,
           (answered, opened, neither))


def test_AN_EMPTY_IMPOSSIBILITY_REDS():
    for bad in ("", "   ", None):
        entry = {"id": "says-nothing", "path": "cairn/machines/exemptions/exemption_set.json",
                 "description": "x", "kind": "sieve-scope",
                 "justification_kind": "no-other-way", "evidence": bad,
                 "symbol": "exemptions"}
        _root, comp = _component([entry])
        out = SIEVE(ROW, comp)
        _check("an empty impossibility (%r) reds" % bad,
               any("evidence is missing or empty" in n for n in _lacks(out)), out)
    entry = {"id": "no-kind", "path": "cairn/machines/exemptions/exemption_set.json",
             "description": "x", "kind": "sieve-scope",
             "justification_kind": "because I said so", "evidence": "words",
             "symbol": "exemptions"}
    _root, comp = _component([entry])
    out = SIEVE(ROW, comp)
    _check("an illegal justification_kind reds",
           any("must be one of" in n for n in _lacks(out)), out)
    # Three since 2026-09-14 (ticket 9adc6fddf185): an ANSWERED question in the inbox lane
    # is same-act evidence, the shape that replaced rulings; the pair became a triple.
    _check("and the three legal kinds are the declared triple",
           set(LEGAL_KINDS) == {"ruling", "question", "no-other-way"}, LEGAL_KINDS)


def test_A_SYMBOL_THAT_MOVED_REDS():
    """THE ANCHOR TOOTH — the one that stops the set certifying itself.

    A set an author wrote and a sieve the same author wrote will agree with each
    other forever. The symbol is what makes them both answerable to the code:
    rename the exempting construct, leave the reason untouched, and the entry
    must red.
    """
    entry = {"id": "anchored", "path": "cairn/tools/base/transitions.py",
             "description": "x", "kind": "roster",
             "justification_kind": "no-other-way", "evidence": "because",
             "symbol": "_EXEMPT_ROSTER: frozenset[str]"}
    root, comp = _component([entry, _self_entry()])
    base = root / "cairn" / "tools" / "base"
    base.mkdir(parents=True, exist_ok=True)
    target = base / "transitions.py"

    target.write_text("_EXEMPT_ROSTER: frozenset[str] = frozenset()\n", encoding="utf-8")
    _check("an anchored entry passes while the symbol is there", SIEVE(ROW, comp) == [],
           SIEVE(ROW, comp))

    target.write_text("_TICKET_WAIVER: frozenset[str] = frozenset()\n", encoding="utf-8")
    out = SIEVE(ROW, comp)
    _check("and reds the moment the construct is renamed",
           any("declared symbol does not appear" in n for n in _lacks(out)), out)

    target.unlink()
    out = SIEVE(ROW, comp)
    _check("and reds when the site is gone entirely",
           any("no longer resolves" in n for n in _lacks(out)), out)


def test_THE_LIVE_SET_CARRIES_THE_SEVEN_MEASURED_SITES():
    """THE CONTENT TOOTH — aimed at the set itself, not only at the sieve.

    exemption_set.json is data, and a proof that only exercised the sieve's logic
    would let the set be reverted with every tooth still green. That is the
    measured hollow shape from ticket 4c022c44de53, and this tooth is what keeps
    it off this build.
    """
    _check("the live set exists", REAL_SET.is_file(), REAL_SET)
    if not REAL_SET.is_file():
        return
    s = json.loads(REAL_SET.read_text(encoding="utf-8"))
    ex = s.get("exemptions") or []
    # 2026-10-02 (ticket 56d1aff4455e): RULE 1 retired build_inspector's db_domain exemption
    # (db_domain's client is a published tool, so no device is exempt) and its entry left
    # with the construct; the intent gate's 'none, because' exemption in the same file,
    # masked until then by that entry's path, took its place. The tooth keeps its name:
    # PROVES keys address it, and a renamed address silently drops the coverage on it.
    # 2026-10-05 (ticket f5a344e6c629): Akien's answer to open-10941757e6b7 admitted
    # cairn/tools/bus_client/remote.py to the inference sole-path rule at its three seats, and
    # each seat is an entry (inspector.py's second; test_host.py's and test_import_sieve.py's new).
    # 2026-11-05 (ticket 5183005fa134): Akien's answer to open-06cfefbe745e (box to box is
    # pinned TLS in the bus) admitted cairn/tools/bus_client/tls.py and the bus TCP proof at
    # the same three seats: six entries, two per seat, at sites the set already names.
    # 2026-11-10 (ticket 3751ba501581): 3ff3ae16b2b9's depth proof is a fourth seat of the same
    # rule, and its three file admissions are entered there under the same two questions.
    _check("the live set carries 20 entries — 19 measured sites plus itself",
           len(ex) == 20, len(ex))
    want = {
        "cairn/machines/exemptions/exemption_set.json",
        "cairn/devices/codemother/machines/build_inspector/inspector.py",
        "cairn/devices/inferenceproxy/proofs/test_host.py",
        "cairn/tools/import_sieve/proofs/test_import_sieve.py",
        "cairn/tools/import_sieve/proofs/test_an_admission_holds_at_any_depth.py",
        "cairn/tools/base/address_rule.py",
        "cairn/tools/base/transitions.py",
        "cairn/tools/base/watchme_spec.py",
        "cairn/tools/bus_client/probes/a_client_reaches_and_never_beats.py",
        "cairn/devices/tester/hollow.py",
    }
    got = {e.get("path") for e in ex}
    _check("every measured site is in the set", want <= got, sorted(want - got))
    _check("every entry declares a legal justification_kind",
           all(e.get("justification_kind") in LEGAL_KINDS for e in ex),
           [e.get("id") for e in ex if e.get("justification_kind") not in LEGAL_KINDS])
    _check("every entry's declared justification resolves against the live corpus",
           all(justification_lack(e) == "" for e in ex),
           [(e.get("id"), justification_lack(e)) for e in ex if justification_lack(e)])
    _check("the live set reads green through the sieve",
           SIEVE(ROW, REAL_SET.parent) == [], SIEVE(ROW, REAL_SET.parent))


def _charter_row() -> dict:
    """The census row shape the charter-bearing sieves read."""
    return {"component": "exemptions",
            "dir": "cairn/machines/exemptions",
            "charter_on_disk": (REPO / "cairn" / "machines" / "exemptions"
                                / "intention+why.json").is_file(),
            "proofs": 1, "validations": [], "devices": [], "emit_sites": []}


def test_THE_COMPONENT_SAYS_WHAT_IT_IS():
    """The charter and the package docstring — the two files that carry the WHY.

    Neither is code, and a build that shipped the sieve and the set without them
    would pass every other tooth here. That is exactly the shape Law 5 forbids:
    a component without an intention doesn't run, and a reader arriving cold at
    this directory would have the machinery and none of the reason for it.

    Measured 2026-09-10: with intention+why.json removed the hollow runner read
    HOLLOW, because no declared tooth noticed. With __init__.py removed the
    package still imports (Python treats the directory as a namespace package)
    and its ONLY measurable consequence is that the docstring — the definition of
    what an exemption IS — is gone and the package's __file__ reads None. This
    tooth claims exactly that much and no more.
    """
    import importlib
    import cairn.machines.exemptions as E
    E = importlib.reload(E)
    _check("the package is a real package, not a namespace", E.__file__ is not None, E.__file__)
    doc = (E.__doc__ or "").strip()
    _check("and it says what an exemption is", "declines to run" in doc, doc[:80])

    charter = REPO / "cairn" / "machines" / "exemptions" / "intention+why.json"
    _check("the charter is on disk", charter.is_file(), charter)
    if not charter.is_file():
        return
    try:
        c = json.loads(charter.read_text(encoding="utf-8"))
    except Exception as exc:
        _check("the charter parses", False, exc)
        return
    _check("the charter parses", True)
    # THE REQUIRED FIELDS ARE NOT A LIST I KEEP HERE — they are whatever the
    # charter-bearing sieves demand, and a hand-copied list drifts from them
    # silently. Measured 2026-09-10: my first draft of this tooth demanded
    # `how_it_learns` and the sieve reads `learns`, so the tooth redded a charter
    # the inspector reads green. Ask the inspector instead of remembering.
    charter_sieves = ("charter_on_disk", "learning_declared", "durable_state_declared",
                      "claim_provenance", "runtime_role_declared", "gated_by_declared")
    for name in charter_sieves:
        fn = _sieve_or_none(name)
        _check("the inspector's %s is satisfied" % name,
               fn is not None and fn(_charter_row(), charter.parent) == [],
               None if fn is None else fn(_charter_row(), charter.parent))


def test_THE_SIEVE_IS_REGISTERED_AND_IN_THE_NEST():
    name = "every_exemption_cites_a_ruling_or_an_impossibility"
    names_ = ask("sieve_names")
    _check("the sieve is in SIEVES", name in names_, names_[:3])
    nest = ask("the_nest")
    in_nest = any(name in names for _phase, names in nest)
    _check("the sieve is assembled into the nest", in_nest, nest)
    _check("it fires only for the exemptions component",
           SIEVE({"component": "corrosion"}, REAL_SET.parent) == [])


def test_NOTHING_IN_THE_CLOSURE_REACHES_AN_LLM():
    """Akien's standing rule: nothing in an inspector or a gate may be an LLM."""
    import cairn.machines.exemptions.justification as J
    banned = ("inferenceproxy", "anthropic", "openai", "hex.local", "claude")
    for mod in (J,):
        text = Path(mod.__file__).read_text(encoding="utf-8")
        # the word 'claude' appears in prose nowhere here; an IMPORT is what matters
        hits = [b for b in banned
                if ("import %s" % b) in text or ("from %s" % b) in text]
        _check("%s imports no inference path" % Path(mod.__file__).name,
               not hits, hits)
    names_ = ask("sieve_names")
    _check("the sieve is registered under its own name", _SIEVE_NAME in names_, names_[:3])
    if _SIEVE_NAME not in names_:
        return
    # that the def stands in the inspector's own source is a fact about codemother, so it is
    # proven at her address (ticket 93fa3e3a6199): cairn/devices/codemother/machines/build_inspector/proofs/test_the_inspectors_own_source_answers_what_outside_proofs_asked.py,
    # the_exemption_sieve_def_stands_in_the_inspector


def test_THE_WATCH_PROBE_IS_ARMED_AND_CAN_FIRE():
    """A probe that has never been shown to fire is a green light with no bulb.

    The trigger is exercised against a corpus that HAS an untriaged site, so the
    'no untriaged sites' reading this probe gives today is a measurement rather
    than a property of a predicate that cannot say anything else.
    """
    from cairn.tools.base.probe import Probe
    import cairn.machines.exemptions.probes.\
        every_exemption_cites_a_ruling_or_an_impossibility as W

    _check("PROBE is a frozen Probe", isinstance(W.PROBE, Probe), type(W.PROBE))
    _check("it carries a carry and an enough",
           callable(W.PROBE.carry) and callable(W.PROBE.enough))
    _check("and a why that says what silence would mean",
           len(W.PROBE.why or "") > 40, W.PROBE.why)

    ctx = {}
    quiet = W._trigger(None, ctx)
    _check("it is quiet over today's corpus", quiet is False, ctx.get("untriaged"))
    _check("because every swept site is declared or acknowledged",
           ctx["swept_sites"] > 0 and ctx["declared_sites"] > 0, ctx)
    _check("and its quiet carry still reports both counts",
           W._carry(ctx)["declared_sites"] == ctx["declared_sites"])

    # THE FIRING TOOTH — an exemption-shaped construct nobody entered.
    real_ack = W._ACKNOWLEDGED
    try:
        W._ACKNOWLEDGED = {}          # the acknowledged non-site becomes untriaged
        loud = {}
        _check("it fires the moment a site is neither declared nor acknowledged",
               W._trigger(None, loud) is True, loud.get("untriaged"))
        body = W._carry(loud)
        _check("and names the offending path in what it carries",
               any("clearance_actually_gates" in u for u in body["untriaged"]),
               body["untriaged"])
        _check("and its finding says which of the two things went wrong",
               "fallen behind" in body["finding"], body["finding"])
    finally:
        W._ACKNOWLEDGED = real_ack

    _check("and it is quiet again once the acknowledgement is restored",
           W._trigger(None, {}) is False)
    _check("enough never clears — the corpus never stops growing sites",
           W._enough({}) is False)


def main():
    global FAIL
    # EACH FUNCTION PRINTS ITS OWN NAME AS A TOOTH, and the readable sentences stay.
    # The PROVES map declares teeth by FUNCTION NAME, and the tester's parser prefers a
    # test_-anchored identifier over the sentence on the same line — so a proof that prints
    # only sentences declares eleven teeth that can never be matched against anything it
    # printed. Measured 2026-09-10: the hollow runner read 36 teeth that ran and 0 of 11
    # declared as green, and refused to attribute any reversion to any file. The sentences
    # are what a human reads; the identifier is what the instrument reads.
    for fn in (test_AN_ABSENT_SET_REDS,
               test_AN_UNREADABLE_SET_REDS,
               test_AN_EMPTY_SET_REDS,
               test_A_SET_THAT_DROPPED_ITS_OWN_ENTRY_REDS,
               test_A_RULING_THAT_DOES_NOT_RESOLVE_REDS,
               test_AN_ANSWERED_QUESTION_IS_EVIDENCE_AND_AN_OPEN_ONE_IS_NOT,
               test_AN_EMPTY_IMPOSSIBILITY_REDS,
               test_A_SYMBOL_THAT_MOVED_REDS,
               test_THE_LIVE_SET_CARRIES_THE_SEVEN_MEASURED_SITES,
               test_THE_COMPONENT_SAYS_WHAT_IT_IS,
               test_THE_SIEVE_IS_REGISTERED_AND_IN_THE_NEST,
               test_NOTHING_IN_THE_CLOSURE_REACHES_AN_LLM,
               test_THE_WATCH_PROBE_IS_ARMED_AND_CAN_FIRE):
        print(fn.__name__)
        before = FAIL
        # A CRASH IS A RED TOOTH, NOT A SILENT EXIT. When the hollow runner takes a
        # file away, the tooth that depended on it must SAY SO and the rest must
        # still run — a traceback out of main() prints no further teeth and the
        # reading comes back unreadable for every file at once.
        try:
            fn()
        except Exception as exc:
            FAIL += 1
            print("  FAIL %s raised %s: %s" % (fn.__name__, type(exc).__name__, exc))
        print("  %s   %s" % ("ok  " if FAIL == before else "FAIL", fn.__name__))
    print("\n%d passed, %d failed" % (PASS, FAIL))
    return 1 if FAIL else 0


def test_it_declares_every_file_it_reads_as_text():
    """Ticket d2e3a92e6b2d clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal. Read through the one shared reader,
    cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket d2e3a92e6b2d clause 2: every file this proof declares it reads lies in its own component,
    cairn/machines/exemptions/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("cairn/machines/exemptions/")]
    assert outside == [], f"declared reads outside cairn/machines/exemptions/: {outside}"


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
