"""verdict — the answer a voyage owes its chart (ticket proved-answers-the-chart).

The chart chain ends at validate: what DONE means, measured. This module is the
other side of that promise — the v0 VERDICT ARTIFACT a voyage writes after
running those criteria, and the ONE validator both consumers compose:

  - the EXIT GATE (build_inspector.proved_answers_the_chart, called from the emit
    chokepoint's PROVED entry) shape-checks the artifact before a claimed ticket
    may close;
  - the DEPOSIT FACE (skills.chart.live's verdict- branch) re-validates the same
    artifact before its dispositions become the hypothesize tree's memory of
    what killed which.

One implementation, two mouths — a door and a gate that disagreed on a single
artifact would be the two-mouths defect measured on the first crossing.

TREE-FREE BY CONSTRUCTION: like cairn.devices.codemother.machines.orient.orient (the wire's standing
condition, pinned transitively by the inspector-nexus proof), this module
imports no tree machinery — the fire path from the chokepoint through the
inspector into here can never reach the trees or the db. A verdict is always
hardware. The deposit face therefore lives on the tree side (live.py), not here.

The artifact (verdict-<stamp>-<digest>.json, berthed beside the stage packets):

  ticket        — the cast ticket this verdict answers (REQUIRED here, unlike
                  the stages where a claim is optional: an unattributed verdict
                  answers nobody)
  validate_ref  — WHERE THE OBLIGATIONS COME FROM, in one of two forms: the
                  claiming validate berth whose criteria were run, or
                  ``falsifier@<ticket-id>`` — the ticket's own falsifier, clause
                  by clause, for a verdict written long after the chart chain
                  went cold (a WATCHME probe's answer to "did the intention
                  WORK?"). ONE contract either way; see FALSIFIER_REF below
  nexus         — OPTIONAL: which tree this verdict teaches, default
                  ``hypothesize``. Unconstrained to any roster on purpose — a
                  consumer outside this toolchain has no reason to own a tree by
                  one of our names
  verdicts      — [{claim, instrument, outcome: pass|fail, evidence}] — claim
                  verbatim from the berth's criteria; instrument what was RUN;
                  evidence what was OBSERVED (a verdict without both is
                  narration, the exact place done may not live — the 2026-07-24
                  correction as schema at the close). Since 2026-09-11 an entry
                  may also carry ``expect_exit`` (what the instrument returns
                  when the claim HOLDS, default 0) and ``timeout_s`` (default
                  600) — read from the claiming validate berth's criterion first
                  and from the entry only where the chart declared nothing
  observed_runs — STAMPED BY THE DOOR, never authored: one reading per verdict
                  entry, each carrying the command extracted, the exit observed,
                  how long it took and the tail of what it said. This is the
                  measurement the gate closed on, kept beside its verdict so a
                  later reader can re-run the very string the door ran
  dispositions  — [{piece, expect, disposition: confirmed|killed, by}] — piece +
                  expect verbatim from the chain's hypothesize berth; ``by`` is
                  the observation that decided it (a kill nobody can point at is
                  a narrated kill)

THE PENDING LEDGER (2026-07-29, ticket the-deposit-rides-the-read) berths in the chain
tool since 2026-10-02 (cairn/tools/chain/verdict_contract.py, ticket d8e8a2dc1176): the crossing side of the deposit split. The exit gate
shape-checks the artifact on disk, but the DEPOSIT of it into the hypothesize
tree used to be a sail step a builder remembered — and coupling the chokepoint to
the db/embed hosts would break netns sealing (build_inspector edge (l)). So the
crossing writes the cheap durable half (one appended line in a FILE) and the tree
side pays the db cost at its own door, on its own next read.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import threading
import time

from cairn.tools.base.script_argv import bash_script_argv
from cairn.tools.gate import gate
from cairn.tools.chain.grammar import (CAIRN_ROOT, INSTANCE_DIR, inspected, lacks_of, ticket_claim_error, ticket_path)
from cairn.tools.chain.chain import (
    BERTHS_ROOT, CHAIN_STAGES, DISPOSITIONS, OUTCOMES,
    _DISPOSITION_FIELDS, _VERDICT_FIELDS,
    chain_for_ticket, claiming_packets, latest_claiming_artifact, verdict_error,
)

# THE CONTRACT IS THE CHAIN TOOL'S (ticket d8e8a2dc1176, RULE 1): the coverage reader and the
# verdict-deposit ledger moved down a rung to cairn/tools/chain/verdict_contract.py, and are
# bound here by identity so write_verdict, the live door and every older caller keep working.
from cairn.tools.chain.verdict_contract import (  # noqa: E402
    FALSIFIER_REF, LEDGER_PATH, VerdictRefused, _read_chain, enqueue_verdict,
    falsifier_criteria, mark_deposited, pending, read_ledger, unanswered,
)
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs  # noqa: E402

DEFAULT_NEXUS = "hypothesize"

def verdict_nexus(artifact: dict) -> str:
    """WHICH TREE THIS VERDICT TEACHES. Named by the artifact, defaulting to
    ``hypothesize`` — the tree a chart-sourced verdict has always taught, so an
    artifact that says nothing lands exactly where it landed before this field
    existed (ticket watchme-emits-a-probe piece (d): "nexus becomes a specified
    parameter rather than the hardwired hypothesize").

    DELIBERATELY UNCONSTRAINED to any roster. The same ticket's falsifier clause
    (8) makes that a RED: a nexus that can only name one of our own devices would
    mean the design works for the toolchain watching itself and nowhere else. The
    value is a name the consumer resolves, and this door does not adjudicate it."""
    named = artifact.get("nexus")
    return named.strip() if isinstance(named, str) and named.strip() else DEFAULT_NEXUS


# ── THE DOOR RUNS THE INSTRUMENT IT IS HANDED (ticket 8e5db5f3edb2) ───────────
#
# Everything above this line reads the artifact's SHAPE: is the field present, is
# the outcome word legal, does every hypothesis carry a disposition. Not one of
# those checks touches the world the instrument describes, so a criterion could
# report ``pass`` while its instrument, run right now, said otherwise, and nothing
# anywhere would know. The last gate before a forward crossing into PROVED was
# made entirely of self-report — the shape Law 8 names as worse than a red,
# because a peer leans on a green without re-checking it.
#
# WHERE THE RUN HAPPENS, AND WHY ONLY THERE. ``write_verdict`` runs the
# instruments ONCE, stamps what it observed into the artifact, and gates on that.
# Every later reader — the exit gate at the PROVED crossing, the deposit face in
# skills/chart/live.py — checks the STAMP rather than re-running: the criteria of
# a real voyage are its proof suites, and re-running them at each of three doors
# would cost minutes per read for an answer that cannot have changed between the
# write and the crossing that follows it. The stamp is not a weaker reading. It
# carries the command, the exit and the output tail, so a reader who doubts it can
# re-run the very string the door ran (Law 7: the measurement lands in the record
# of truth, not only its verdict).
#
# THE BOUND ON THE CORPUS IS DELIBERATE. An artifact carrying no stamp reaches the
# new checks with nothing to inspect, and they are ABSENT from the record rather
# than passing — the same sequencing the shape check has always used. That is what
# makes the 549 prose instruments already berthed legal where they lie: they were
# shape-checked under the contract that stood when they were written, and
# rewriting a berthed record of truth to satisfy a rule invented afterwards is the
# collapse Law 7 forbids. Everything berthed from here on comes through
# ``write_verdict`` and is run.
#
# PURE DETERMINISTIC, AND THAT IS MEASURED RATHER THAN HOPED. The charter's
# falsifier clause (5) forbids this machine reaching an oracle, so the legality of
# forking a shell was checked before it was written: ``determinism.py`` excludes
# ``subprocess`` from the oracle walk by name (cairn/tools/determinism/
# determinism.py:156), and the module header carries Akien's ruling behind that —
# "DETERMINISTIC code can call other scripts. But Pure DETERMINISTIC means no LLM
# calls." A run is a fork. It is never an ask.

_TIMEOUT_DEFAULT = 600
_TAIL_CHARS = 2000
_BACKTICK_RE = re.compile(r"`([^`]+)`")
_ASSIGNMENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

# Shell constructs that name no file on disk and that ``shutil.which`` therefore
# cannot find. Short on purpose: this list decides whether a string is a COMMAND,
# and every name added to it is a word that stops reading as prose.
_SHELL_HEADS = frozenset((
    "test", "[", "for", "while", "if", "case", "cd", "echo", "set", "export",
    "true", "false", "read", "eval", "exec", "source", ".", "printf", ":",
    "!"))  # shell negation: '! grep -q x f' passes when the grep finds nothing (0d38d0f5a4e3)


def _tail(text) -> str:
    """The last ``_TAIL_CHARS`` of what the run said. The TAIL and not the head:
    a failing pytest prints its summary last, and that is the part a reader
    arriving at a refusal needs first."""
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    if not isinstance(text, str):
        return ""
    return text[-_TAIL_CHARS:]


def _first_token_runs(text: str, root: str) -> bool:
    """Does this string OPEN like a command? Deterministic and conservative.

    Leading ``VAR=value`` assignments are stepped over (``PYTHONPATH=. python3 -m
    pytest`` opens with an assignment, not a program), then the head must be a
    shell construct, a path that exists, or a name ``shutil.which`` resolves.

    IT CAN SAY YES TO A SENTENCE, and the honest thing is to name that here rather
    than to claim a classifier this cheap is a parser: prose beginning "python3 is
    used to ..." opens with a resolvable name and reads as runnable. Such a string
    is then RUN and refused for disagreeing with its declared exit instead of for
    carrying no command — the right refusal under the wrong name. The trade is
    deliberate: the other direction, a classifier strict enough never to be fooled,
    refuses real commands, and a door that refuses the honest builder is a door
    that gets worked around."""
    try:
        tokens = shlex.split(text, comments=False)
    except ValueError:
        return False
    while tokens and _ASSIGNMENT_RE.match(tokens[0]):
        tokens.pop(0)
    if not tokens:
        return False
    head = tokens[0]
    if head in _SHELL_HEADS:
        return True
    if "/" in head:
        inside = os.path.join(root, head)
        if os.path.exists(inside):
            return _sealer_can_start(inside, root)
        return os.path.exists(os.path.expanduser(head))
    return shutil.which(head) is not None


def _sealer_can_start(path: str, root: str) -> bool:
    """Can the SEALER start this repo path as a program? (ticket 477f3b58142e)

    The sealer runs from its own checkout, so what counts is the mode git records, not this
    disk's: a proof drafted executable on one box is 100644 in the index and exits 126 where
    the verdict runs it (measured 2026-11-19, a4892e762b70; 2026-11-22, a4a3f5634e7c). This
    disk's own executable bit is never read: a Windows box reads X_OK true for any file (the ticket's
    constraint). A path the checkout does not track is not on the sealer's disk, so it cannot
    start there; a root that is no git checkout (a scratch world) is judged as before, by the
    path existing."""
    try:
        out = subprocess.run(["git", "-C", root, "ls-files", "-s", "--", path],
                             capture_output=True, text=True, timeout=30, **windowless_kwargs())
    except (OSError, subprocess.SubprocessError):
        return True
    if out.returncode != 0:
        return True
    line = (out.stdout.strip().splitlines() or [""])[0]
    return bool(line) and line.split()[0] == "100755"


def extract_command(instrument, root: str = CAIRN_ROOT) -> str | None:
    """THE COMMAND INSIDE THE INSTRUMENT, or None when there is not exactly one that parses.

    The one reader the chart's validate stage and the verdict both ask (ticket 3ce80846870f): a
    command bash cannot parse is no command, so the chart refuses it as unrunnable instead of
    the verdict reading bash's exit 2 as a disagreement. Measured 2026-12-09: 386108baad6e's
    instrument '... --seal (fold in place) after the hollow run ...' was admitted at validate
    and failed the ticket at PROVEME on 'syntax error near unexpected token ('."""
    command = _one_command(instrument, root)
    return command if command is None or _parses(command) else None


def _parses(command: str) -> bool:
    """``bash -n -c <command>``: a syntax read only, the command is NEVER run (ticket 3ce80846870f).
    A host with no bash to ask answers True: the parse check cannot read there, and the run
    itself is then the reader, as before this check existed."""
    bash = shutil.which("bash")
    if not bash:
        return True
    try:
        done = subprocess.run([bash, "-n", "-c", command], capture_output=True, text=True,
                              timeout=30, **windowless_kwargs())
    except (OSError, subprocess.TimeoutExpired):
        return True
    return done.returncode == 0


def _one_command(instrument, root: str = CAIRN_ROOT) -> str | None:
    """The command inside the instrument before its parse is asked, or None when there is not
    exactly one.

    Two admitted forms, and the second is what the corpus actually looks like:
    the whole string parses as a command outright, or it carries EXACTLY ONE
    backticked span and that span is the command.

    ZERO SPANS OR TWO IS A REFUSAL, not a choice. Picking between two candidate
    commands is a judgement, and this door makes none — a door that guesses which
    half of a sentence the builder meant is an oracle wearing a regex. The
    refusal quotes the prose so the builder can see what could not be run."""
    if not isinstance(instrument, str) or not instrument.strip():
        return None
    text = instrument.strip()
    spans = _BACKTICK_RE.findall(text)
    if len(spans) == 1:
        inner = spans[0].strip()
        return inner or None
    if spans:
        return None
    return text if _first_token_runs(text, root) else None


def run_instrument(command: str, *, timeout_s: int = _TIMEOUT_DEFAULT,
                   cwd: str = CAIRN_ROOT) -> dict:
    """Fork a bounded shell and report what it said. Never raises: a run that
    could not happen is a RECORDED reading, because a door that throws on a
    broken instrument tells the builder less than one that shows them the OSError
    beside the command that caused it (Law 7).

    NEVER BARE (ticket 68cef2ddd8ef, child of dda0e72b9c67). An instrument runs the
    ticket's proofs, so a bare fork wrote into the live instance on every PROVED
    crossing. The shell is the tester's published sealed exec (2c9eeab2da87), reached
    through its interface and never rebuilt here (RULE 1); the +120 bounds only its
    snapshot and teardown. Its own two lines are read by their prefix, because an
    instrument may exit 2 or 124 for reasons of its own: a timeout reads as one, and a
    seal it could not confirm comes back as exit 2 with ``seal_refused`` carrying its
    words — and nothing else is forked, since running anyway is the leak this closes."""
    started = time.time()
    try:
        done = subprocess.run([*bash_script_argv(os.path.join(CAIRN_ROOT, "bin", "cairn")), "test", "--exec",
                               command, "--timeout", str(timeout_s)], cwd=cwd,
                              capture_output=True, text=True, timeout=timeout_s + 120, **windowless_kwargs())
    except subprocess.TimeoutExpired as exc:
        return {"command": command, "exit": None, "timed_out": True,
                "timeout_s": timeout_s, "seconds": round(time.time() - started, 3),
                "tail": _tail(_tail(exc.stdout) + _tail(exc.stderr))}
    except OSError as exc:
        return {"command": command, "exit": None, "timed_out": False,
                "timeout_s": timeout_s, "seconds": round(time.time() - started, 3),
                "error": "%s: %s" % (type(exc).__name__, exc), "tail": ""}
    record = {"command": command, "exit": done.returncode, "timed_out": False,
              "timeout_s": timeout_s, "seconds": round(time.time() - started, 3),
              "tail": _tail(_tail(done.stdout) + _tail(done.stderr)),
              # EVERY failing tooth line of the whole output, not its tail (ticket 50ac45cde4dd): a
              # red pushed out of the tail must not read as absent.
              "fail_lines": [ln for ln in (done.stdout or "").splitlines() if ln.strip().startswith("FAIL")]}
    said = (done.stderr or "").splitlines()
    if done.returncode == 124 and any(
            line.startswith("cairn test --exec: timed out after") for line in said):
        record.update(exit=None, timed_out=True)
    elif done.returncode == 2:
        refused = [line for line in said if line.startswith("cairn test --exec: refused")]
        if refused:
            record["seal_refused"] = refused[-1]
    return record


# THE SEAL'S EMPTY LOGS TREE, NAMED (ticket 87ea3fb1058c). The sealed exec an instrument
# re-runs in leaves ~/.cairn/logs empty by design, so an instrument that reads live logs fails
# here and passes when run by hand, and its refusal was a bare traceback. A tail that cannot
# find a file under that tree is a cause the builder can act on, so the refusal says it.
_LIVE_LOGS_MISSING_RE = re.compile(
    r"(?:FileNotFoundError|No such file or directory)[^\n]*?(/[^\s'\"]*/\.cairn/logs\b[^\s'\":]*)")


def _seal_absence(run: dict) -> str:
    """The sentence naming why a re-run failed inside the seal, or "" when its tail names none."""
    found = _LIVE_LOGS_MISSING_RE.search(run.get("tail") or "")
    if not found:
        return ""
    return ("\n    --- cause ---\n    the instrument reads %s, under the live logs tree, which "
            "the verdict's sealed exec leaves empty by design (68cef2ddd8ef); point the "
            "criterion at state that exists inside the seal, such as the proof's own teeth "
            "or a sealed validation" % found.group(1))


def _declared(criterion, entry, field, default):
    """WHAT A PASS LOOKS LIKE, read from the chart first and the verdict second.

    The criterion in the validate berth was authored BEFORE the build and cannot
    have been tuned to the run that happened; the verdict entry is the builder's
    own declaration and stands only where the chart made none (a falsifier-form
    verdict has no berth to read). Earliest honest declaration wins."""
    for source in (criterion, entry):
        if isinstance(source, dict) and isinstance(source.get(field), int) \
                and not isinstance(source.get(field), bool):
            return source[field]
    return default


# A FEW AT A TIME (ticket e56a68e651c2). Measured 2026-11-16: 149b9a1ab9c4's 74 instruments ran
# 1470 s one after another, and 62a8ecb673a7's verdict waited 562 s behind it. Three run at once,
# and each sealed run copies the instance into tmpfs, so a run beyond the first starts only while
# MemAvailable holds two more such copies plus 1 GB of headroom. The copy is MEASURED, not guessed:
# ~596 MB of swap was the first reading, and one real 149b verdict at width 3 (2026-11-18) raised
# Shmem by 3.82 GB with three in flight, ~1.27 GB a run — the larger reading sets the constant.
# A box that cannot say (no /proc/meminfo) runs one at a time, as it did before this ticket.
VERDICT_WIDTH = 3
SEAL_SWAP_BYTES = 1300 * 1024 ** 2
_MEM_HEADROOM = 1024 ** 3


def mem_available_bytes() -> int | None:
    """MemAvailable from /proc/meminfo in bytes, or None where it cannot be read."""
    try:
        with open("/proc/meminfo", encoding="ascii") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        return None
    return None


def _memory_admits(mem_available) -> bool:
    have = mem_available()
    return isinstance(have, int) and have >= 2 * SEAL_SWAP_BYTES + _MEM_HEADROOM


def observe_instruments(artifact, root: str = CAIRN_ROOT, *,
                        cwd: str | None = None, runner=run_instrument,
                        mem_available=mem_available_bytes) -> list:
    """RUN WHAT THE ARTIFACT SAYS IT RAN, one reading per reported verdict.

    ``expect_exit`` is a DECLARATION and never an inference, because exit status
    is the INSTRUMENT's answer and not the CRITERION's: ``grep -c x f`` exits 1
    when the count is zero, and zero is exactly what some criteria claim. Absent
    a declaration the default is 0, which is what the overwhelming majority of
    the corpus means and what a builder who never thought about it expects.

    ``runner`` is injectable so a proof can watch this reason without paying for
    a fork — a probe that cannot be made to fire on demand is a probe nobody has
    measured, and the same is true of a door. So is ``mem_available``, the reader the
    pool's admission asks before a run beyond the first starts (ticket e56a68e651c2)."""
    where = cwd or root
    criteria, _hypotheses, err = _read_chain(artifact, root)
    declared = {}
    if not err:
        for criterion in criteria:
            if isinstance(criterion, dict) and isinstance(criterion.get("claim"), str):
                declared.setdefault(criterion["claim"], criterion)
    # EVERY COMMAND IS EXTRACTED BEFORE ANY IS RUN (ticket 0d38d0f5a4e3). Extraction is pure,
    # so the order changes nothing a green verdict reads; what it changes is the refusal: an
    # unrunnable instrument last in the list used to be found only after every slow one before
    # it had run (measured 2026-10-30: about 85 minutes of reading thrown away).
    planned = []
    for entry in artifact.get("verdicts") or []:
        if not isinstance(entry, dict):
            continue
        criterion = declared.get(entry.get("claim"))
        reading = {
            "claim": entry.get("claim"),
            "instrument": entry.get("instrument"),
            "outcome": entry.get("outcome"),
            "expect_exit": _declared(criterion, entry, "expect_exit", 0),
        }
        planned.append((entry, criterion, reading,
                        extract_command(entry.get("instrument"), where)))
    if any(command is None for _e, _c, _r, command in planned):
        for _e, _c, reading, command in planned:
            reading["runnable"] = command is not None
        return [reading for _e, _c, reading, _cmd in planned]
    for _e, _c, reading, _cmd in planned:
        reading["runnable"] = True
    _run_pooled(planned, runner, where, mem_available)
    _rerun_reds_alone(planned, runner, where)
    return [reading for _e, _c, reading, _cmd in planned]


# A HOST-BOUND TOOTH IS READ FROM THE HOST THAT CAN RUN IT (ticket 50ac45cde4dd). A proof may carry a
# tooth only one host can run (cairn.cmd is Windows-only), which reads UNRAN anywhere else. The
# sealer's own re-run cannot take that reading, so the seal on file from a host that could run it
# stands for it, and only when that seal was taken on THESE bytes (the tree fingerprint), is green,
# names every such tooth green and holds none red. A red from either host, a tooth not run on any
# host, or a seal taken on other bytes all leave the refusal where it was.
_FAIL_TOOTH_RE = re.compile(r"^\s*FAIL\s+(\S+?):(.*)$")


def host_bound_reading(command: str, fail_lines, root: str = CAIRN_ROOT) -> dict | None:
    """The seal that covers every UNRAN tooth of a `bin/cairn test <proof>` run, or None.

    None whenever any part is missing: no proof path in the command, a failing tooth that is not
    UNRAN (a red), no UNRAN tooth at all, no seal on these bytes, a seal not green, or a seal that
    does not name each UNRAN tooth green."""
    from cairn.tools.validation_store.validation_store import read_validations, sealed_fingerprint_now
    try:
        words = shlex.split(command or "")
    except ValueError:
        return None
    proofs = [w for w in words if w.endswith(".py")]
    if len(proofs) != 1:
        return None
    proof = proofs[0] if os.path.isabs(proofs[0]) else os.path.join(root, proofs[0])
    unran, other = [], []
    if not isinstance(fail_lines, list):
        return None  # no full-output record: a red cannot be ruled out, so the reading does not stand
    for line in fail_lines:
        hit = _FAIL_TOOTH_RE.match(line)
        if hit:
            (unran if "UNRAN" in hit.group(2) else other).append(hit.group(1))
    if other or not unran:
        return None
    try:
        seals = read_validations(proof)
    except (OSError, ValueError):
        return None
    for seal in reversed(seals if isinstance(seals, list) else []):
        evidence = seal.get("evidence") if isinstance(seal, dict) else None
        if not isinstance(evidence, dict):
            continue
        try:
            same = evidence.get("source_fingerprint") == sealed_fingerprint_now(proof, seal)
        except OSError:
            same = False
        if not same:
            continue
        if seal.get("verdict") != "green" or evidence.get("teeth_red"):
            return None
        if set(unran) <= set(evidence.get("teeth_green") or []):
            return {"teeth": sorted(unran), "seal_date": seal.get("date"), "seal_method": seal.get("method")}
        return None
    return None


def _agrees(reading, run) -> bool:
    return run.get("exit") == reading["expect_exit"]


def judged_run(reading) -> dict:
    """The run a reading is JUDGED by: its alone re-run when that turned a red green
    (contention), its first run otherwise. Both stay on the reading (ticket b7068b1ba431)."""
    return reading["run_alone"] if reading.get("contention") else reading["run"]


def _rerun_reds_alone(planned, runner, where) -> None:
    """HYPOTHESIS (outline 9.4.8.1.1, 0.6.1; ticket b7068b1ba431): a red at width 3 may be a
    neighbour's — the repo, /tmp, the network and git are shared by every run in flight.

    Called only after the pool has drained, so each re-run below has nothing else in
    flight. A reading whose first run disagreed with its expect_exit is run once more,
    alone; ``run`` is KEPT (Law 7: the first red stays in the record) and ``run_alone``,
    ``contention`` (the alone run agrees) and ``neighbours`` (the readings whose first run
    overlapped this one's) are added beside it. A reading that agreed is not re-run. The
    WATCHME probe ``probes/a_red_re_run_alone_catches_contention.py`` brings cc_0 the pairs,
    and the hypothesis is rewritten from them."""
    readings = [reading for _e, _c, reading, _cmd in planned]
    for entry, criterion, reading, command in planned:
        first = reading["run"]
        if _agrees(reading, first):
            continue
        reading["neighbours"] = [
            {"claim": other["claim"], "started": other["run"]["started"],
             "ended": other["run"]["ended"]}
            for other in readings if other is not reading
            and other["run"]["started"] < first["ended"] and first["started"] < other["run"]["ended"]]
        started = time.time()
        rec = runner(command,
                     timeout_s=_declared(criterion, entry, "timeout_s", _TIMEOUT_DEFAULT),
                     cwd=where)
        reading["run_alone"] = dict(rec, started=started, ended=time.time())
        reading["contention"] = _agrees(reading, reading["run_alone"])


def _run_pooled(planned, runner, where, mem_available) -> None:
    """Run the planned readings at most VERDICT_WIDTH at a time, in planned order of START.

    Each reading's ``run`` is its runner's record plus ``started``/``ended`` epochs stamped
    here, so overlap is measurable from the artifact alone. A run starts only while nothing
    is in flight or memory admits it; the scheduler re-reads memory each time a run ends
    and at least once a second. A runner that raises is re-raised here once the pool has
    drained, the first in planned order, so nothing is left running behind the raise."""
    cond = threading.Condition()
    box = {"in_flight": 0}
    errors = {}

    def one(i, entry, criterion, reading, command):
        started = time.time()
        try:
            rec = runner(command,
                         timeout_s=_declared(criterion, entry, "timeout_s", _TIMEOUT_DEFAULT),
                         cwd=where)
            reading["run"] = dict(rec, started=started, ended=time.time())
        except BaseException as exc:  # noqa: BLE001 — re-raised after the drain
            errors[i] = exc
        finally:
            with cond:
                box["in_flight"] -= 1
                cond.notify_all()

    threads = []
    for i, (entry, criterion, reading, command) in enumerate(planned):
        with cond:
            while not (box["in_flight"] == 0 or (
                    box["in_flight"] < VERDICT_WIDTH and _memory_admits(mem_available))):
                cond.wait(timeout=1.0)
            box["in_flight"] += 1
        t = threading.Thread(target=one, args=(i, entry, criterion, reading, command), daemon=True)
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    if errors:
        raise errors[min(errors)]


# THE SENTENCE THE SEALED EXEC SAYS WHEN IT DID NOT RUN THE COMMAND (the tester's device.py,
# ``cairn test --exec: refused — ...; the command was not run``, exit 2). Read as words on
# the run record, never by importing the tester (RULE 1).
_NOT_RUN_WORDS = "the command was not run"
NOT_RUN_CHECK = "every_instrument_ran"
WSL_INSTALL = "wsl --install -d Ubuntu-26.04"


class InstrumentNotRun(VerdictRefused):
    """The verdict refused because an instrument produced no reading (ticket 8a4914c8d4a1).
    A refusal, not a failure: the chart gate answers it and leaves the ticket where it stands.
    ``check`` names which of the no-reading checks refused, so the three stay apart."""
    check = NOT_RUN_CHECK


class InstrumentTimedOut(InstrumentNotRun):
    """An instrument ran past its bound (ticket 3ce80846870f; outline 9.4.2.3.4: 'A timed-out run
    is its own outcome, not red'). Measured 2026-12-09: a3ac9282bdfa went to FIXME on a 611 s
    run against a 600 s bound; the same proof sealed green in 1516 s."""
    check = "every_instrument_finished_inside_its_bound"


class InstrumentUnrunnable(InstrumentNotRun):
    """An instrument carries no command that parses or can start (ticket 3ce80846870f)."""
    check = "every_instrument_carries_a_runnable_command"


_NO_READING = (InstrumentNotRun, InstrumentTimedOut, InstrumentUnrunnable)


def _never_ran(run: dict) -> bool:
    if run.get("exit") != 2:
        return False
    said = "%s\n%s" % (run.get("seal_refused") or "", run.get("tail") or "")
    return _NOT_RUN_WORDS in said


def _on_windows() -> bool:
    return os.name == "nt"


def _not_run_remedy() -> str:
    """On Windows the sealed exec needs WSL2 (outline 9.4.8.1.4); the refusal names the install."""
    if _on_windows():
        return ("; this Windows host cannot run the sealed exec until WSL2 is installed: `%s`"
                % WSL_INSTALL)
    return ""


def _observed_entries(observations, root: str = CAIRN_ROOT) -> list:
    """THE FOUR CHECKS OVER THE READINGS, in the order a builder can act on.

    Each is an ``inspected()`` entry whose expected/actual pair is a LIST, so
    ``validate_verdict``'s existing equality compare closes the gate with no new
    oracle anywhere near it. Each returns early for the same reason the shape
    check does: a criterion whose command could not be found has no exit to
    disagree about, and naming the derived failure beside the real one would send
    a builder to two pieces of work when there is one.

    A TIMEOUT IS ITS OWN CHECK AND NOT A DISAGREEMENT. The two send a builder to
    different work — one to a slow or hanging instrument, the other to a claim
    that is not true — and folding them together is the collapse Law 7 forbids at
    a diagnostic surface."""
    record = []
    unrunnable = [o for o in observations if not o.get("runnable")]
    record.append(inspected(
        "every_instrument_carries_a_runnable_command", stage="verdict",
        expected=[], actual=[o["claim"] for o in unrunnable],
        lack=("verdict artifact refused — no command could be run for: "
              + "; ".join("%r, whose instrument reads %r (a command outright, or "
                          "exactly one backticked span — this door does not choose "
                          "between candidates)" % (o["claim"], o["instrument"])
                          for o in unrunnable)) if unrunnable else ""))
    if unrunnable:
        return record

    timed_out = [o for o in observations if judged_run(o).get("timed_out")]
    record.append(inspected(
        "every_instrument_finished_inside_its_bound", stage="verdict",
        expected=[], actual=[o["claim"] for o in timed_out],
        lack=("verdict artifact refused — TIMEOUT, not disagreement: "
              + "; ".join("%r ran %r for %ss and did not finish (bound %ss — raise "
                          "timeout_s if the instrument is honestly slow)"
                          % (o["claim"], judged_run(o)["command"], judged_run(o)["seconds"],
                             judged_run(o)["timeout_s"]) for o in timed_out))
             if timed_out else ""))
    if timed_out:
        return record

    # NOT RUN IS ITS OWN CHECK, AND NEITHER A DISAGREEMENT NOR A FAIL (ticket 8a4914c8d4a1,
    # outline 9.4.11.1). Measured 2026-12-08: cda2dec497f1 went to FIXME on an exec refusal
    # ("the command was not run", no bwrap). The tester's sealed exec refuses with exit 2 and
    # that sentence when it cannot confirm a seal, so the instrument never ran and its exit
    # says nothing about the claim. The refusal stays loud (Law 7); only its disposition
    # changes, which the chart gate reads off InstrumentNotRun.
    not_run = [o for o in observations if _never_ran(judged_run(o))]
    record.append(inspected(
        NOT_RUN_CHECK, stage="verdict",
        expected=[], actual=[o["claim"] for o in not_run],
        lack=("verdict artifact refused — NOT RUN, not disagreement: "
              + "; ".join("%r: %r was not run on this host (%s)"
                          % (o["claim"], judged_run(o)["command"],
                             judged_run(o).get("seal_refused") or judged_run(o).get("tail"))
                          for o in not_run)
              + _not_run_remedy()) if not_run else ""))
    if not_run:
        return record

    contradicted_claims, contradicted_lines = [], []
    for o in observations:
        agrees = judged_run(o).get("exit") == o["expect_exit"]
        if o["outcome"] == "pass" and not agrees:
            o["host_read"] = host_bound_reading(judged_run(o).get("command"), judged_run(o).get("fail_lines"), root)
            if o["host_read"]:
                continue

            contradicted_claims.append(o["claim"])
            contradicted_lines.append(
                "%r reports pass, but %r exited %r where the claim holding means %r"
                "\n    --- output tail ---\n%s%s"
                % (o["claim"], judged_run(o)["command"], judged_run(o).get("exit"),
                   o["expect_exit"], judged_run(o).get("tail"), _seal_absence(judged_run(o))))
        elif o["outcome"] == "fail" and agrees:
            contradicted_claims.append(o["claim"])
            contradicted_lines.append(
                "%r reports fail, but %r exited %r — which is exactly what the claim "
                "HOLDING looks like. A claimed failure that cannot be reproduced is the "
                "same hollow shape wearing the other sign"
                % (o["claim"], judged_run(o)["command"], judged_run(o).get("exit")))
    record.append(inspected(
        "every_reported_outcome_survives_its_re_run", stage="verdict",
        expected=[], actual=contradicted_claims,
        lack=("verdict artifact refused — the re-run disagrees with the report:\n  "
              + "\n  ".join(contradicted_lines)) if contradicted_lines else ""))
    if contradicted_claims:
        return record

    claims = sorted(str(o["claim"]) for o in observations)
    record.append(inspected(
        "every_criterion_instrument_was_run_and_agreed", stage="verdict",
        expected=claims, actual=claims,
        lack="", runs=[{"claim": o["claim"], "command": judged_run(o)["command"],
                        "exit": judged_run(o).get("exit"),
                        "expect_exit": o["expect_exit"],
                        "contention": o.get("contention"),
                        "host_read": o.get("host_read")} for o in observations]))
    return record


def inspect_verdict(artifact, root: str = CAIRN_ROOT, *, observations=None) -> list:
    """VERDICT'S OWN INSPECTOR — the proof record for the artifact it berths.

    Every question this stage asks, EXPECTED beside ACTUAL, passes included. Akien,
    2026-08-13, ruling every-machine-carries-its-own-inspector-and-gate: "we can backtrack
    and see exactly where something went awry even if it's not something we're
    specifically looking for yet." Stage 8 hands its artifact to no ninth stage, and the
    ruling still lands here — the reader downstream of a verdict is a HUMAN reading the
    chain later, and an unrecorded pass is exactly as mysterious to them.

    A CHECK THAT DID NOT RUN IS ABSENT, NOT PASSED. The three checks after the shape one
    read fields whose shape is not yet established, so they only run once it holds: on a
    malformed artifact the record is SHORTER and the gate is already closed. That
    sequencing is the door's own, unchanged — what is new is that it is visible in the
    record rather than implied by the order of four raises.
    """
    err = verdict_error(artifact)
    record = [inspected("shape_is_well_formed", stage="verdict",
                        expected="well-formed", actual="well-formed" if not err else "malformed",
                        lack=err or "")]
    if err:
        return record

    hollow = []
    for i, v in enumerate(artifact.get("verdicts") or []):
        if isinstance(v, dict):
            obs = v.get("discriminating_observation")
            if not isinstance(obs, str) or not obs.strip():
                hollow.append("verdicts[%d]" % i)
    record.append(inspected(
        "every_criterion_carries_a_discriminating_observation", stage="verdict",
        expected=[], actual=hollow,
        lack=("verdict artifact refused — %s: discriminating_observation must be "
              "a non-empty string (a criterion whose instrument was never shown "
              "capable of failing is a hollow green — Law 8)"
              % ", ".join(hollow)) if hollow else ""))
    if hollow:
        return record

    claimed = "ticket" in artifact
    record.append(inspected(
        "verdict_claims_its_ticket", stage="verdict",
        expected="claimed", actual="claimed" if claimed else "unattributed",
        lack="verdict artifact refused — a verdict must claim its ticket"))

    claim_error = ticket_claim_error(artifact, root)
    record.append(inspected(
        "ticket_claim_is_consistent", stage="verdict",
        expected="consistent", actual="consistent" if not claim_error else "inconsistent",
        lack="verdict artifact refused — " + (claim_error or "")))

    # THE READINGS, AND WHY THEY COME BEFORE COVERAGE. Everything above is a file
    # read; below is a fork per criterion, so the checks that need no world — shape,
    # the hollow observation, the claim — are settled first and a malformed artifact
    # never reaches a subprocess.
    #
    # COVERAGE, THOUGH, GOES AFTER, AND THAT COSTS SOMETHING ON PURPOSE. ``unanswered``
    # kicks back any criterion reporting ``fail``, so with coverage first the sentence
    # a builder gets for a claimed failure is always "answered and FAILED — a kick-back"
    # and the other half of the ticket's clause (3) could never fire. Those two findings
    # send a builder to opposite work: one says go fix the build, the other says your
    # report of a failure cannot be reproduced and the build may be fine. Naming the
    # second one costs a run on an artifact that was going to be refused anyway, and a
    # wasted fork is cheaper than a builder sent to a bug that is not there (Law 7 — a
    # diagnostic surface may not collapse two errors into one shape).
    readings = observations if observations is not None else artifact.get("observed_runs")
    if isinstance(readings, list):
        observed = _observed_entries(readings, root)
        record.extend(observed)
        if lacks_of(observed):
            return record

    items = unanswered(artifact, root)
    record.append(inspected(
        "every_falsifier_clause_is_answered", stage="verdict",
        expected=[], actual=items,
        lack="verdict artifact refused — the chart is not yet answered:\n  "
             + "\n  ".join(items)))
    return record


def validate_verdict(artifact, root: str = CAIRN_ROOT, *, observations=None) -> dict:
    """VERDICT'S OWN GATE — an == compare over ``inspect_verdict``'s record.

    The whole door: shape, then the REQUIRED ticket claim (an unattributed verdict answers
    nobody), then coverage. Opens only when every entry's expected equals its actual, per
    entry, no oracle anywhere near it (ruling a-gate-opens-on-an-equality-compare-and-
    never-on-an-oracle). The refusal is the FIRST mismatch's own sentence rather than all
    of them joined, which is this door's long-standing behaviour and is kept deliberately:
    its four checks are sequentially dependent — a malformed artifact cannot be asked
    about its claim, and an artifact with no claim cannot be asked whether the claim is
    consistent — so a joined refusal here would name derived failures as if they were
    independent findings. The record still holds every check that RAN, which is what makes
    the sequencing readable instead of merely obeyed.
    """
    record = inspect_verdict(artifact, root=root, observations=observations)
    if gate.verdict(record)["opens"]:
        return artifact
    first = next(e for e in record if not gate.passed(e) and e.get("values", {}).get("lack"))
    # An instrument with no reading refuses in the not-run family, each kind under its own name;
    # only a reading that disagrees fails the ticket (tickets 8a4914c8d4a1, 3ce80846870f).
    for kind in _NO_READING:
        if first["identity"] == kind.check:
            raise kind(lacks_of(record)[0])
    raise VerdictRefused(lacks_of(record)[0])


def write_verdict(artifact: dict, *, instance_dir: str = INSTANCE_DIR,
                  root: str = CAIRN_ROOT, cwd: str | None = None,
                  runner=run_instrument) -> str:
    """The berth: RUN the instruments, stamp what was observed, gate on that, then
    land beside the stage packets. Returns the path. The artifact is a NEW record —
    no berthed packet is ever touched, and the caller's dict is not mutated either.

    THE STAMP LANDS BEFORE THE DIGEST, which is not bookkeeping: the filename
    carries a hash of the artifact's content, so an observation added after the
    hash was taken would berth under a name that describes a different artifact.
    The dict that is gated, the dict that is hashed and the dict that is written
    are one object here, deliberately."""
    observations = observe_instruments(artifact, root, cwd=cwd, runner=runner)
    artifact = dict(artifact, observed_runs=observations)
    validate_verdict(artifact, root=root, observations=observations)
    os.makedirs(instance_dir, exist_ok=True)
    digest = hashlib.sha256(
        json.dumps(artifact, sort_keys=True).encode("utf-8")).hexdigest()[:12]
    stamp = time.strftime("%Y%m%dT%H%M%S")
    path = os.path.join(instance_dir, "verdict-%s-%s.json" % (stamp, digest))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(artifact, fh, indent=2, sort_keys=True)
        fh.write("\n")
    # Every box reads a claiming berth from the commons (ticket e8fb6bcd23c5).
    from cairn.tools.chain.chain import carry_berth
    carry_berth(path)
    return path


def _criterion_part(v: dict) -> str:
    return "%s -> %s [by %s: %s]" % (v["claim"], v["outcome"],
                                     v["instrument"], v["evidence"])


def _disposition_part(d: dict) -> str:
    return "%s: %s — decided by: %s" % (d["disposition"].upper(), d["piece"], d["by"])


def verdict_node_parts(artifact: dict) -> list[tuple[str, str]]:
    """A NODE HOLDS ONE CLAIM (ticket a-node-holds-one-claim, 2026-07-29): the
    verdict rendered as its PARTS — one entry per criterion run verdict, one per
    hypothesis disposition — so each lands as its own node with its own honest
    vector. Returns ``[(kind, content), ...]`` with kind in criterion|disposition.

    WHY PARTS AND NOT ONE NODE. Measured: an eight-claim verdict rendered whole is
    11283 chars and the embed host refuses it outright (nomic-embed-text carries
    context_length 2048; a binary search over that exact content accepted 7403 and
    refused at 7447), while its largest single part is 2113 — every part clears
    with ~3.5x headroom. But size was the messenger, not the defect: ONE vector
    over eight distinct claims is a centroid pointing nowhere in particular, so
    eight vectors each pointing at one claim is MORE ACCURATE, not merely smaller.

    THE PARTS ARE BARE ON PURPOSE — no ticket, no berth, no framing prose. Two
    reasons, and the second is the load-bearing one. (1) The whole rendering below
    is a pure JOIN over these exact strings, so the two renderings are one function
    and cannot drift into the two-mouths defect. (2) node_id_for is a content hash,
    so attribution baked into content would make every part unique BY
    CONSTRUCTION — which is exactly the property that makes a monolith undedupable
    and is the thing this stone exists to end. A recurring disposition shape must
    be able to land on an existing node and corroborate it. Attribution therefore
    rides the node's PROVENANCE, which is where it belongs and where the deposit
    door already gates it."""
    return ([("criterion", _criterion_part(v)) for v in artifact["verdicts"]]
            + [("disposition", _disposition_part(d)) for d in artifact["dispositions"]])


def verdict_node_content(artifact: dict) -> str:
    """The whole-verdict rendering — what killed which, with the deciding
    observation VERBATIM beside each disposition, so a future counsel hit reads the
    kill and its evidence, not a summary of one.

    DERIVED FROM THE PARTS since 2026-07-29, not built beside them: this is a join
    over verdict_node_parts, so there is exactly one place that formats a criterion
    and one that formats a disposition. Kept because the exit gate and the human
    record still want the whole; it is NOT what the tree stores (nothing anywhere
    reassembles a verdict from tree nodes — measured at this stone's survey, which
    is why the composition half was never built)."""
    parts = verdict_node_parts(artifact)
    ran = "; ".join(c for kind, c in parts if kind == "criterion") or "nothing"
    fates = "; ".join(c for kind, c in parts if kind == "disposition") or "none"
    return ("VERDICT for ticket %s — the chart answered at PROVED. CRITERIA: %s. "
            "HYPOTHESES: %s" % (artifact["ticket"], ran, fates))


# ── WHICH BERTH CLAIMS THIS TICKET — THE ONE LATEST-CLAIMER RULE ─────────────
# Factored to cairn/tools/chain/chain.py (2026-09-02, device isolation): the
# chain reader belongs at the chain level, not inside the builder device.
# claiming_packets, latest_claiming_artifact, chain_for_ticket, CHAIN_STAGES,
# and BERTHS_ROOT are now imported from cairn.tools.chain.chain above.
