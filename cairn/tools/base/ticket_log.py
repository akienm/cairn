"""ticket_log — a ticket's trail, appended to its log through one door (ticket 76da3a283277).

A ticket is two files (Akien 2026-10-10, "Flat plan + .log.jsonl"): the PLAN
``tickets/<id>-<slug>.json`` — "always the 'current what to do' all questions answered, all
intentions clear", rewritten in place — and the LOG ``tickets/<id>-<slug>.log.jsonl`` beside
it — "the questions and the answering of them", one JSON object per line, only ever grown.

The plan's field set and the log's kinds are declared ONCE, in the store charter beside the
plans (``_charter+why.json``: ``plan_fields``, ``log_kinds``); this module reads them there and
keeps no second copy. Every line is ``{kind, at, actor, **body}`` and lands through the
artifact door, whose ``.jsonl`` rule (9df0f230a087) refuses any write that is not a pure
append — so "append-only" is the door's physics, not this module's promise.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

_RESERVED = ("kind", "at", "actor")

# The two v1 trail fields with their own log kinds; every other non-plan key is a 'field'.
_PHASE_WRITES = "phase_writes"
_REHEARSAL = "rehearsal"

# The plan's one statement of intent, and the v1 keys that carried it, in precedence order.
_INTENTION = "intention"
_INTENTION_V1 = ("intent", "what")


# The store charter's field readers live in ticket_file, the light module the inspector reads
# tickets through: ticket_log reaches the crossing (append_log asks codemother's commons client),
# so ticket_file must not import them from here (ticket 6f2c9a181948).
from cairn.tools.base.ticket_file import (  # noqa: E402,F401 — re-exported for every caller
    _LIVE_CHARTER, _charter, log_fields, log_kinds, plan_fields, state_fields)
from cairn.tools.base.ticket_file import (  # noqa: E402,F401 — the log readers
    _plan, field_value, log_path, read_log)


def _line(plan: Path, kind: str, body: dict, actor: str, at: str) -> dict:
    if kind not in log_kinds(plan):
        raise ValueError(f"log kind {kind!r} is not declared in {plan.parent / '_charter+why.json'} "
                         f"log_kinds {sorted(log_kinds(plan))}; nothing written")
    clash = [k for k in _RESERVED if k in body]
    if clash:
        raise ValueError(f"log body keys {clash} are reserved for the line envelope; nothing written")
    return {"kind": kind, "at": at, "actor": actor, **body}


def _log_text(plan: Path, lines: list[dict]) -> tuple[Path, str]:
    """The log path beside ``plan`` and its standing text with ``lines`` after it: the one
    spelling of an appended log, so every writer lands the same bytes for the same lines."""
    log = log_path(plan)
    old = log.read_bytes().decode("utf-8") if log.exists() else ""
    return log, old + "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n"
                              for x in lines)


def _append_lines(plan: Path, lines: list[dict], why: str) -> dict:
    from cairn.tools.artifact import artifact as door
    log, text = _log_text(plan, lines)
    return door.write(log, text.encode("utf-8"), verb="append", why=why, count=len(lines))


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def append_log(ticket: str | Path, kind: str, body: dict, *, actor: str, why: str) -> dict:
    """Append one ``{kind, at, actor, **body}`` line to the ticket's log, as one write of
    codemother's commons client (ticket f023e1cfead6, outline 9.4.15).

    Under the house commons the line is one ask of her commons machine, which lands the old log
    plus that line as its own commit on main; the house tree is never left dirty. Under a scratch
    tickets dir the client writes locally through the artifact door and asks nothing. The text is
    ``log_write``'s for the same line. Refuses (ValueError, nothing written) a kind the charter
    does not declare and a body key that would overwrite the envelope; a refused ask raises the
    client's ``CommonsAskRefused`` (Law 7). Returns the line written."""
    from cairn.devices.codemother.tools.commons_client import client as commons_client
    plan = _plan(ticket)
    line = _line(plan, kind, dict(body), actor, _now())
    log, text = _log_text(plan, [line])
    commons_client.write(log, "append", text, why)
    return line


def log_write(ticket: str | Path, entries: list[tuple[str, dict]], *,
              actor: str) -> tuple[Path, str, str]:
    """The ``(path, "append", text)`` write that appending ``entries`` (``(kind, body)`` pairs,
    one ``_now()`` for all) lands: the standing log's text with the new lines after it, the
    bytes ``append_log`` writes for the same lines. Writes nothing; for one
    ``commons_client.write_all`` beside the state it travels with (ticket 73b68bf50b28, D3).
    Refuses as ``append_log`` does (ValueError) an undeclared kind or a reserved body key."""
    plan = _plan(ticket)
    at = _now()
    lines = [_line(plan, kind, dict(body), actor, at) for kind, body in entries]
    log, text = _log_text(plan, lines)
    return log, "append", text


def split(ticket: str | Path, *, actor: str, why: str) -> dict:
    """Move every v1 trail item off a plan into its log, losslessly; idempotent.

    - each top-level key in state_fields -> the state file beside the plan, merged over the
      one standing there (ticket 284798998ab0; counted as kind 'state');
    - each other top-level key outside plan_fields -> kind 'field' {field, value};
    - each entry of a non-empty ``phase_writes`` list -> kind 'phase_write' {record};
    - a string ``rehearsal`` pointer -> kind 'rehearsal' {record};
    - each decision (or outcome) carrying 'retired' -> kind 'decision_retired' {decision} (whole);
    - a plan then left with no 'intention' takes a v1 string 'intent', else 'what', as it,
      with one kind 'renamed' {from, to[, was]} line (the v1 key's 'field' line stays too;
      a blank 'intention' it replaces rides as ``was``).

    An empty or non-list ``phase_writes`` and a non-string ``rehearsal`` go as 'field' lines,
    so ``reconstruct`` returns them exactly. The log lines land first, then the plan is
    rewritten without what moved; a plan already v2-clean appends and writes nothing.
    Returns ``{'moved': {kind: count}}``."""
    from cairn.tools.artifact import artifact as door
    plan = _plan(ticket)
    doc = json.loads(plan.read_text(encoding="utf-8"))
    keep = set(plan_fields(plan))
    to_state = set(state_fields(plan))
    at = _now()
    lines: list[dict] = []
    new = {}
    state = {}
    for key, value in doc.items():
        if key in to_state:
            state[key] = value
        elif key == _PHASE_WRITES and isinstance(value, list) and value:
            lines += [_line(plan, "phase_write", {"record": r}, actor, at) for r in value]
        elif key == _REHEARSAL and isinstance(value, str):
            lines.append(_line(plan, "rehearsal", {"record": value}, actor, at))
        elif key not in keep:
            lines.append(_line(plan, "field", {"field": key, "value": value}, actor, at))
        elif key in ("decisions", "outcomes") and isinstance(value, list):
            live = []
            for d in value:
                if isinstance(d, dict) and "retired" in d:
                    lines.append(_line(plan, "decision_retired", {"decision": d}, actor, at))
                else:
                    live.append(d)
            new[key] = live
        else:
            new[key] = value
    stood = {"was": new[_INTENTION]} if _INTENTION in new else {}
    named = _name_intention(new, [*read_log(plan, "field"), *lines])
    if named:
        body = {"from": named, "to": _INTENTION, **stood}
        lines.append(_line(plan, "renamed", body, actor, at))
    moved: dict[str, int] = {}
    for x in lines:
        moved[x["kind"]] = moved.get(x["kind"], 0) + 1
    if state:
        moved["state"] = len(state)
    if not lines and not state:
        return {"moved": moved}
    if lines:
        _append_lines(plan, lines, why)
    if state:
        from cairn.tools.base.ticket_file import state_path, write_state  # at call time
        sp = state_path(plan)
        standing = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
        write_state(plan, {**standing, **state}, why=why, verb="cast")
    raw = plan.read_bytes()
    door.write_json(plan, new, verb="cast", why=why, ensure_ascii=not _has_non_ascii(raw),
                    newline=raw.endswith(b"\n"))
    return {"moved": moved}


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _name_intention(new: dict, field_lines: list[dict]) -> str | None:
    """A plan left with no 'intention' (absent, or blank: it states nothing) takes a v1 string
    'intent', else a string 'what', as its one statement of intent (29569fca68a3, CC's call
    per Akien 2026-10-09: one key, renamed once, at the split). The v1 key's own 'field' line
    stays in the log; a non-string value is trail and is never promoted. Returns the key
    renamed, or None. Mutates ``new``."""
    if not _blank(new.get(_INTENTION)):
        return None
    values = {x["field"]: x["value"] for x in field_lines if x.get("kind") == "field"}
    for key in _INTENTION_V1:
        if isinstance(values.get(key), str) and values[key].strip():
            new[_INTENTION] = values[key]
            return key
    return None


def _has_non_ascii(raw: bytes) -> bool:
    return any(b > 127 for b in raw)


def reconstruct(plan_doc: dict, log: list[dict], state: dict | None = None) -> dict:
    """The v1 doc a split started from: the plan, then its ``state`` file's keys, plus every
    trail line put back.

    a 'renamed' line's ``to`` key leaves the plan, or takes back the blank ``was`` it replaced
    (its v1 key returns by its 'field' line);
    'field' values return to their keys; 'phase_write' records rebuild ``phase_writes`` in
    log order; the last 'rehearsal' record is the pointer; retired decisions rejoin the live
    ones (the outcomes, when the plan carries them) in ``n`` order (the corpus measured 2026-10-10: every decisions list carrying a
    retired line is sorted by integer n)."""
    doc = {**plan_doc, **(state or {})}
    for x in log:
        if x.get("kind") == "renamed":
            if "was" in x:
                doc[x["to"]] = x["was"]
            else:
                doc.pop(x["to"], None)
    pw = [x["record"] for x in log if x.get("kind") == "phase_write"]
    if pw:
        doc[_PHASE_WRITES] = pw
    reh = [x["record"] for x in log if x.get("kind") == "rehearsal"]
    if reh:
        doc[_REHEARSAL] = reh[-1]
    for x in log:
        if x.get("kind") == "field":
            doc[x["field"]] = x["value"]
    retired = [x["decision"] for x in log if x.get("kind") == "decision_retired"]
    if retired:
        # an outcomes plan takes its retired lines back into its outcomes (ticket 5c1e0a7d93b2)
        key = "outcomes" if "outcomes" in doc else "decisions"
        doc[key] = sorted([*doc.get(key, []), *retired], key=lambda d: d.get("n"))
    return doc


class FixmeAnswerRefused(ValueError):
    """``answer_fixme`` refused before writing anything; the message names the lack."""


def answer_fixme(ticket: str, n: int, text: str, *, by: str = "cc", house=None,
                 bus=None) -> dict:
    """THE FIXME ANSWER DOOR (ticket e1d5f00a2b6c): write ``{text, by, at}`` onto fixme entry
    ``n`` of ``ticket``, in its STATE file, so a shaped (outcomes) plan answers a kick-back
    without the decisions line its shape forbids. The inspector's ``crossing_fixme`` counts the
    answer when its ``at`` is at or after the latest kick-back. Refuses, writing nothing, a
    ticket that does not resolve, one with no fixme list, an ``n`` outside 1..N and a blank
    text. Returns the answer written.

    THE ANSWER COMMITS THROUGH THE ONE WRITER (ticket e4b145028ce4): the bytes ride
    ``commons_client.write``, so under the house commons the answer is the commons machine's one
    commit (``Commons-Writer: codemother``) and the house is left clean; anywhere else it goes
    through the artifact door. The bare door wrote and never committed, and a dirty house holds
    every crossing (measured 2026-12-17 on 1ab37721c46f). The door lived in the inspector until
    then; it moved here because the inspector is a judge that may reach no bus, and this module
    is the ticket writer that already does. ``house`` and ``bus`` pass through to the client."""
    from datetime import timezone
    from cairn.tools.base import ticket_file as _tf
    path = _tf.find_ticket(ticket) if isinstance(ticket, str) and ticket.strip() else None
    if path is None:
        raise FixmeAnswerRefused(f"no ticket file resolves for {ticket!r}; nothing was written")
    fixme = _tf.read_ticket(path).get("fixme")
    if not isinstance(fixme, list) or not fixme:
        raise FixmeAnswerRefused(f"ticket {ticket!r} has no fixme list to answer; nothing was written")
    if not (isinstance(n, int) and 1 <= n <= len(fixme)):
        raise FixmeAnswerRefused(f"ticket {ticket!r} has fixme entries 1..{len(fixme)}, not {n!r}; "
                                 "nothing was written")
    if not str(text or "").strip():
        raise FixmeAnswerRefused(f"a blank answer to FIXME {n} on {ticket!r} answers nothing; "
                                 "nothing was written")
    if not isinstance(fixme[n - 1], dict):
        raise FixmeAnswerRefused(f"fixme entry {n} on {ticket!r} is not an object; nothing was written")
    answer = {"text": str(text).strip(), "by": str(by or "cc"),
              "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    fixme = [dict(e) if isinstance(e, dict) else e for e in fixme]
    fixme[n - 1]["answer"] = answer
    from cairn.devices.codemother.tools.commons_client import client as commons_client
    sp, verb, body = _tf.state_write(path, {"fixme": fixme}, verb="answer")
    commons_client.write(sp, verb, body, f"{ticket}: FIXME {n} answered by {by}", bus=bus, house=house)
    return answer


def _main(argv: list[str]) -> int:
    import sys
    if argv[:1] == ["--answer-fixme"]:
        rest = argv[1:]
        by = "cc"
        if "--by" in rest:
            k = rest.index("--by")
            by, rest = rest[k + 1], rest[:k] + rest[k + 2:]
        if len(rest) == 3 and rest[1].isdigit():
            try:
                print(json.dumps(answer_fixme(rest[0], int(rest[1]), rest[2], by=by), indent=2))
            except FixmeAnswerRefused as e:
                print(f"refused: {e}", file=sys.stderr)
                return 1
            return 0
    print("usage: python3 -m cairn.tools.base.ticket_log --answer-fixme <ticket> <n> <text> "
          "[--by <who>]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    import sys
    sys.exit(_main(sys.argv[1:]))
