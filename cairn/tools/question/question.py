"""The question door — a decision Akien has to make is a QUESTION bound to the ticket that
needs it, standing in his inbox until answered; the answer IS the decision.

Akien, 2026-09-14 (ideas/2026-09-14-why-are-we-still-doing-rulings-we): *"what was the ruling
should now be part of the ticketing or intention recording process. slash sorted should lead
to questions, and if i can't answer then right then, for whatever reason, they become open
questions in the inbox. and yes, the answer to the question is the decision... ASSUMING THE
ANSWER DOES NOT LEAD TO YET MORE QUESTIONS. If the answer does, we keep going around until you
have all the answers you need."*

THE STORE is the open lane that already existed (ruled 2026-08-01, edges become open
questions): ``CairnCommons/questions/open-<id>.json``, read by the operator inbox and the
frontier projector. This tool is that lane's door — the one writer, riding the artifact door
(verbs ``question`` and ``answer``) so every open and every answer is journaled with its
caller's cgroup class. A record:

    {id, date, ticket, question, why_it_blocks, raised_by, born_of, source,
     resolved, answer, answered_by, answered_at, spawned}

THE LINK HAS TWO STORED ENDS (ticket bc7b64626405, Akien 2026-09-14: *"if a question is
about a ticket, it should have a bidirectional link"*). ``open_question`` writes the question
AND, in the same act, appends the id to the ticket file's ``questions`` list through the
door's ``cast`` verb — ``_ticket_file`` finds the ticket by id prefix under the commons
``tickets/`` root (the ``transitions._find_ticket`` shape, over ``door.roots()`` so a proof's
scratch world holds). No ticket file — a question bound to an intent berth path before
/sorted has cast, or a fixture with no tickets — writes the question side only, and
``rebind`` moves it onto the id once the cast exists. Only ``open-*`` strings in a ticket's
``questions`` are links; the 129 tickets carrying ``{q, a}`` prose pairs there are not.
The build inspector's ``question_links_agree`` sieve reds the two ends disagreeing.

THE LOOP is the ``spawned``: an answer may bear more questions, each opened ``born_of`` the
one it came from and bound to the same ticket, unresolved until answered in turn. The field
is REQUIRED — ``[]`` is the recorded claim "this answer spawned nothing", and an answer that
does not say is refused (his words: *"we should explicitly say 'and the answer spawned x, y
and z new questions' in some jsonic way that's not prose"* — a default ``[]`` made "nothing"
and "nobody thought about it" read the same). A pre-build record (before 2026-09-14)
carries the field as ``follow_ups`` (pre-2026-09-14); readers accept either. The exit condition is not here — it is the
BUILDME crossing gate (``build_inspector.buildme_has_no_open_questions``): a ticket with an
unresolved question citing it does not cross. "Until you have all the answers you need" as
physics.

WHO ANSWERS. Akien answers in chat and CC records it (caller class ``cc``, the words his),
or he runs ``cairn question answer`` from his own shell (caller class ``akien``); both are
accepted and the class rides the record and the journal (his answer to open-690330e1cfa6:
"yes it can come via chat ... those are all fine").

    cairn question open --ticket <id> "<question>" --why "<what it blocks>" [--born-of <qid>]
    cairn question answer <qid> "<his words>" --spawned none | --spawned "<question>" ...
    cairn question answer <qid> "<the finding>" --measured <record> --spawned none
    cairn question rebind <ticket-id>        questions bound to the ticket's intent berth → the id
    cairn question withdraw <qid> --duplicate-of <qid> --why "<why>"   a duplicate leaves, unanswered
    cairn question list [<ticket>]           open questions; for one ticket, its whole tree
    python3 -m cairn.tools.question.migrate  answers given before the door, copied in (migrate)
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from cairn.tools.artifact import artifact as door
from cairn.tools.base.address import ROOTS
from cairn.tools.base.ticket_file import find_ticket, read_ticket, rewrite_writes

QUESTIONS_DIR = Path(os.environ.get("CAIRN_QUESTIONS_DIR", ROOTS["commons"] / "questions"))
PREFIX = "open-"


class Refused(ValueError):
    """The door refuses — every lack named, nothing written."""


def _dir(root: Path | str | None) -> Path:
    return Path(root) if root is not None else QUESTIONS_DIR


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _path(qid: str, root: Path | str | None = None) -> Path:
    qid = qid if qid.startswith(PREFIX) else PREFIX + qid
    return _dir(root) / f"{qid}.json"


def _text(record: dict) -> str:
    return json.dumps(record, indent=2, ensure_ascii=False) + "\n"


def _land(writes: list, why: str) -> None:
    """Every write of one act, ``[(path, verb, text), ...]``, in one ``commons_client.write_all``
    (ticket f75814278cc8, outline 9.4.15): under the house commons that is ONE ask of codemother's
    commons machine and one commit, so a question and the ticket that names it land together;
    anywhere else (a scratch questions dir a proof hands the door) each goes through the artifact
    door and nothing is asked."""
    from cairn.devices.codemother.tools.commons_client.client import write_all
    write_all([(str(p), v, t) for p, v, t in writes], why)


def _write(path: Path, record: dict, *, verb: str, why: str) -> None:
    _land([(path, verb, _text(record))], why)


def _ticket_file(ticket: str) -> Path | None:
    """The ticket file an id names, or None. ``<commons>/tickets/<id>-*.json`` by id prefix —
    the ``transitions._find_ticket`` shape — over the door's roots, so the scratch world a
    proof hands the door is the world this reads. A berth path, a bare word, or an id with no
    file resolve to None: that is a real answer (the question side alone is written)."""
    if not isinstance(ticket, str) or not ticket or "/" in ticket:
        return None
    commons = door.roots().get("CairnCommons")
    if commons is None:
        return None
    tdir = commons / "tickets"
    return find_ticket(ticket, tdir) if tdir.is_dir() else None


def _main_checkout(repo: Path) -> Path:
    """The main checkout behind ``repo``: itself when its ``.git`` is a directory or absent; when
    ``.git`` is a file (``gitdir: <common>/worktrees/<n>``, a linked worktree) the common dir
    comes from that gitdir's ``commondir`` file and the main checkout is its parent. No
    subprocess — the two files git itself writes say it."""
    g = repo / ".git"
    if not g.is_file():
        return repo
    text = g.read_text(encoding="utf-8").strip()
    gitdir = Path(text.partition("gitdir:")[2].strip())
    gitdir = gitdir if gitdir.is_absolute() else (repo / gitdir)
    cd = gitdir / "commondir"
    common = (gitdir / cd.read_text(encoding="utf-8").strip()) if cd.is_file() else gitdir.parent.parent
    return common.resolve().parent


def durable_roots() -> dict[str, Path]:
    """The roots a measurement may cite (ticket bec37ac3ae5d): ``{scheme: root}`` keyed by the
    dataref schemes of outline 17.28.1.1. Read from the artifact door's roots — the world
    ``_ticket_file`` reads, so a proof's scratch world is the door's — followed through ``.git``
    to the main checkout: from inside a worktree the door names the worktree, which is cleared
    when its work lands, so it is never a durable root."""
    r = door.roots()
    repo = Path(r["cairn"]).resolve()
    main = _main_checkout(repo)
    commons = Path(r["CairnCommons"]) if main == repo else main.parent / "CairnCommons"
    return {"cairn": main, "cairncommons": commons.resolve(), "instance": ROOTS["instance"].resolve()}


def measured_address(measured: str) -> str | None:
    """``<scheme>:///<posix relative path>`` for a record inside a durable root, the first in the
    order cairn, cairncommons, instance; None when it sits under none of them."""
    p = Path(measured).expanduser().resolve()
    for scheme, root in durable_roots().items():
        try:
            rel = p.relative_to(root)
        except ValueError:
            continue
        return f"{scheme}:///{rel.as_posix()}"
    return None


def _link_writes(ticket: str, qid: str) -> list:
    """The ticket-side end of the link, as the writes that land it: the ticket's ``questions``
    gains ``qid`` under the ``cast`` verb. A list appends (idempotent: already there, no
    writes); a ``"none, because ..."`` string or None becomes ``[qid]``; ``{q, a}`` prose entries
    already in a list are left alone. [] when no ticket file exists."""
    tk = _ticket_file(ticket)
    if tk is None:
        return []
    doc = read_ticket(tk)
    have = doc.get("questions")
    if isinstance(have, list):
        if qid in have:
            return []
        have = list(have) + [qid]
    else:
        have = [qid]
    doc["questions"] = have
    return rewrite_writes(tk, doc, verb="cast")


def _link_to_ticket(ticket: str, qid: str, *, why: str) -> Path | None:
    """``_link_writes`` landed on its own. Returns the ticket path, or None when no ticket file
    exists."""
    writes = _link_writes(ticket, qid)
    if writes:
        _land(writes, why)
    return _ticket_file(ticket)


def links_of(doc: dict) -> list[str]:
    """The question ids a ticket document links — only ``open-*`` strings count."""
    have = doc.get("questions")
    if not isinstance(have, list):
        return []
    return [x for x in have if isinstance(x, str) and x.startswith(PREFIX)]


def spawned_of(record: dict) -> list[str]:
    """The ids an answer spawned; pre-2026-09-14 records say ``follow_ups``."""
    have = record.get("spawned")
    if have is None:
        have = record.get("follow_ups")  # pre-2026-09-14 records
    return [x for x in (have or []) if isinstance(x, str)]


def read(qid: str, root: Path | str | None = None) -> dict:
    p = _path(qid, root)
    if not p.exists():
        raise Refused(f"no question {qid!r} under {p.parent}")
    return json.loads(p.read_text(encoding="utf-8"))


def open_question(ticket: str, question: str, why_it_blocks: str, *,
                  raised_by: str | None = None, born_of: str | None = None,
                  source: str | None = None, root: Path | str | None = None) -> dict:
    """Open one question against a ticket. Returns the record as written."""
    lacks = []
    if not (isinstance(ticket, str) and ticket.strip()):
        lacks.append("ticket: the id of the ticket or intention this question is bound to")
    if not (isinstance(question, str) and question.strip().endswith("?")):
        lacks.append("question: a question ends with '?' — a statement is not one")
    if not (isinstance(why_it_blocks, str) and why_it_blocks.strip()):
        lacks.append("why_it_blocks: what the build cannot settle without the answer")
    if born_of is not None and not _path(born_of, root).exists():
        lacks.append(f"born_of: {born_of!r} is not a question under {_dir(root)}")
    if lacks:
        raise Refused("question refused — " + "; ".join(lacks))
    qid = PREFIX + uuid.uuid4().hex[:12]
    who = door.caller()
    record = {
        "id": qid, "date": _now()[:10], "ticket": ticket.strip(),
        "question": question.strip(), "why_it_blocks": why_it_blocks.strip(),
        "raised_by": raised_by or f"{who['class']} ({who.get('unit') or who.get('cgroup')})",
        "born_of": born_of if born_of is None else (born_of if born_of.startswith(PREFIX) else PREFIX + born_of),
        "source": source, "resolved": False,
        "answer": None, "answered_by": None, "answered_at": None, "spawned": None,
    }
    why = f"question for Akien bound to {ticket}" + (f", born of {born_of}" if born_of else "")
    # the other end, in the same act and the same commit — a question about a ticket is named by
    # the ticket (f75814278cc8: one ask, so question_links_agree never reads one end alone)
    _land([(_path(qid, root), "question", _text(record))] + _link_writes(record["ticket"], qid),
          f"{qid} opened: {why}")
    return record


def operator(ticket: str, question: str, why_it_blocks: str, *,
             source: str = "librarian ask", root: Path | str | None = None) -> dict:
    """The escalation rung of `cairn librarian ask` (ticket cd8096f9eeca, D7): a question
    nothing on record answers goes to Akien's inbox as an ordinary open question, stamped
    with where it came from. A named alias of ``open_question`` — this door stays the only
    writer of the lane; ask calls it, never writes a record itself."""
    return open_question(ticket, question, why_it_blocks, source=source, root=root)


def answer(qid: str, words: str, *, spawned: list[str] | tuple[str, ...] | None = None,
           spawned_why: str | None = None, measured: str | None = None,
           root: Path | str | None = None) -> dict:
    """Record his answer verbatim, and what it spawned; open each spawned question born of
    this one on the same ticket.

    ``measured`` is the OTHER answerer: a record on disk that settles the question. Law 9
    (ruling 2026-08-15): *"anything settled by measurment trumps approvals by even me"* —
    so a measurement closes a question without his gate, and the record says so:
    ``answered_by`` reads ``measurement: <record>``, never "Akien", and ``words`` are the
    finding in the recorder's words, not his. The record must exist when the answer is
    written — a citation of nothing is a claim, not a measurement (Law 3) — and inside a durable
    root (``durable_roots``), recorded as its dataref address (outline 17.28.1.1), so the citation
    resolves on every box after the worktree or scratch dir that held it is gone (ticket
    bec37ac3ae5d). A record in the instance root is refused: instance space is one box's, and
    the answer is shared, so the record berths in ``CairnCommons/measurements/questions/``
    (ticket f99a691109d3).

    ``spawned`` is REQUIRED: ``[]`` records that the answer bore nothing; a list of questions
    opens each and records their ids. None is refused — an answer that does not say what it
    spawned is not a recorded claim, and the sieve cannot inspect a silence. The answer
    resolves THIS question; the spawned ones are new open questions — the loop goes around
    again, and the ticket stays short of BUILDME until they are answered too.
    """
    lacks = []
    if not (isinstance(words, str) and words.strip()):
        lacks.append("the answer is his words, verbatim, and they are empty")
    if spawned is None or not isinstance(spawned, (list, tuple)):
        lacks.append("spawned: [] (this answer bore no new question) or the questions it bore "
                     "— an answer says what it spawned, or it is not recorded")
    elif any(not (isinstance(q, str) and q.strip().endswith("?")) for q in spawned):
        lacks.append("spawned: each entry is a question and ends with '?'")
    if measured is not None and not (isinstance(measured, str) and measured.strip()
                                     and Path(measured).expanduser().is_file()):
        lacks.append(f"measured: {measured!r} is not a record on disk — a measurement "
                     "answers by citing what it read")
    address = None
    if measured is not None and not lacks:
        address = measured_address(measured)
        if address is None:
            lacks.append(f"measured: {measured!r} is inside no durable root "
                         f"({', '.join(f'{k}:/// = {v}' for k, v in durable_roots().items())}) — "
                         "a worktree or scratch record is gone once its work lands, and the "
                         "answer would cite nothing (Law 3)")
        elif address.startswith("instance:///"):
            lacks.append(f"measured: {measured!r} is in one box's instance space ({address}) — "
                         "the answer lives in the shared commons, so its record must too: copy it "
                         "into CairnCommons/measurements/questions/ through the artifact door and "
                         "cite it there (ticket f99a691109d3; measured 2026-11-30, 5 of 420 answers "
                         "cited files only akiendell held)")
    if lacks:
        raise Refused("answer refused — " + "; ".join(lacks))
    record = read(qid, root)
    if record.get("resolved"):
        raise Refused(f"answer refused — {record['id']} is already answered "
                      f"({record.get('answered_at')}); a second answer is a new question")
    who = door.caller()
    born = []
    for q in spawned:
        child = open_question(record["ticket"], q,
                              spawned_why or f"born of the answer to {record['id']}",
                              born_of=record["id"], source=record.get("source"), root=root)
        born.append(child["id"])
    record.pop("follow_ups", None)  # pre-2026-09-14 records
    by = f"measurement: {address}" if measured else "Akien"
    record.update({
        "resolved": True, "answer": words.strip(),
        "answered_by": f"{by}, recorded by caller class {who['class']}",
        "answered_at": _now(), "spawned": born,
    })
    if measured:
        record["measured"] = address
    _write(_path(record["id"], root), record, verb="answer",
           why=f"{'a measurement' if measured else 'Akien'} answered {record['id']}" +
               (f"; spawned {len(born)} question(s)" if born else "; spawned none"))
    return record


def migrate(ticket: str, question: str, answer_words: str, *, date: str, answered_at: str,
            source: str, raised_by: str, answered_by: str = "Akien", extra: dict | None = None,
            root: Path | str | None = None) -> dict:
    """Open-and-resolve in one journaled act: a question answered BEFORE this door existed —
    a ruling under ``decisions/``, a ticket decision line citing him, a chat turn — copied into
    the corpus (ticket d23356c26e7d). It is a translation, so it names what it translates:
    ``source`` is the path (or transcript#uuid) it came from, and ``date`` / ``answered_at``
    are the SOURCE's, never the clock's. The answer is copied byte for byte — nothing strips it.

    Idempotent on (ticket, source): a record already carrying both is returned with
    ``"migrated": False`` and nothing is written, so a second run writes 0 records. Returns
    the record, ``"migrated": True`` when this call wrote it. The ticket-side end of the link
    is written as ``open_question`` writes it (no ticket file → the question side only)."""
    lacks = []
    if not (isinstance(ticket, str) and ticket.strip()):
        lacks.append("ticket: the ticket (or the source's own id) the answer is bound to")
    if not (isinstance(question, str) and question.strip().endswith("?")):
        lacks.append("question: a question ends with '?' — a statement is not one")
    if not (isinstance(answer_words, str) and answer_words.strip()):
        lacks.append("answer: the source's words, verbatim, and they are empty")
    if not (isinstance(source, str) and source.strip()):
        lacks.append("source: the path a migrated answer came from — a copy names its original")
    for name, v in (("date", date), ("answered_at", answered_at)):
        if not (isinstance(v, str) and len(v) >= 10 and v[:4].isdigit() and v[4] == "-"):
            lacks.append(f"{name}: the source's date (YYYY-MM-DD...), not the clock's — got {v!r}")
    if not (isinstance(raised_by, str) and raised_by.strip()):
        lacks.append("raised_by: who put the question")
    if lacks:
        raise Refused("migrate refused — " + "; ".join(lacks))
    for q in _all(root):
        if q.get("ticket") == ticket.strip() and q.get("source") == source:
            return {**q, "migrated": False}
    who = door.caller()
    qid = PREFIX + uuid.uuid4().hex[:12]
    record = {
        "id": qid, "date": date[:10], "ticket": ticket.strip(),
        "question": question.strip(), "why_it_blocks": "answered before the question door "
        "existed; migrated into the corpus so the system reads its Q&A in one place",
        "raised_by": raised_by.strip(), "born_of": None, "source": source, "resolved": True,
        "answer": answer_words,
        "answered_by": f"{answered_by}, migrated by caller class {who['class']}",
        "answered_at": answered_at, "spawned": [],
        **(extra or {}),
    }
    _land([(_path(qid, root), "answer", _text(record))] + _link_writes(record["ticket"], qid),
          f"migrated {source} into the corpus as {qid}, bound to {ticket.strip()}")
    return {**record, "migrated": True}


def note(qid: str, text: str, *, by: str, root: Path | str | None = None) -> dict:
    """Append a note — a measurement taken while the question stands open — to its ``notes``
    list (db99e97f7b4f). A note is not an answer: it resolves nothing. Refused on an answered
    question, on empty text, and on an empty ``by``; a refusal writes nothing."""
    lacks = []
    if not (isinstance(text, str) and text.strip()):
        lacks.append("the note's text is empty")
    if not (isinstance(by, str) and by.strip()):
        lacks.append("by: a note names who took it")
    if lacks:
        raise Refused("note refused — " + "; ".join(lacks))
    record = read(qid, root)
    if record.get("resolved"):
        raise Refused(f"note refused — {record['id']} is already answered "
                      f"({record.get('answered_at')}); a measurement after the answer is a new question")
    record["notes"] = list(record.get("notes") or []) + [
        {"text": text.strip(), "by": by.strip(), "at": _now()}]
    _write(_path(record["id"], root), record, verb="cast",
           why=f"note on {record['id']} by {by.strip()}")
    return record


def withdraw(qid: str, *, duplicate_of: str, why: str,
             root: Path | str | None = None) -> dict:
    """Withdraw an open question that duplicates another on the same ticket (ticket <TID>).

    Measured 2026-11-16: Q#119 and Q#116 each stood twice, once opened by hand and once by
    ``cairn outlinecheck``, and both copies held BUILDME. The door had no move but answering
    one, so a duplicate could leave the inbox only by a decision nobody made. e1d3fd0f2aab
    stopped the outline check from opening one. A question opened twice by hand still has
    no way out, and this is that way.

    A withdrawal RESOLVES the question, so it stops holding the BUILDME lane, but it carries
    NO ANSWER: ``answer`` stays None and ``withdrawn`` names the question that stands in its
    place. Nothing was decided here, so nothing here may be cited as a decision. The
    decision is the answer to ``duplicate_of``. Refused, with every lack named, when: the
    question is already resolved; ``duplicate_of`` is itself, missing, on another ticket, or
    itself withdrawn; or ``why`` is empty. The ticket-side link stays: the record still names
    the ticket and the ticket still names it."""
    lacks = []
    if not (isinstance(why, str) and why.strip()):
        lacks.append("why: what makes it a duplicate")
    record = read(qid, root)
    if record.get("resolved"):
        lacks.append(f"{record['id']} is already resolved ({record.get('answered_at') or 'withdrawn'}); "
                     "only an open question is withdrawn")
    dup = duplicate_of if str(duplicate_of).startswith(PREFIX) else PREFIX + str(duplicate_of)
    keep = None
    if dup == record["id"]:
        lacks.append("duplicate_of: a question is not a duplicate of itself")
    else:
        try:
            keep = read(dup, root)
        except Refused:
            lacks.append(f"duplicate_of: no question {dup!r} under {_dir(root)}")
    if keep is not None:
        if keep.get("ticket") != record.get("ticket"):
            lacks.append(f"duplicate_of: {dup} is on {keep.get('ticket')!r}, not {record.get('ticket')!r}; "
                         "a duplicate is on the same ticket")
        if keep.get("withdrawn"):
            lacks.append(f"duplicate_of: {dup} is itself withdrawn; name the question that stands")
    if lacks:
        raise Refused("withdraw refused — " + "; ".join(lacks))
    who = door.caller()
    record.update({"resolved": True, "answer": None, "spawned": [],
                   "withdrawn": {"duplicate_of": dup, "why": why.strip(),
                                 "by": f"caller class {who['class']}", "at": _now()}})
    _write(_path(record["id"], root), record, verb="answer",
           why=f"{record['id']} withdrawn as a duplicate of {dup}: {why.strip()}")
    return record


def rebind(ticket: str, root: Path | str | None = None) -> list[dict]:
    """Move every question bound to the ticket's intent berth path onto the ticket id, and
    write the ticket-side end for each. Fired at /sorted step 5, once the ticket file exists
    (charter edge (a): a question raised at /intent has no id yet — the berth path is the
    only name it can carry, and the cast is the moment the real name appears). Returns the
    records rebound; [] when the ticket carries no berth or nothing is bound to it."""
    tk = _ticket_file(ticket)
    if tk is None:
        raise Refused(f"rebind refused — no ticket file for {ticket!r} under {door.roots().get('CairnCommons')}/tickets")
    doc = read_ticket(tk)
    berth = _fold(doc.get("intent_berth"))
    if not isinstance(berth, str) or "/" not in berth:
        return []
    out = []
    for q in _all(root):
        if _fold(q.get("ticket")) != berth or q.get("unreadable"):
            continue
        q["ticket"] = ticket
        _land([(_path(q["id"], root), "question", _text(q))] + _link_writes(ticket, q["id"]),
              f"{q['id']} rebound from intent berth to ticket {ticket} at /sorted")
        out.append(q)
    return out


def _berth_of(ticket: str) -> str | None:
    tk = _ticket_file(ticket)
    if tk is None:
        return None
    try:
        berth = read_ticket(tk).get("intent_berth")
    except (OSError, ValueError):
        return None
    berth = _fold(berth)
    return berth if isinstance(berth, str) and "/" in berth else None


def _fold(p):
    """A berth path with its separators folded to forward slashes, the fold a crossing's proof
    paths already take (cross.posix_proofs, ticket 703d3ec3619c): a ticket cast on Windows
    stores ``C:\\Users\\...`` while its question may name ``C:/Users/...``, the same file
    (ticket 32a38d536b1a). Anything but a string comes back unchanged."""
    if not isinstance(p, str):
        return p
    from cairn.tools.base.cross import posix_proofs
    return posix_proofs([p])[0]


def _all(root: Path | str | None = None) -> list[dict]:
    d = _dir(root)
    out = []
    for p in sorted(d.glob(f"{PREFIX}*.json")) if d.exists() else []:
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            # Law 7: an unreadable question counts as UNRESOLVED — it cannot be read as answered.
            out.append({"id": p.stem, "ticket": None, "question": "UNREADABLE — counts as unresolved",
                        "resolved": False, "unreadable": True})
    return out


def open_for(ticket: str, root: Path | str | None = None) -> list[dict]:
    """Every unresolved question citing the ticket — what the BUILDME gate reads. A question
    still bound to the ticket's intent berth path (opened at /intent, not yet rebound) counts:
    the lane holds either way, and rebind only changes the name on the record."""
    names = {ticket}
    berth = _berth_of(ticket)
    if berth:
        names.add(berth)
    return [q for q in _all(root) if not q.get("resolved") and _fold(q.get("ticket")) in names]


def for_ticket(ticket: str, root: Path | str | None = None) -> list[dict]:
    """Every question citing the ticket (or its intent berth), answered or not."""
    names = {ticket}
    berth = _berth_of(ticket)
    if berth:
        names.add(berth)
    return [q for q in _all(root) if _fold(q.get("ticket")) in names]


def list_open(root: Path | str | None = None) -> list[dict]:
    return [q for q in _all(root) if not q.get("resolved")]


def render(records: list[dict]) -> str:
    """One line per question for a human: the id, the ticket, and the question itself —
    the inbox renders the same shape (the operator reads the question, not its id)."""
    lines = []
    for q in records:
        head = f"{q.get('id', '?')}  [{q.get('ticket') or '-'}]"
        lines.append(f"{head}  {q.get('question', '')}")
        if q.get("born_of"):
            lines.append(f"{' ' * len(head)}  born of {q['born_of']}")
        for n in q.get("notes") or []:
            lines.append(f"{' ' * len(head)}  note {n.get('at')} ({n.get('by')}): {n.get('text')}")
        if q.get("resolved"):
            lines.append(f"{' ' * len(head)}  answered {q.get('answered_at')}: {q.get('answer')}")
    return "\n".join(lines)


def render_tree(records: list[dict], roots_ids: list[str] | None = None, indent: int = 0) -> str:
    """The questions as a tree: question → spawned → spawned. Each line carries the id,
    open|answered, and the question; an answered one shows its answer and what it spawned
    (``spawned: none`` when the recorded claim is []). ``roots_ids`` limits the top level to
    the ids a ticket links, in that order; otherwise every record with no parent is a root."""
    by_id = {q.get("id"): q for q in records}
    if roots_ids is None:
        roots_ids = [q["id"] for q in records if not q.get("born_of") or q["born_of"] not in by_id]
    out = []
    seen: set = set()

    def walk(qid: str, depth: int) -> None:
        pad = "  " * (indent + depth)
        q = by_id.get(qid)
        if q is None:
            out.append(f"{pad}{qid}  MISSING — the link names a record that does not exist")
            return
        if qid in seen:
            return
        seen.add(qid)
        state = "answered" if q.get("resolved") else "OPEN"
        out.append(f"{pad}{qid}  [{state}]  {q.get('question', '')}")
        if q.get("resolved"):
            out.append(f"{pad}  answer: {q.get('answer')}")
            kids = spawned_of(q)
            if kids:
                out.append(f"{pad}  spawned:")
                for k in kids:
                    walk(k, depth + 2)
            elif "spawned" in q:
                out.append(f"{pad}  spawned: none")
            else:  # a pre-2026-09-14 record: follow_ups defaulted, nobody claimed "none"
                out.append(f"{pad}  spawned: unrecorded (answered before the claim was required)")

    for r in roots_ids:
        walk(r, 0)
    return "\n".join(out)
