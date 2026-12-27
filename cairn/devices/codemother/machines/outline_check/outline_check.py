"""The outline check — CodeMother's read of one ticket beside the component outline (ticket
6541ccd1594c; outline 10.3.5.1).

Akien, 2026-10-26: *"the reason we did all this was so you'll know if somebody files a ticket
without one of us investing the cognition to go look."* So the cheapest reader reads the
outline as it stands and the ticket, once, and names the outline lines the ticket touches and
the ones it contradicts. Everything after that read is deterministic: the numbers are resolved
against the parsed file (the line's text is always the FILE's, never the reader's), each
contradiction and each open [Q#n] on a touched line, or above one, becomes one question bound to the
ticket through the question door (never twice), and every run leaves one record under
``<commons>/outline_checks/`` through codemother's commons client (ticket 86f6c0ca7e86): under
the house commons the commons machine commits it.

The outline is read on every run, never cached (D2): Akien edits it in place, and its line
numbers move after every round of edits — only the [Q#n] ids are stable.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from cairn.machines.rehearsal.rehearsal import MODEL, commons, ticket_file
from cairn.tools.artifact import artifact as door
from cairn.tools.question import question as Q
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs

HERE = Path(__file__).resolve().parent
PROMPT_PATH = HERE / "prompt.md"
SCHEMA_PATH = HERE / "schema.json"
OUTLINE_HOME = "cairn/devices/cairn/requirements"  # the schematic, Akien 2026-11-16
PIECES = "[0-9][0-9]-*.md"
CLAUDE = os.environ.get("CAIRN_REHEARSAL_CLAUDE", "claude")
SOURCE = "outline_check"
READS = 2       # D6: a read that fails the schema is read once more, then the run is ran:false
# D1 (ticket 0f4448fdb930): one check is UNION valid reads, and a conflict any of them names
# stands. Measured 2026-11-20 on akiendelllinux over 784eb1e92866 frozen: one read named the
# 4.3.1.5.1.5.2 contradiction 3 of 5 times on the old prompt and 4 of 5 on the clause-by-clause
# prompt, so one read clears a real contradiction by chance; the control read clean 6 of 6.
UNION = 3

ENTRY = re.compile(r"^\s*(?:#+\s+|[-*]\s+)?(\d+(?:\.\d+)*)\s+(\S.*)$")
TAGGED = re.compile(r"\[Q#(\d+):\s*(.*?)\]")
BARE = re.compile(r"\[Q#(\d+)\]")
# Ticket 042a1ea57b14: under a marked entry ('#' heading or '-'/'*' item) a line with no marker is
# a continuation even when it opens with a number. Measured 2026-11-20 on akiendelllinux: of 716
# live entries, the one bare numbered line was 04's "0.80 when Claude approves it, ..." wrapped
# under 4.3.1.5.1.6.11.2, read as an entry 0.80 inside piece 4.
MARKER = re.compile(r"^\s*(?:#+\s+|[-*]\s+)")
# A reader judging a line clause by clause may name the clause: "4.3.1.5.1.5.2(5)" or
# "4.3.1.5.1.5.2 (5)". The clause lives inside the line, so the number is the line (ticket
# 0f4448fdb930: measured 2026-11-20, one read in five dropped a real conflict as unresolved).
CLAUSE = re.compile(r"^(\d+(?:\.\d+)*)\s*\(\d+\)$")

# A CONFLICT QUOTES THE TICKET (ticket 5ff03ddabd17, outline 9.3.5.1.4). The line's text is always the
# file's (D3); the ticket's words are held to the same rule. Measured 2026-12-02 on akiendelllinux:
# open-151a0b1e6448 quoted f50ed64d6cdf as saying 'Inspector.py import path unchanged', in no field
# of the ticket, and the question held its build. Over every record then on disk, 213 of 233
# conflicts' ticket_says were not found verbatim, most of them true conflicts paraphrased, so the
# quote is asked for verbatim (prompt.md), checked here, and a miss is re-asked once before it
# is demoted: a paraphrase of words the ticket holds can quote them, an invented premise cannot.
REQUOTE_PATH = HERE / "requote.md"
REQUOTE_SCHEMA = {"type": "object", "required": ["ticket_says"], "additionalProperties": False,
                  "properties": {"ticket_says": {"type": "string"}}}
# AN ANSWER ON ANOTHER TICKET IS ASKED BEFORE A NEW QUESTION (ticket b346504188e2, outline
# 9.3.5.1.3.1). Measured 2026-12-09: outline 1.3.7.1.1 was misread as a conflict on five sibling
# deletion tickets, each opened a question one measurement answered, and each stopped its land
# chain; a0648e1d1477 reuses only a same-ticket answer. So a conflict on a line another ticket's
# outline_check question already answered is put to the reader with that answer: judged settled,
# it opens nothing; judged not settled, or unread, its question carries the earlier answer. Akien
# (open-30a4cfae9dc9): "generally I trust you FAR MORE than you do. it's ok." The check answers
# no question either way.
SETTLES_PATH = HERE / "settles.md"
SETTLES_SCHEMA = {"type": "object", "required": ["settled", "why"], "additionalProperties": False,
                  "properties": {"settled": {"type": "boolean"}, "why": {"type": "string"}}}
ELIDE = re.compile(r"\.\.\.|\u2026")
QUOTE_MARKS = "'\"\u201c\u201d\u2018\u2019` ."
MIN_QUOTE = 12   # folded characters: a span shorter than this is found in almost any ticket
# How often the live reader misquotes is the model's behaviour, not this code's: misquote_share
# below is what the ticket's WATCHME reads over live records, against the ceiling it carries.


# ---------------------------------------------------------------------------
# the outline, parsed (D3, D4)

def parse(text: str) -> list[dict]:
    """Every numbered entry as ``{'number', 'text'}``. A line starting with a dotted number,
    bare or after a markdown '#' heading or '-'/'*' list marker, starts an entry; each following unnumbered, non-blank line is joined onto it with one
    space. Once an entry has carried a marker, a numbered line WITHOUT one is a continuation, not
    an entry (a wrapped line may open with a number). Lines before the first entry are not entries."""
    entries: list[dict] = []
    marked = False
    for line in text.splitlines():
        m = ENTRY.match(line)
        if m and not (marked and not MARKER.match(line)):
            entries.append({"number": m.group(1), "text": m.group(2).strip()})
            marked = bool(MARKER.match(line))
        elif line.strip() and entries:
            entries[-1]["text"] += " " + line.strip()
    return entries


def open_questions(entries: list[dict]) -> list[dict]:
    """Every [Q#n] the outline carries, ``{'n', 'number', 'text'}``. A tagged ``[Q#n: text]``
    carries its own text; a bare ``[Q#n]`` asks the entry's own text, the marker removed. A
    marker without digits is not a question id."""
    out = []
    for e in entries:
        for m in TAGGED.finditer(e["text"]):
            out.append({"n": int(m.group(1)), "number": e["number"], "text": m.group(2).strip()})
        for m in BARE.finditer(e["text"]):
            out.append({"n": int(m.group(1)), "number": e["number"],
                        "text": BARE.sub("", e["text"]).strip()})
    return out


# ---------------------------------------------------------------------------
# the reader (D5, D6) — injectable, so a proof never reaches this one

# THE READ'S TIME, EXPLAINED (ticket f9a4c17044c8). Measured 2026-12-02: over 606 reads the median
# was 92 s and the p90 135 s, about 10K thinking tokens a read, and the record could not show why,
# because only cost and duration_ms were kept. The envelope also says how long the API took, how
# many turns it ran and what it spent; a field the envelope lacks is absent here, never a raise.
_USAGE = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")


def _read_time(env_doc: dict) -> dict:
    out = {k: env_doc[k] for k in ("duration_api_ms", "num_turns") if k in env_doc}
    u = env_doc.get("usage")
    if isinstance(u, dict):
        usage = {k: u[k] for k in _USAGE if k in u}
        details = u.get("output_tokens_details")
        if isinstance(details, dict) and "thinking_tokens" in details:
            usage["thinking_tokens"] = details["thinking_tokens"]
        if usage:
            out["usage"] = usage
    return out


def claude_reader(prompt_text: str, schema_doc: dict) -> tuple[dict | None, dict]:
    """One read through the claude CLI, the rehearsal's cheapest model, the prompt on stdin,
    CLAUDECODE unset so it runs outside this session. Returns ``(structured_output or None,
    meta)``; the machine validates the doc, this only fetches it."""
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    # Stripping CLAUDECODE takes the child out of the session, so it says whose hand it is
    # (ticket a135bdb13646): CAIRN_USER set is a machine, unset is Akien.
    env["CAIRN_USER"] = "outline_check"
    cmd = [CLAUDE, "-p", "--model", MODEL, "--output-format", "json", "--tools", "",
           "--json-schema", json.dumps(schema_doc)]
    try:
        r = subprocess.run(cmd, input=prompt_text, capture_output=True, text=True,
                           timeout=300, env=env, **windowless_kwargs())
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, {"error": f"{type(exc).__name__}: {exc}", "model": MODEL}
    meta: dict = {"model": MODEL, "rc": r.returncode}
    try:
        env_doc = json.loads(r.stdout)
    except json.JSONDecodeError:
        meta["error"] = "envelope is not JSON: " + (r.stdout or r.stderr)[-300:]
        return None, meta
    meta.update({
        "cost_usd": env_doc.get("total_cost_usd"),
        "duration_ms": env_doc.get("duration_ms"),
        "is_error": env_doc.get("is_error"),
        "session_id": env_doc.get("session_id"),
    })
    meta.update(_read_time(env_doc))
    if env_doc.get("is_error"):
        meta["error"] = str(env_doc.get("result"))[-300:]
        return None, meta
    doc = env_doc.get("structured_output")
    if doc is None and isinstance(env_doc.get("result"), str):
        try:
            doc = json.loads(env_doc["result"])
        except json.JSONDecodeError:
            meta["error"] = "no structured_output and result is not JSON"
    return doc, meta


def validate(doc) -> list[str]:
    """What the read lacks against schema.json, by hand. Empty is a valid read."""
    if not isinstance(doc, dict):
        return [f"the read is not an object: {type(doc).__name__}"]
    lacks = []
    if set(doc) != {"touches", "conflicts"}:
        lacks.append(f"keys are exactly touches and conflicts, not {sorted(doc)}")
    t = doc.get("touches")
    if not (isinstance(t, list) and all(isinstance(x, str) for x in t)):
        lacks.append("touches is a list of outline numbers as strings")
    c = doc.get("conflicts")
    if not isinstance(c, list):
        lacks.append("conflicts is a list")
    else:
        for i, x in enumerate(c):
            if not (isinstance(x, dict) and set(x) == {"number", "ticket_says", "why"}
                    and all(isinstance(v, str) for v in x.values())):
                lacks.append(f"conflicts[{i}] is exactly {{number, ticket_says, why}}, each a string")
    return lacks


def _fold(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().casefold()


def _strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from _strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from _strings(v)


def haystack(ticket_text: str) -> str:
    """The ticket as the quote check reads it: its bytes, and its JSON's strings unescaped (a
    quote copied out of a string field carries no backslashes), each whitespace- and
    case-folded."""
    try:
        vals = "\n".join(_strings(json.loads(ticket_text)))
    except ValueError:
        vals = ""
    return _fold(ticket_text) + "\n" + _fold(vals)


def quoted(span, hay: str) -> bool:
    """``span`` is the ticket's own words: split at each '...' elision, every part, folded and
    its quote marks trimmed, is found in ``hay``, and the parts together reach MIN_QUOTE."""
    if not isinstance(span, str):
        return False
    parts = [p for p in (_fold(x).strip(QUOTE_MARKS) for x in ELIDE.split(span)) if p]
    return sum(map(len, parts)) >= MIN_QUOTE and all(p in hay for p in parts)


def misquote_share(records) -> tuple[int, int, float]:
    """(misquoted, named, share) over check records that ran: named is every conflict a check
    kept plus every one it demoted. A record from before the quote check carries no
    ``misquoted`` and is not counted."""
    mis = named = 0
    for r in records:
        if not r.get("ran") or "misquoted" not in r:
            continue
        mis += len(r["misquoted"])
        named += len(r["misquoted"]) + len(r["conflicts"])
    return mis, named, (mis / named if named else 0.0)


def _requote(reader, number: str, line: str, c: dict, ticket_text: str, metas: list):
    prompt = (REQUOTE_PATH.read_text(encoding="utf-8").strip()
              + f"\n\n=== OUTLINE {number} ===\n{line}\n=== THE CONFLICT NAMED ===\n{c['why']}"
              + f"\nIt gave the ticket's words as: {c['ticket_says']}\n=== TICKET ===\n{ticket_text}")
    got, meta = reader(prompt, REQUOTE_SCHEMA)
    metas.append(dict(meta or {}, requote=number))
    span = got.get("ticket_says") if isinstance(got, dict) else None
    return span if isinstance(span, str) else None


def _settles(reader, c: dict, ticket_text: str, earlier: dict, metas: list):
    """Whether ``earlier`` (another ticket's answered question on c's line) settles conflict c:
    ``(settled, why)``, or ``(None, None)`` when no read passes the schema in READS tries."""
    prompt = (SETTLES_PATH.read_text(encoding="utf-8").strip()
              + f"\n\n=== OUTLINE {c['number']} ===\n{c['text']}"
              + f"\n=== THIS TICKET'S CONFLICT ===\nThe ticket says: {c['ticket_says']}\n"
              + f"Why it conflicts: {c['why']}"
              + f"\n=== THE EARLIER QUESTION ({earlier['id']}, ticket {earlier.get('ticket')}) ===\n"
              + f"{earlier.get('question', '')}\n=== ITS ANSWER ===\n{earlier.get('answer', '')}"
              + f"\n=== TICKET ===\n{ticket_text}")
    for _ in range(READS):
        got, meta = reader(prompt, SETTLES_SCHEMA)
        metas.append(dict(meta or {}, settles=c["number"]))
        if (isinstance(got, dict) and set(got) == {"settled", "why"}
                and isinstance(got["settled"], bool) and isinstance(got["why"], str)
                and got["why"].strip()):
            return got["settled"], got["why"].strip()
    return None, None


def _prior_note(earlier: dict, settled, why) -> str:
    said = (f" Ticket {earlier.get('ticket')} asked of this line as {earlier['id']}, answered: "
            f"{earlier.get('answer', '')!r}.")
    if settled is False:
        return said + f" The reader judged that answer does not settle this ticket: {why}"
    return said + " On whether that answer settles this ticket, no judgement was read."


def render(outline_text: str, ticket_text: str) -> str:
    return (PROMPT_PATH.read_text(encoding="utf-8").strip() + "\n\n=== OUTLINE ===\n"
            + outline_text + "\n=== TICKET ===\n" + ticket_text)


# ---------------------------------------------------------------------------
# the check (D7-D11)

def _sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


# ---------------------------------------------------------------------------
# freshness (ticket a3ac9282bdfa; idea 2026-11-13-an-outline-check-only-stands-for-the)
#
# A ran:true record stands only for the documents it read. It is FRESH iff
#   (1) the outline's bytes hash to its outline_sha256, AND
#   (2) the ticket's PLAN fields (tickets/_charter+why.json#plan_fields) equal those of the git revision of the
#       ticket whose bytes hash to its ticket_sha256 (or the ticket's bytes hash to it outright).
# Otherwise it is stale and the check is re-run. A ticket revision that cannot be found reads stale: it cannot
# be shown that the plan is unchanged. The ticket's STATE (its cursor) moves at every crossing and is not a plan
# field, so it never makes a record stale. The outline is still read (hashed) on every call, so this does not
# cache the outline (D2); it reuses a RECORD only while the hash still matches. The rule was measured on live
# tickets by the integrator's scratch script /tmp/akienasus_ocfresh.py (Dell, 2026-11-13). The build_inspector
# sieve spells the same predicate again (RULE 1: it reads records and cannot import this machine): ticket
# cbf1d333984f. Change one, change the other.

def _plan_fields(base: Path) -> list[str] | None:
    """The ticket charter's plan_fields: the ONE list, never a hand-kept copy. None when unreadable."""
    try:
        got = json.loads((base / "tickets" / "_charter+why.json").read_text(encoding="utf-8")).get("plan_fields")
    except (OSError, ValueError):
        return None
    return [f for f in got if isinstance(f, str)] if isinstance(got, list) and got else None


def _revision_with_hash(base: Path, rel: str, want: str | None) -> bytes | None:
    """The bytes of the git revision of ``rel`` (under the commons repo ``base``) that hash to ``want``."""
    if not want:
        return None
    try:
        revs = subprocess.run(["git", "-C", str(base), "log", "--format=%H", "--", rel],
                              capture_output=True, text=True, timeout=60).stdout.split()
        for rev in revs:
            blob = subprocess.run(["git", "-C", str(base), "show", f"{rev}:{rel}"],
                                  capture_output=True, timeout=60).stdout
            if _sha(blob) == want:
                return blob
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def fresh(ticket: str, record: dict, root: Path | str | None = None) -> tuple[bool, str]:
    """``(True, why)`` iff ``record`` still stands for the outline and ticket plan it read."""
    if record.get("ran") is not True:
        return False, "not a ran:true record"
    if _sha(outline_bytes(outline_dir())) != record.get("outline_sha256"):
        return False, "the outline changed since the check ran"
    base = commons(root)
    tk = ticket_file(ticket, root)
    if tk is None:
        return False, f"no ticket {ticket!r} on file"
    now = tk.read_bytes()
    if _sha(now) == record.get("ticket_sha256"):
        return True, "the outline and the ticket are unchanged"
    try:
        rel = tk.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return False, "the ticket is outside the commons, so its revisions cannot be read"
    then = _revision_with_hash(base, rel, record.get("ticket_sha256"))
    if then is None:
        return False, "the ticket version the check read is not in git, so the plan cannot be shown unchanged"
    plan = _plan_fields(base)
    if plan is None:
        return False, "the ticket charter's plan_fields cannot be read"
    try:
        a, b = json.loads(then), json.loads(now)
    except ValueError:
        return False, "the ticket cannot be parsed"
    moved = [f for f in plan if a.get(f) != b.get(f)]
    if moved:
        return False, f"the ticket plan changed since the check ran ({', '.join(moved)})"
    return True, "the outline and the ticket plan are unchanged"


def fresh_standing(ticket: str, root: Path | str | None = None) -> dict | None:
    """The newest ran:true record, as ``{"path", "record"}``, only if it is still fresh; else None."""
    newest = None
    for p in sorted(records_dir(root).glob(f"{ticket}-*.json"), key=_order):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue   # an unreadable record is not a run that read
        if doc.get("ran") is True:
            newest = (p, doc)
    if newest is None or not fresh(ticket, newest[1], root)[0]:
        return None
    return {"path": str(newest[0]), "record": newest[1]}


def records_dir(root: Path | str | None = None) -> Path:
    return commons(root) / "outline_checks"


def _record_path(ticket: str, root, stamp: str) -> Path:
    path = records_dir(root) / f"{ticket}-{stamp}.json"
    n = 1
    while path.exists():   # two runs inside one second are two records, never one overwritten
        n += 1
        path = records_dir(root) / f"{ticket}-{stamp}-{n}.json"
    return path


def _conflict_q(ticket: str, c: dict, prior: str = "") -> str:
    return (f'Ticket {ticket} says {c["ticket_says"]!r}, but outline {c["number"]} reads '
            f'"{c["text"]}" ({c["why"]}).{prior} Which stands, the ticket or the outline?')


def _open_q(ticket: str, o: dict) -> str:
    return (f'Ticket {ticket} touches outline section {o["section"]}, where Q#{o["n"]} stands '
            f'open: "{o["text"]}" What is the answer?')


def outline_dir() -> Path:
    """The outline: the requirements folder, ``<cairn>/cairn/devices/cairn/requirements``, in
    the world the door is pointed at — one ``NN-<slug>.md`` piece per section (ticket
    e4a12d8e0cbf)."""
    return door.roots()["cairn"] / OUTLINE_HOME


def outline_bytes(folder: Path) -> bytes:
    """The pieces in filename order, joined by a blank line: the whole outline as one text."""
    pieces = sorted(folder.glob(PIECES))
    if not pieces:
        raise door.Refused(f"no outline pieces ({PIECES}) under {folder}")
    # Each piece as LF text (ticket b0969b2315bb): a Windows checkout hands CRLF, and the record's
    # outline_sha256 must read the same outline the same on every box.
    return b"\n".join(p.read_bytes().replace(b"\r\n", b"\n") for p in pieces)


def check(ticket: str, *, reader: Callable = claude_reader, root: Path | str | None = None,
          force: bool = False) -> dict:
    """Read ``ticket`` beside the outline, open what stands, write the record. Returns
    ``{'path', 'record', 'qids'}`` — ``qids`` is each conflict's then each open question's
    question id, in record order (the record keeps D11's fields only).

    A FRESH standing record is REUSED, not re-run (ticket a3ac9282bdfa): the reader is not called, no record
    is written, and ``qids`` are the ids the record itself names (``questions_opened`` then
    ``questions_already_open`` then ``questions_already_answered``, ticket 745fa1bc55db; the record keeps no order, so a reuse's ids are not matched to conflicts
    by position). _open_what_stands is NOT called on a reuse: it knows only questions still open, so it would
    open a new one for a conflict that was answered since, which is the very re-run this avoids. ``force``
    re-runs regardless; a stale record is re-run (see ``fresh``)."""
    if not force:
        got = fresh_standing(ticket, root)
        if got is not None:
            rec = got["record"]
            return {"path": got["path"], "record": rec, "reused": True,
                    "qids": list(rec.get("questions_opened", [])) + list(rec.get("questions_already_open", []))
                    + list(rec.get("questions_already_answered", []))}
    base = commons(root)
    outline_path = outline_dir()
    tk = ticket_file(ticket, root)
    if tk is None:
        raise door.Refused(f"no ticket {ticket!r} under {base / 'tickets'}")
    o_bytes, ticket_bytes = outline_bytes(outline_path), tk.read_bytes()
    outline_text = o_bytes.decode("utf-8")
    schema_doc = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    ticket_text = ticket_bytes.decode("utf-8")
    prompt_text = render(outline_text, ticket_text)

    # D6 holds per read: a read failing the schema twice ends the run as ran:false, so a broken
    # reader costs two calls, never 2 x UNION.
    metas, lacks, docs = [], [], []
    for _ in range(UNION):
        for _ in range(READS):
            got, meta = reader(prompt_text, schema_doc)
            metas.append(meta)
            lacks = validate(got)
            if not lacks:
                docs.append(got)
                break
        if lacks:
            break
    doc = None
    if not lacks:
        doc = {"touches": [n for d in docs for n in d["touches"]],
               "conflicts": [c for d in docs for c in d["conflicts"]]}

    record = {"ticket": ticket, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "ran": doc is not None, "model": MODEL, "reads": len(docs), "meta": metas,
              "outline_path": str(outline_path), "outline_sha256": _sha(o_bytes),
              "ticket_sha256": _sha(ticket_bytes), "touches": [], "conflicts": [],
              "open_questions": [], "unresolved": [], "questions_opened": [],
              "questions_already_open": [], "questions_already_answered": [],
              "misquoted": [], "prior_answers": []}
    qids: list[str] = []
    if doc is None:
        record["lacks"] = lacks
    else:
        entries = parse(outline_text)
        text_of = {e["number"]: e["text"] for e in entries}
        unresolved: list[str] = []

        def line_of(n: str) -> str:
            n = n.strip()
            m = CLAUSE.match(n)
            return m.group(1) if m and n not in text_of else n

        def resolves(n: str) -> bool:
            if n in text_of:
                return True
            if n not in unresolved:
                unresolved.append(n)
            return False

        for n in map(line_of, doc["touches"]):
            if resolves(n) and n not in [t["number"] for t in record["touches"]]:
                record["touches"].append({"number": n, "text": text_of[n]})
        named: dict[str, list[dict]] = {}
        for c in doc["conflicts"]:
            n = line_of(c["number"])
            if resolves(n):
                named.setdefault(n, []).append(c)
        hay = haystack(ticket_text)
        for n, cs in named.items():
            c = next((x for x in cs if quoted(x["ticket_says"], hay)), None)
            if c is None:   # no read quoted the ticket: one re-ask, then demote (9.3.5.1.4)
                span = _requote(reader, n, text_of[n], cs[0], ticket_text, metas)
                if not quoted(span, hay):
                    record["misquoted"].append({"number": n, "text": text_of[n],
                                                "ticket_says": cs[0]["ticket_says"],
                                                "why": cs[0]["why"], "requote": span})
                    continue
                c = dict(cs[0], ticket_says=span)
            record["conflicts"].append({"number": n, "text": text_of[n],
                                        "ticket_says": c["ticket_says"], "why": c["why"]})
        # D8 (ticket 0d3b8a51c9df): an open [Q#n] bears on the ticket when the ticket touches
        # the question's own line or a line beneath it. A touched sibling or a touched heading
        # above it does not: widening to two components made 9.4 (all of CodeMother) one
        # section, and 99 of 139 opens measured over 295 records came from that widening.
        touched = [t["number"] for t in record["touches"]]
        for oq in open_questions(entries):
            q = oq["number"]
            hit = next((t for t in touched if t == q or t.startswith(q + ".")), None)
            if hit is not None:
                record["open_questions"].append({"n": oq["n"], "number": q,
                                                 "section": hit, "text": oq["text"]})
        record["unresolved"] = unresolved
        qids = _open_what_stands(ticket, record, base / "questions", reader=reader,
                                 ticket_text=ticket_text, metas=metas)

    path = _record_path(ticket, root, datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S"))
    # Through codemother's commons machine (ticket 86f6c0ca7e86, outline 9.4.15): under the house
    # commons the record is one ask and HEAD at the reply holds it; under any other root the
    # client writes it through the artifact door and asks nothing. A refused ask raises
    # CommonsAskRefused out of check(), and no record is reported (Law 7).
    from cairn.devices.codemother.tools.commons_client import client as commons_client
    commons_client.write(path, "outline_check",
                         json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                         f"outline check of {ticket}")
    return {"path": str(path), "record": record, "qids": qids}


def _open_what_stands(ticket: str, record: dict, qroot: Path, *, reader: Callable | None = None,
                      ticket_text: str = "", metas: list | None = None) -> list[str]:
    """D9, D10: one question per conflict and per open Q#n, unless one is still open on the
    ticket. A conflict reuses only a question this check opened (its marker is the outline
    line as quoted). An open Q#n reuses any open question on the ticket naming that Q#n,
    whoever opened it (ticket e1d3fd0f2aab: Q#119 and Q#116 each stood twice, once by hand).
    A conflict whose question this check opened is already answered stands on that answer
    and opens nothing (ticket a0648e1d1477: Q#225 re-opened the line Q#221 had answered).
    A conflict neither finds whose line another ticket's answered outline_check question quotes
    is put to ``reader`` with that answer (ticket b346504188e2, outline 9.3.5.1.3.1): settled,
    it opens nothing and the earlier id stands for it; otherwise its question carries the
    earlier answer. Each such conflict is listed in ``prior_answers``. Nothing is answered here.
    Returns the question id standing for each, in order."""
    open_now = Q.open_for(ticket, root=qroot)
    standing = [q for q in open_now if q.get("source") == SOURCE]
    settled = [q for q in Q.for_ticket(ticket, root=qroot)
               if q.get("resolved") and q.get("source") == SOURCE]

    mine = {q["id"] for q in settled}
    others = sorted((q for q in Q._all(qroot) if q.get("resolved") and q.get("source") == SOURCE
                     and q.get("ticket") != ticket and q.get("id") not in mine),
                    key=lambda q: q.get("answered_at") or "", reverse=True)
    metas = metas if metas is not None else []
    qids: list[str] = []

    def prior(marker: str) -> dict | None:
        return next((q for q in others if marker in q.get("question", "")), None)

    def already(marker: str) -> str | None:
        return next((q["id"] for q in standing if marker in q.get("question", "")), None)

    def answered(marker: str) -> str | None:
        return next((q["id"] for q in settled if marker in q.get("question", "")), None)

    def names(n: int) -> str | None:
        pat = re.compile(rf"Q#{n}(?!\d)")
        return next((q["id"] for q in open_now if pat.search(q.get("question", ""))), None)

    for c in record["conflicts"]:
        qid = already(f'"{c["text"]}"')
        if qid:
            record["questions_already_open"].append(qid)
            qids.append(qid)
            continue
        qid = answered(f'"{c["text"]}"')
        if qid:
            record.setdefault("questions_already_answered", []).append(qid)
            qids.append(qid)
            continue
        earlier = prior(f'"{c["text"]}"') if reader is not None else None
        note, entry = "", None
        if earlier is not None:
            settled_, why = _settles(reader, c, ticket_text, earlier, metas)
            entry = {"number": c["number"], "earlier": earlier["id"], "settled": settled_,
                     "why": why, "qid": None}
            record.setdefault("prior_answers", []).append(entry)
            if settled_ is True:
                record.setdefault("questions_already_answered", []).append(earlier["id"])
                qids.append(earlier["id"])
                continue
            note = _prior_note(earlier, settled_, why)
        q = Q.open_question(ticket, _conflict_q(ticket, c, note),
                            "the ticket and the component outline disagree; building it would "
                            "build one of them wrong", source=SOURCE, root=qroot)
        if entry is not None:
            entry["qid"] = q["id"]
        record["questions_opened"].append(q["id"])
        qids.append(q["id"])
    for o in record["open_questions"]:
        qid = names(o["n"])
        if qid:
            record["questions_already_open"].append(qid)
            qids.append(qid)
            continue
        q = Q.open_question(ticket, _open_q(ticket, o),
                            f'the ticket works inside outline section {o["section"]}, and the '
                            f'answer to Q#{o["n"]} may change it', source=SOURCE, root=qroot)
        record["questions_opened"].append(q["id"])
        qids.append(q["id"])
    number_open(qroot)
    return qids


# ---------------------------------------------------------------------------
# numbering (ticket 741d532640ac) — outline 0.6: a new question takes the next unused number

_ANY_Q = re.compile(r"Q#(\d+)(?!\d)")
_NEXT = re.compile(r"next unused number,\s+which is\s+(?:now\s+)?(\d+)")


def next_qnum(qroot: Path | str | None = None, folder: Path | None = None) -> int:
    """The next unused Q#: one past every number in use, where in use is any Q# written in
    the outline pieces and any Q# a question record carries; never below 0.6's stated next.
    Measured 2026-11-24: records reached 123 while the outline held 126 and 127, so neither
    alone is the authority."""
    from cairn.devices.codemother.machines.outline_check import joined as J
    pieces = outline_bytes(folder or outline_dir()).decode("utf-8")
    used = [int(n) for n in _ANY_Q.findall(pieces)]
    used += [n for n in (J.qnum(q) for q in Q._all(qroot)) if n is not None]
    m = _NEXT.search(pieces)
    return max(max(used, default=0) + 1, int(m.group(1)) if m else 0)


def number_open(qroot: Path | str | None = None, folder: Path | None = None) -> list[tuple[str, int]]:
    """Give every open question with no Q# the next unused one, oldest first, as an
    ``outline: Q#n`` note through the question door. Whoever opened it (this check's conflict
    opener, or a hand ``cairn question open``), the number is minted here, because this is the
    component that reads the outline. Returns (id, n) for each numbered."""
    from cairn.devices.codemother.machines.outline_check import joined as J
    done: list[tuple[str, int]] = []
    for q in sorted(Q.list_open(qroot), key=lambda r: (str(r.get("date")), r["id"])):
        if J.qnum(q) is not None:
            continue
        n = next_qnum(qroot, folder)
        Q.note(q["id"], f"outline: Q#{n} (minted at open; no marker placed, outline 0.6)",
               by=SOURCE, root=qroot)
        done.append((q["id"], n))
    return done


# ---------------------------------------------------------------------------
# standing (D14) — reads records, never runs a check

def _order(path: Path) -> tuple[str, int]:
    rest = path.stem.split("-", 1)[1]
    stamp, _, n = rest.partition("-")
    return stamp, int(n or 1)


def standing(ticket: str, root: Path | str | None = None) -> dict:
    ran = []
    for p in sorted(records_dir(root).glob(f"{ticket}-*.json"), key=_order):
        try:
            if json.loads(p.read_text(encoding="utf-8")).get("ran") is True:
                ran.append(p)
        except (OSError, json.JSONDecodeError):
            continue   # an unreadable record is not a run that read
    if ran:
        return {"ok": True, "lack": None, "record": str(ran[-1])}
    return {"ok": False, "lack": f"no outline check has run over {ticket}: cairn outlinecheck {ticket}",
            "record": None}


# ---------------------------------------------------------------------------
# the CLI (D12)

def run(argv: list[str], *, reader: Callable = claude_reader, root: Path | str | None = None) -> int:
    """``cairn outlinecheck <ticket>``: 0 nothing stands, 1 a question was opened or is still
    open, 2 the read failed."""
    if argv == ["--number-open"]:
        for qid, n in number_open(commons(root) / "questions"):
            print(f"Q#{n}: {qid}")
        return 0
    if argv == ["--next-qnum"]:
        print(next_qnum(commons(root) / "questions"))
        return 0
    force = "--force" in argv
    args = [a for a in argv if a != "--force"]
    if len(args) != 1 or args[0] in ("-h", "--help"):
        print("usage: cairn outlinecheck <ticket> [--force]\n\n" + __doc__.strip().splitlines()[0]
              + "\n\nA fresh standing check is reused; --force re-runs it.")
        return 0 if args and args[0] in ("-h", "--help") else 2
    out = check(args[0], reader=reader, root=root, force=force)
    rec = out["record"]
    print(out["path"])
    if not rec["ran"]:
        print("the read failed the schema twice: " + "; ".join(rec["lacks"]))
        return 2
    if out.get("reused"):
        # a reuse's ids are the record's, in no order (check's docstring): never paired by position
        for c in rec["conflicts"]:
            print(f'conflict {c["number"]}')
        for o in rec["open_questions"]:
            print(f'Q#{o["n"]} open in {o["section"]}')
        print("question ids on record: " + (", ".join(out["qids"]) or "none"))
    else:
        qids = iter(out["qids"])
        for c in rec["conflicts"]:
            print(f'conflict {c["number"]}: {next(qids, "(no id)")}')
        for o in rec["open_questions"]:
            print(f'Q#{o["n"]} open in {o["section"]}: {next(qids, "(no id)")}')
    return 1 if rec["questions_opened"] or rec["questions_already_open"] else 0
