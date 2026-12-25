"""cc/shim.py — Claude Code's presence on the heartbeat.

CC's process is not started by this shim — CC starts itself. The shim gives CC
a rack address so the bus can deliver messages to it and the ground loop can
fire its probes. A shim without a device process behind it is honest, not broken:
the probes still fire (they read disk, not CC), and deliver() persists mail to
the instance mail directory so hooks can inject it into the next query.

tmux mode: when CC runs in a tmux session (superclaude --tmux), the shim can
detect idle state and inject commands. is_idle() reads the tmux pane; inject()
sends keys only when idle.

The idle poke (ticket 1e2640bad4dd): the mailcheck hook announces mail only inside
an active turn, so mail that lands while CC sits idle would wait unread. After
deliver() persists an envelope, poke_if_idle() reads Claude Code's own session
record for the session superclaude names <hostname>_cc_0 and, if it is idle,
launches one detached headless `claude -p` whose only act is SendMessage "you've
got mail". The content never rides the poke (Akien 2026-10-14: "we only use it
(if we can) to tell you that you've got mail. then you go read it"). One poke per
idle stretch: none after a poke until a consume. Every decision is ledgered.
"""

from __future__ import annotations

import json
import os
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

from cairn.tools.base import address
from cairn.tools.base.shim import BaseShim
from cairn.tools.windowless_spawn.windowless_spawn import detached_kwargs

_INSTANCE_ROOT = address.instance_path("cc", 0)
_MAIL_DIR = _INSTANCE_ROOT / "mail"
# The read berth: a message CC has read moves here unchanged, out of the unread mailbox (0319b5806020).
_READ_DIR = _INSTANCE_ROOT / "mail_read"
_LEDGER = _INSTANCE_ROOT / "mail_ledger.jsonl"
# Claude Code writes one <pid>.json per running session here (name, status idle|busy).
# It is Claude Code's internal record, so it is read defensively and never written.
_SESSIONS_DIR = Path.home() / ".claude" / "sessions"
_CLAUDE_CMD = ["claude"]
# THE PENDING-REBOOT FLAG (ticket 67edff8efd4d): the system device's 'reboot_pending' notice
# raises it, each session's `cairn cc reboot-ready <name>` marks it, its 'reboot_done' drops it.
# bin/cmd/mailcheck reads the same name beside the mailbox.
_REBOOT_FLAG = _INSTANCE_ROOT / "reboot_pending.json"
_CAIRN_ROOT = Path(__file__).resolve().parents[3]


def _is_answer(envelope: dict) -> bool:
    """A reply to an ask, and not a returned letter (ticket 5ffe256efdfb)."""
    body = envelope.get("body") if isinstance(envelope.get("body"), dict) else {}
    return bool(envelope.get("reply_to")) and not body.get("is_bounce")


def _ledger(event: dict, ledger: Path | None = None) -> None:
    """Append one line to the mail ledger: the record the mail probe counts, because
    consume_mail deletes what it reads and the mail folder cannot count deliveries."""
    p = Path(ledger) if ledger is not None else _LEDGER
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


class CCShim(BaseShim):

    def __init__(self, bus=None) -> None:
        super().__init__(bus=bus)

    @property
    def device_id(self) -> str:
        return "cc"

    def _start_device(self):
        return None

    def on_pulse(self, now, context: dict | None = None) -> dict:
        """The ordinary pulse, plus the review item when it is due (ticket 93ced771770e).
        Additive: a failing review read is recorded under its own key and never stops the pulse."""
        record = super().on_pulse(now, context)
        try:
            record["review"] = review_due(now)
        except Exception as exc:  # noqa: BLE001 — Law 7: loud in the record, the pulse goes on
            record["review"] = {"error": f"{type(exc).__name__}: {exc}"}
        return record

    # ── mail persistence ─────────────────────────────────────────────────
    # deliver() writes to disk so hooks can find waiting mail between queries.

    def deliver(self, envelope: dict):
        """Persist the envelope to the instance mail directory.

        CC is not started by the shim, so routing to a device is not possible.
        Instead, messages land as files that the mailcheck hook picks up.

        A REPLY IS ITS ASKER'S TO TAKE (ticket 5ffe256efdfb; the bus says the same for its no-receiver
        branch, ticket 6b1e13704e17). The asker correlates by ``reply_to`` and takes the answer off
        the bus; the copy written here was read by nobody, and 14,297 of them stood unread on
        2026-12-16. So a reply is ledgered as ``answered`` and not berthed. A bounce still berths:
        a returned letter must reach its sender."""
        now = datetime.now(timezone.utc)
        reboot = _REBOOT_VERBS.get(envelope.get("verb") or "")
        if reboot is not None and not _is_answer(envelope):
            return reboot(self, envelope)
        if _is_answer(envelope):
            _ledger({"event": "answered", "envelope": envelope.get("id"), "reply_to": envelope.get("reply_to"),
                     "at": now.isoformat(), "from": envelope.get("from", envelope.get("sender", "unknown"))})
            return {"persisted": False, "answered": envelope.get("reply_to")}
        _MAIL_DIR.mkdir(parents=True, exist_ok=True)
        msg_id = f"msg-{now.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}"
        record = {
            "id": msg_id,
            "received": now.isoformat(),
            "envelope": envelope,
        }
        path = _MAIL_DIR / f"{msg_id}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
        _ledger({"event": "delivered", "id": msg_id, "at": now.isoformat(),
                 "from": envelope.get("from", envelope.get("sender", "unknown"))})
        # Only the instance's own mailbox belongs to the named session; mail written
        # anywhere else (a proof's temp dir) is not its mail and pokes nobody.
        if _MAIL_DIR == _INSTANCE_ROOT / "mail":
            self.poke_if_idle()
        return {"persisted": True, "path": str(path)}

    # ── the pending reboot (ticket 67edff8efd4d) ─────────────────────────
    # The cc device decides nothing about the reboot: the notice and the done both arrive from
    # the system device, which also waits and raises the trouble (31c2f45d714d, outline
    # 6.6.3.8). Here a notice becomes a flag every session sees, and readiness is answered.

    def _reboot_pending(self, envelope: dict) -> dict:
        body = envelope.get("body") if isinstance(envelope.get("body"), dict) else {}
        flag = _read_flag()
        if flag is None:
            flag = {"at": datetime.now(timezone.utc).isoformat(), "host": body.get("host"),
                    "reason": body.get("reason"), "ready": {}}
            _write_flag(flag)
        # Only the instance's own flag belongs to its sessions, as with mail.
        if _REBOOT_FLAG == _INSTANCE_ROOT / "reboot_pending.json":
            self.poke_if_idle()
        return {"reboot_pending": True, "since": flag["at"]}

    def _reboot_done(self, envelope: dict) -> dict:
        flag = _read_flag()
        if flag is None:
            return {"reboot_done": False, "reason": "no reboot pending"}
        _ledger({"event": "reboot_done", "flag": flag, "envelope": envelope.get("id"),
                 "at": datetime.now(timezone.utc).isoformat()})
        Path(_REBOOT_FLAG).unlink(missing_ok=True)
        return {"reboot_done": True}

    def _reboot_readiness(self, envelope: dict) -> dict:
        reading = reboot_readiness()
        asker = envelope.get("sender") or envelope.get("from")
        if self._bus is not None and asker:
            self._bus.post(sender=self.device_id, to=asker, channel="personal",
                           why="reboot_readiness reply", body=reading, reply_to=envelope.get("id"))
        return reading

    # ── the idle poke ────────────────────────────────────────────────────

    @staticmethod
    def poke_target() -> str:
        """The session name superclaude gives CC (cairn/devices/cc/superclaude.py --name)."""
        from cairn.devices.system_rackmount.tools.host.host import host_name  # the system device names the box (6.6.3.7)
        return f"{host_name()}_cc_0"

    @staticmethod
    def session_state(target: str, sessions_dir: Path | str | None = None) -> str:
        """'idle', 'busy', 'ambiguous' (two sessions carry the name) or 'absent'.
        A missing dir or a torn record is never an error here: it is no session."""
        d = Path(sessions_dir) if sessions_dir is not None else _SESSIONS_DIR
        try:
            records = sorted(d.glob("*.json"))
        except OSError:
            return "absent"
        matches = []
        for p in records:
            try:
                rec = json.loads(p.read_text())
            except (json.JSONDecodeError, OSError):
                continue
            if isinstance(rec, dict) and rec.get("name") == target:
                matches.append(rec)
        if not matches:
            return "absent"
        if len(matches) > 1:
            return "ambiguous"
        return "idle" if matches[0].get("status") == "idle" else "busy"

    @staticmethod
    def _poked_since_consumed(ledger: Path) -> bool:
        last_poke = last_consume = -1
        try:
            lines = ledger.read_text().splitlines()
        except OSError:
            return False
        for i, line in enumerate(lines):
            try:
                event = json.loads(line).get("event")
            except (json.JSONDecodeError, AttributeError):
                continue
            if event == "poked":
                last_poke = i
            elif event == "consumed":
                last_consume = i
        return last_poke > last_consume

    def poke_if_idle(self) -> dict:
        """Tell an idle CC session it has mail; ledger the decision either way.
        Never raises: deliver() has already persisted the mail, and that stands."""
        target = self.poke_target()
        now = datetime.now(timezone.utc).isoformat()
        state = self.session_state(target)
        if state != "idle":
            reason = {"busy": "busy", "ambiguous": f"two sessions are named {target}",
                      "absent": f"no session named {target}"}[state]
            _ledger({"event": "not-poked", "reason": reason, "target": target, "at": now})
            return {"poked": False, "reason": reason}
        if self._poked_since_consumed(Path(_LEDGER)):
            _ledger({"event": "not-poked", "reason": "already poked", "target": target, "at": now})
            return {"poked": False, "reason": "already poked"}
        prompt = (f'Call SendMessage exactly once with to="{target}" and '
                  f'message="you\'ve got mail — {_MAIL_DIR}". Do nothing else.')
        try:
            subprocess.Popen(
                [*_CLAUDE_CMD, "-p", "--model", "haiku",
                 "--permission-mode", "bypassPermissions", prompt],
                cwd=str(_CAIRN_ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, **detached_kwargs())
        except OSError as exc:
            reason = f"launch failed: {exc}"
            _ledger({"event": "not-poked", "reason": reason, "target": target, "at": now})
            return {"poked": False, "reason": reason}
        _ledger({"event": "poked", "target": target, "at": now})
        return {"poked": True, "target": target}

    @staticmethod
    def mail_count(mail_dir: Path | str | None = None) -> int:
        """How many messages are pending, by name, opening none (ticket 136b7a517e17)."""
        d = Path(mail_dir) if mail_dir else _MAIL_DIR
        if not d.is_dir():
            return 0
        return sum(1 for _ in d.glob("msg-*.json"))

    @staticmethod
    def answered_mail(mail_dir: Path | str | None = None) -> list[Path]:
        """The berthed records that are replies to an ask, which a reply never is from 5ffe256efdfb on.
        The paths feed the recoverable delete, ``bin/cmd/trash``; nothing here removes a file.
        A record that will not parse is not an answer and stays."""
        d = Path(mail_dir) if mail_dir else _MAIL_DIR
        if not d.is_dir():
            return []
        out = []
        for p in sorted(d.glob("msg-*.json")):
            try:
                env = json.loads(p.read_text()).get("envelope")
            except (json.JSONDecodeError, OSError, AttributeError):
                continue
            if isinstance(env, dict) and _is_answer(env):
                out.append(p)
        return out

    @staticmethod
    def pending_mail(mail_dir: Path | str | None = None, limit: int | None = None) -> list[dict]:
        """Read pending mail from the instance directory; with ``limit``, only the first that many
        in name order are opened (ticket 136b7a517e17)."""
        d = Path(mail_dir) if mail_dir else _MAIL_DIR
        if not d.is_dir():
            return []
        messages = []
        names = sorted(d.glob("msg-*.json"))
        for p in names if limit is None else names[:limit]:
            try:
                messages.append(json.loads(p.read_text()))
            except (json.JSONDecodeError, OSError):
                continue
        return messages

    @staticmethod
    def read_mail(mail_dir: Path | str | None = None, read_dir: Path | str | None = None,
                  limit: int | None = None, ledger: Path | str | None = None) -> list[dict]:
        """Read the first ``limit`` pending messages in name order (all when None) and keep them
        (ticket 0319b5806020): each moves unchanged into the read berth and is ledgered
        ``consumed`` with ``how: read``, the line the mail probe counts. A message that will not
        parse stays where it is and is not ledgered. consume_mail, which deletes, is untouched."""
        d = Path(mail_dir) if mail_dir else _MAIL_DIR
        r = Path(read_dir) if read_dir else _READ_DIR
        if not d.is_dir():
            return []
        messages = []
        for p in sorted(d.glob("msg-*.json")):
            if limit is not None and len(messages) >= limit:
                break
            try:
                record = json.loads(p.read_text())
            except (json.JSONDecodeError, OSError):
                continue
            if not isinstance(record, dict):
                continue
            r.mkdir(parents=True, exist_ok=True)
            os.replace(p, r / p.name)
            messages.append(record)
            _ledger({"event": "consumed", "id": record.get("id", p.stem), "how": "read",
                     "at": datetime.now(timezone.utc).isoformat(),
                     "session": os.environ.get("CLAUDE_CODE_SESSION_ID", "")}, ledger)
        return messages

    @staticmethod
    def mail_line(record: dict) -> str:
        """One line for a message (ticket 0319b5806020): a certification names its ticket,
        component and crossing; any other record shows its subject, else its id."""
        env = record.get("envelope") if isinstance(record.get("envelope"), dict) else {}
        body = env.get("body") if isinstance(env.get("body"), dict) else {}
        if env.get("verb") == "certified" and body.get("ticket"):
            return (f"certified {body.get('ticket')} {body.get('component', '?')} "
                    f"{body.get('from', '?')} -> {body.get('to', '?')}")
        return str(record.get("subject") or record.get("id") or record.get("path") or "?")

    @staticmethod
    def consume_mail(mail_dir: Path | str | None = None) -> list[dict]:
        """Read and remove all pending mail, ledgering each read with the CC session."""
        d = Path(mail_dir) if mail_dir else _MAIL_DIR
        if not d.is_dir():
            return []
        messages = []
        for p in sorted(d.glob("msg-*.json")):
            try:
                record = json.loads(p.read_text())
                p.unlink()
            except (json.JSONDecodeError, OSError):
                continue
            messages.append(record)
            _ledger({"event": "consumed", "id": record.get("id", p.stem),
                     "at": datetime.now(timezone.utc).isoformat(),
                     "session": os.environ.get("CLAUDE_CODE_SESSION_ID", "")})
        return messages

    # ── tmux idle detection and command injection ────────────────────────

    @staticmethod
    def is_idle(session_name: str) -> bool:
        """Detect whether CC is idle in a tmux session.

        Reads the last line of the tmux pane. CC is idle when the pane ends with
        the input prompt ("> " or "$ ") and there is no running command. Returns
        False on any error (session not found, tmux not running)."""
        try:
            output = subprocess.run(
                ["tmux", "capture-pane", "-t", session_name, "-p"],
                capture_output=True, text=True, timeout=5,
            )
            if output.returncode != 0:
                return False
            lines = output.stdout.rstrip("\n").split("\n")
            if not lines:
                return False
            last = lines[-1].rstrip()
            return last.endswith("> ") or last.endswith("$ ") or last == ">"
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            return False

    @staticmethod
    def inject_command(session_name: str, command: str) -> dict:
        """Inject a command into an idle tmux CC session.

        Refuses if the session is not idle (never inject into an active session).
        Returns a dict with the outcome."""
        if not CCShim.is_idle(session_name):
            return {"injected": False, "reason": "session is not idle"}
        try:
            result = subprocess.run(
                ["tmux", "send-keys", "-t", session_name, command, "Enter"],
                capture_output=True, text=True, timeout=5,
            )
            if result.returncode != 0:
                return {"injected": False, "reason": f"tmux send-keys failed: {result.stderr}"}
            return {"injected": True, "command": command, "session": session_name}
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as exc:
            return {"injected": False, "reason": str(exc)}


# ── the pending reboot, read from disk (ticket 67edff8efd4d) ─────────────

_REBOOT_VERBS = {"reboot_pending": CCShim._reboot_pending, "reboot_done": CCShim._reboot_done,
                 "reboot_readiness": CCShim._reboot_readiness}


def _read_flag() -> dict | None:
    """The standing flag, or None. A torn flag reads as none rather than raising: the next
    notice rewrites it whole."""
    try:
        got = json.loads(Path(_REBOOT_FLAG).read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return got if isinstance(got, dict) else None


def _write_flag(flag: dict) -> None:
    p = Path(_REBOOT_FLAG)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(flag, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, p)


def _session_records() -> dict[str, str]:
    """name -> 'idle'|'busy' for every Claude Code session record (read, never written)."""
    out = {}
    try:
        paths = sorted(Path(_SESSIONS_DIR).glob("*.json"))
    except OSError:
        return out
    for p in paths:
        try:
            rec = json.loads(p.read_text())
        except (json.JSONDecodeError, OSError):
            continue
        if isinstance(rec, dict) and isinstance(rec.get("name"), str) and rec["name"]:
            out[rec["name"]] = "idle" if rec.get("status") == "idle" else "busy"
    return out


def reboot_ready(name: str) -> dict:
    """Mark session ``name`` ready in the standing flag; raises ValueError naming the refusal."""
    flag = _read_flag()
    if flag is None:
        raise ValueError("no reboot pending")
    if name not in _session_records():
        raise ValueError(f"no session record carries the name {name!r}")
    flag.setdefault("ready", {})[name] = datetime.now(timezone.utc).isoformat()
    _write_flag(flag)
    return {"ready": name, "since": flag.get("at")}


def reboot_readiness() -> dict:
    """{pending, since, sessions: {name: ready|idle|busy}, clear}: clear only while a flag
    stands and every session is idle or marked ready."""
    flag = _read_flag()
    ready = (flag or {}).get("ready") or {}
    sessions = {n: ("ready" if n in ready else st) for n, st in _session_records().items()}
    pending = flag is not None
    return {"pending": pending, "since": (flag or {}).get("at"), "sessions": sessions,
            "clear": pending and all(st in ("ready", "idle") for st in sessions.values())}


def reboot_ready_main(argv: list[str]) -> int:
    """``cairn cc reboot-ready <your session name>`` — after saving state."""
    if len(argv) != 1:
        print("usage: reboot-ready <your session name>")
        return 2
    try:
        got = reboot_ready(argv[0])
    except ValueError as exc:
        print(f"refused: {exc}")
        return 1
    print(json.dumps(got))
    return 0


# ── the briefing (ticket b88d4a8a0952) ───────────────────────────────────
# Akien 2026-12-12: "we can just have the hook ask the shim what you need to know." The
# session-open hook says one line; the rest is asked for here, cold from disk, so it answers
# with the bus down and spends no inference. Each source is read in its own try: a source
# that fails to read becomes a named item at the top, and never empties the briefing.
#
# THE PRIORITY RULE, fixed and written here (b88d outcome 2). Lower rank first; inside a
# rank, a fixit's own ``priority`` (lower first, 50 when it carries none), then the order the
# source gave. A broken reader ranks first because every rank below it may be missing items.
BRIEF_RANK = {"unreadable": 0, "fixit": 1, "review": 2, "question": 3, "mail": 4, "slate": 5}
# Context, not attention: the newest slate is always there, so it never makes the hook say
# "check messages". Every other kind does.
BRIEF_CONTEXT_KINDS = frozenset({"slate"})
BRIEF_DEFAULT_N = 10
_FIXIT_LEDGER = "trouble_fixits.jsonl"   # trouble id -> fixit id, written by 2c2e8f58a1c6
_BRIEFING_DIR = "briefing"               # standing items other steps write (93ced771770e)
_SLATE_PROGRAM = _CAIRN_ROOT / "bin" / "cmd" / "slate"


def _item(kind: str, text: str, read_at: str, priority: int = 50) -> dict:
    return {"kind": kind, "text": " ".join(str(text).split()), "read_at": str(read_at),
            "priority": priority}


def _brief_fixits(root: Path) -> list[dict]:
    """Each converted fixit CC has not judged yet, then one line for the live troubles that
    have no fixit (the next ``cairn cc brief`` casts them, ticket 2c2e8f58a1c6)."""
    out = []
    for fixit, rec in _fixit_ledger(root).items():
        if rec.get("verdict"):
            continue
        out.append(_item("fixit", f"fixit {fixit} from trouble {rec.get('trouble', '?')}: validate it",
                         f"CairnCommons/tickets/{fixit}-*.json", int(rec.get("priority", 50))))
    for refused in _CAST_REFUSED:
        out.append(_item("fixit", f"trouble {refused['trouble']} could not be cast as a fixit: "
                                  f"{'; '.join(refused['lacks'])[:300]}", refused["path"]))
    store = _trouble_store()
    have = {rec.get("trouble") for rec in _fixit_ledger(root).values()}
    n = sum(1 for t in _live_troubles(store) if t["id"] not in have)
    if n:
        out.append(_item("fixit", f"{n} live trouble(s), no fixit cast for them yet: "
                                  "cairn cc brief casts them", store))
    return out


# ── troubles become fixits (ticket 2c2e8f58a1c6) ──────────────────────────
# Akien 2026-12-12: "instead of having trouble tickets piling up, they have to be converted to
# fix-it tickets. That can be done automatically by the shim. And then they need to be gone over
# by you to prove that they're valid. But once they're fix it tickets, they become part of your
# workflow." So, when CC asks what it needs to know (``cairn cc brief``, an event and never the
# pulse, outline 5.8.3.4.3), each live trouble with no fixit in the ledger is cast as ONE bug
# fixit at THINKME (design: not workflow until CC validates it). The ledger is append-only, one
# JSON line per act, and folds by fixit. CC's verdict (``python3 -m cairn.devices.cc.shim fixit
# <id> valid <proof> | not-valid <why>``): valid needs a proof sealed red on disk (outline
# 17.11.7.2) and crosses the fixit to TICKETME naming that proof in ``fixes``; not valid leaves it
# at design with the why in ``fixme`` (outline 3.3.4). The trouble itself is never touched: it
# stays live until its originator marks it fixed (3.4.3.8), and troubles are read only through
# the trouble lane's published store tool (RULE 1).
#
# Where the doors write: None is the live default each door picks for itself; a proof points
# them at scratch.
FIXIT_ROOTS: dict = {"tickets": None, "berths": None, "trace": None, "repo": None, "commons": None}
FIXIT_WORKFLOW = "bug@v1: [THINKME:waiting] -> TICKETME -> BUILDME -> PROVEME -> PROVED"
_STORE_TOOL = "cairn/devices/trouble/tools/store/store.py"
_CAST_REFUSED: list[dict] = []      # this process's refused casts, briefed so none is lost


def _fixit_ledger(root: Path) -> dict:
    """The ledger folded by fixit: each fixit's records merged in order (a verdict line marks it
    judged). A torn line raises, so the briefing names the fixits source unreadable."""
    ledger = root / _FIXIT_LEDGER
    out: dict = {}
    if not ledger.exists():
        return out
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            out.setdefault(rec.get("fixit", "?"), {}).update(rec)
    return out


def _ledger_append(root: Path, rec: dict) -> None:
    root.mkdir(parents=True, exist_ok=True)
    with open(root / _FIXIT_LEDGER, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({**rec, "at": datetime.now(timezone.utc).isoformat()}) + "\n")


def _trouble_store() -> Path:
    from cairn.devices.trouble.tools.store import store
    env = os.environ.get("CAIRN_TROUBLES_DIR")
    return Path(env) if env else store.store_root()


def _live_troubles(top: Path) -> list[dict]:
    """Every live trouble, whole (its occurrences too), through the store tool."""
    from cairn.devices.trouble.tools.store import store
    store.live(root=top)                       # an absent store raises: absent is not zero
    return [t for t in store.listing(top) if t.get("standing", store.LIVE) == store.LIVE]


def _sorted_door():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_cc_sorted_door",
                                                  _CAIRN_ROOT / "skills" / "sorted" / "door.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _cast_fixit(trouble: dict, path: Path, box: str) -> str:
    """Cast one bug fixit for ``trouble`` through the sorted door and the casting door; returns
    its id. Raises the door's refusal."""
    from datetime import date
    from cairn.tools.base.transitions import cast_ticket
    tid = str(trouble["id"])
    first = (trouble.get("occurrences") or [{}])[0]
    detail = json.dumps(first, default=str)[:1500] if first else "no occurrence recorded"
    title = f"the trouble {tid} is fixed"
    because = f"none, because converted by CC's shim from {path} on {box} (read through {_STORE_TOOL})"
    how = (f"Diagnostic: trouble {tid} on box {box}, {path}. Validate it first: name a proof that "
           f"reproduces it, sealed red on disk (python3 -m cairn.devices.cc.shim fixit <id> valid "
           f"<proof>), or send it back to design naming why (python3 -m cairn.devices.cc.shim fixit "
           f"<id> not-valid \"<why>\"). Then fix it until that proof seals green; at PROVED report "
           f"the fix to the trouble's originator, who marks it fixed (outline 3.4.3.8). The shim "
           f"never clears the trouble.")
    packet = {
        "skill": "sorted", "title": title,
        "assumption_check": f"Measured by the trouble lane: {tid} stands live; first detail: {detail[:400]}",
        "builder_check": how, "children": because,
        "collision_check": f"none: the shim casts one fixit per trouble, keyed by trouble id in "
                           f"~/.cairn/devices/cc/0/{_FIXIT_LEDGER}",
        "disposition": "cast", "exit": "routed_forward",
        "falsifier_check": "1 outcome: the proof that reproduces the trouble seals green",
        "gates_bound": "bug: BUILDME entry gate (a fixit names its red, 17.11.7.2), PROVEME build "
                       "gate, PROVED exit gate",
        "missing_check": f"cast by CC's shim (ticket 2c2e8f58a1c6) from {path}; CC validates it before "
                         f"it is workflow",
        "node_class": "bug", "questions": because, "task_or_ticket": "ticket",
        "watchme": because, "workflow": FIXIT_WORKFLOW,
        "bullets": [{"text": f"trouble {tid} converted to a fixit for CC to validate", "stratum": "code"}],
    }
    door = _sorted_door()
    fired = door.fire(packet, berths=FIXIT_ROOTS["berths"], trace_root=FIXIT_ROOTS["trace"],
                      repo=FIXIT_ROOTS["repo"] or _CAIRN_ROOT, commons=FIXIT_ROOTS["commons"])
    if not fired.get("berth"):
        raise RuntimeError(f"the sorted door recorded no berth: {fired}")
    fid = uuid.uuid4().hex[:12]
    when = str(trouble.get("first_seen") or "")[:10] or date.today().isoformat()
    doc = {
        "id": fid, "title": title, "date": date.today().isoformat(), "owner": "CC",
        "owning_intention": "cairn/devices/cc/intention+why.json",
        "intention": f"the fault trouble {tid} diagnoses is fixed, so its originator can mark it fixed",
        "why": str(trouble.get("why") or f"trouble {tid} carries no why"),
        # The 3.4.3.8 parenthetical is the outline's own words, phrase by phrase (ticket cbdd3b54adcd):
        # it read "a trouble is a work order", the reverse of the line it cites.
        "traces_to": "Law 1 (a diagnosed fault is worked as a ticket); outline 3.4.3.8 (a trouble is a "
                     "diagnostic, not a work order; CC's shim converts each trouble into a fixit ticket "
                     "that points at it)",
        "how": how,
        "outcomes": [{"n": 1, "claim": f"the fault trouble {tid} diagnoses no longer occurs: the proof "
                                       f"that reproduces it seals green", "writes_to": [], "reads": [],
                      "after": []}],
        "bounds": {"in": [f"the proof that reproduces trouble {tid}, named when CC validates it"],
                   "out": ["the trouble record itself: its originator marks it fixed"]},
        "measured": [{"when": when, "saw": detail, "how": f"trouble {tid} on box {box}, {path}"}],
        "node_class": "bug", "workflow_and_state": FIXIT_WORKFLOW,
        "watchme": because, "intent_berth": because, "sorted_berth": fired["berth"],
    }
    cast_ticket(doc, actor="cc", tickets_dir=FIXIT_ROOTS["tickets"])
    return fid


def convert_troubles(*, root: Path | str | None = None) -> dict:
    """Cast one fixit for each live trouble that has none in the ledger. Returns ``cast`` (trouble
    -> fixit) and ``refused`` (each with the door's lacks); a refused cast is retried next ask."""
    from cairn.devices.system_rackmount.tools.host.host import host_name  # the system device names the box (6.6.3.7)
    r = Path(root) if root is not None else address.instance_path("cc", 0)
    top = _trouble_store()
    live = _live_troubles(top)
    _CAST_REFUSED.clear()
    if not live:
        return {"cast": {}, "refused": []}
    have = {rec.get("trouble") for rec in _fixit_ledger(r).values()}
    box = host_name()
    cast, refused = {}, []
    for t in live:
        tid = str(t["id"])
        if tid in have:
            continue
        path = top / f"{tid}.json"
        try:
            fid = _cast_fixit(t, path, box)
        except Exception as exc:  # every door's refusal, named and kept
            lacks = getattr(exc, "lacks", None) or [f"{type(exc).__name__}: {exc}"]
            refused.append({"trouble": tid, "path": str(path), "lacks": [str(x) for x in lacks]})
            continue
        _ledger_append(r, {"trouble": tid, "fixit": fid, "box": box, "path": str(path)})
        cast[tid] = fid
        have.add(tid)
    _CAST_REFUSED.extend(refused)
    return {"cast": cast, "refused": refused}


def judge_fixit(fixit: str, verdict: str, arg: str, *, root: Path | str | None = None) -> dict:
    """CC's verdict on a converted fixit. ``valid``: ``arg`` is a proof whose newest seal is red;
    the fixit crosses THINKME -> TICKETME with ``fixes`` naming it. ``not-valid``: ``arg`` is the
    why; the fixit stays at design with it in ``fixme``. Raises ValueError, writing nothing, on a
    fixit the ledger never cast, one already judged, or a proof not red on disk."""
    from cairn.devices.codemother.tools.commons_client import client as commons_client
    from cairn.tools.base import ticket_file as tf
    from cairn.tools.base.transitions import emit
    from cairn.tools.base.validation import latest_seal
    r = Path(root) if root is not None else address.instance_path("cc", 0)
    rec = _fixit_ledger(r).get(fixit)
    if rec is None:
        raise ValueError(f"fixit {fixit} is not one the shim cast (no line in {r / _FIXIT_LEDGER})")
    if rec.get("verdict"):
        raise ValueError(f"fixit {fixit} is already judged {rec['verdict']}")
    if not str(arg).strip():
        raise ValueError("a verdict names its proof (valid) or its why (not-valid)")
    plans = tf.plans_of(fixit, FIXIT_ROOTS["tickets"])
    if len(plans) != 1:
        raise ValueError(f"fixit {fixit} resolves to {len(plans)} ticket files, not one")
    plan = plans[0]
    doc = tf.read_ticket(plan)
    if verdict == "valid":
        proof = Path(arg) if Path(arg).is_absolute() else _CAIRN_ROOT / arg
        if not proof.is_file():
            raise ValueError(f"{arg} is not a proof on disk")
        seal = latest_seal(proof)
        if not seal or seal.get("verdict") != "red":
            raise ValueError(f"{arg} is not red on disk (its newest seal: "
                             f"{seal.get('verdict') if seal else 'never sealed'}); a fixit names its red")
        try:
            named = proof.resolve().relative_to(_CAIRN_ROOT.resolve()).as_posix()
        except ValueError:
            named = proof.as_posix()
        new = emit(doc["workflow_and_state"], "TICKETME", actor="cc",
                   why=f"CC validated fixit {fixit}: {named} reproduces trouble {rec.get('trouble')} red")
        updates = {"workflow_and_state": new, "fixes": [named]}
        line = {"fixit": fixit, "verdict": "valid", "proof": named}
    elif verdict == "not-valid":
        updates = {"fixme": [{"n": 1, "kind": "not-valid", "missing": str(arg)}]}
        line = {"fixit": fixit, "verdict": "not-valid", "why": str(arg)}
    else:
        raise ValueError(f"verdict is valid or not-valid, got: {verdict}")
    plan_doc = json.loads(plan.read_text(encoding="utf-8"))
    commons_client.write_all(tf.rewrite_writes(plan, {**plan_doc, **updates}, verb="phase"),
                             f"{fixit}: CC judged the fixit {verdict} (ticket 2c2e8f58a1c6)")
    _ledger_append(r, {**line, "trouble": rec.get("trouble")})
    return {**line, "workflow_and_state": tf.read_ticket(plan).get("workflow_and_state")}


def fixit_main(argv: list[str]) -> int:
    """``python3 -m cairn.devices.cc.shim fixit <id> valid <proof> | not-valid <why...>``."""
    if len(argv) < 3:
        print("usage: fixit <id> valid <proof> | fixit <id> not-valid <why...>")
        return 2
    try:
        got = judge_fixit(argv[0], argv[1], " ".join(argv[2:]))
    except ValueError as exc:
        print(f"refused: {exc}")
        return 1
    print(json.dumps(got))
    return 0


# ── review and prioritise, on a cadence (ticket 93ced771770e) ────────────
# Akien 2026-12-12 (relayed): the shim injects a periodic "review and prioritise" item into the
# message list, so the fixits' priorities are reviewed on a cadence instead of never. On its
# pulse the shim writes ONE item into the briefing store (one fixed file name, so never two)
# when the last recorded review is older than the cadence, or a fixit stands without a reviewed
# priority. The pulse reads two local files and asks nobody anything (outline 5.8.3.4.3).
# ``cairn cc reviewed <fixit>=<priority> ...`` records the priorities as ledger lines (the
# briefing already orders fixits by them), stamps the time and clears the item. The cadence is
# a hypothesis and berths in this device's charter (hypotheses.review_cadence_hours).
_REVIEW_ITEM = "review-and-prioritise.json"   # under briefing/
_REVIEW_STAMP = "review_stamp.json"
_CHARTER = Path(__file__).resolve().parent / "intention+why.json"


def review_cadence():
    """The cadence, read from the charter where the hypothesis is recorded (never a flag)."""
    from datetime import timedelta
    charter = json.loads(_CHARTER.read_text(encoding="utf-8"))
    return timedelta(hours=float(charter["hypotheses"]["review_cadence_hours"]["value"]))


def _as_time(now) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if isinstance(now, datetime):
        return now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    return datetime.fromtimestamp(float(now), timezone.utc)


def _last_review(root: Path) -> datetime | None:
    p = root / _REVIEW_STAMP
    if not p.exists():
        return None
    return _as_time(datetime.fromisoformat(json.loads(p.read_text(encoding="utf-8"))["at"]))


def _unprioritised(root: Path) -> list[str]:
    """Fixits standing without a reviewed priority: not judged not-valid, never reviewed."""
    return [f for f, rec in _fixit_ledger(root).items()
            if rec.get("verdict") != "not-valid" and "reviewed_at" not in rec]


def review_due(now=None, *, root: Path | str | None = None) -> dict:
    """On the pulse: write or keep the one review item when it is due; returns what it saw."""
    r = Path(root) if root is not None else address.instance_path("cc", 0)
    t = _as_time(now)
    last = _last_review(r)
    waiting = _unprioritised(r)
    stale = last is None or t - last >= review_cadence()
    item = r / _BRIEFING_DIR / _REVIEW_ITEM
    if not (stale or waiting):
        return {"due": False, "last": last.isoformat() if last else None}
    when = f"last review {last.isoformat()}" if last else "no review recorded yet"
    item.parent.mkdir(parents=True, exist_ok=True)
    item.write_text(json.dumps({
        "kind": "review",
        "text": (f"review and prioritise the fixits: {len(waiting)} without a reviewed priority; {when}. "
                 f"Record it: cairn cc reviewed <fixit>=<priority> ... (lower first)"),
        "read_at": str(r / _FIXIT_LEDGER), "at": t.isoformat()}, indent=2) + "\n", encoding="utf-8")
    return {"due": True, "stale": stale, "waiting": len(waiting), "item": str(item)}


def record_review(priorities: dict, *, now=None, root: Path | str | None = None) -> dict:
    """CC's review: each named fixit gets its priority as a ledger line, the time is stamped and
    the item cleared. Raises ValueError, writing nothing, on a fixit the shim never cast or a
    priority that is not a whole number."""
    r = Path(root) if root is not None else address.instance_path("cc", 0)
    t = _as_time(now)
    known = _fixit_ledger(r)
    bad = [f for f in priorities if f not in known]
    if bad:
        raise ValueError(f"not fixits the shim cast: {', '.join(bad)}")
    try:
        prio = {f: int(p) for f, p in priorities.items()}
    except (TypeError, ValueError):
        raise ValueError(f"a priority is a whole number (lower first): {priorities}") from None
    for f, p in prio.items():
        _ledger_append(r, {"fixit": f, "priority": p, "reviewed_at": t.isoformat()})
    (r / _REVIEW_STAMP).write_text(json.dumps({"at": t.isoformat(), "fixits": prio}) + "\n",
                                   encoding="utf-8")
    item = r / _BRIEFING_DIR / _REVIEW_ITEM
    if item.exists():
        item.unlink()
    return {"reviewed": prio, "at": t.isoformat()}


def reviewed_main(argv: list[str]) -> int:
    """``cairn cc reviewed <fixit>=<priority> ...`` — record a review (none named is a review too)."""
    try:
        pairs = dict(a.split("=", 1) for a in argv)
    except ValueError:
        print("usage: reviewed <fixit>=<priority> ...")
        return 2
    try:
        got = record_review(pairs)
    except ValueError as exc:
        print(f"refused: {exc}")
        return 1
    print(json.dumps(got))
    return 0


def _brief_standing(root: Path) -> list[dict]:
    d = root / _BRIEFING_DIR
    out = []
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        rec = json.loads(p.read_text(encoding="utf-8"))
        kind = rec.get("kind") if rec.get("kind") in BRIEF_RANK else "review"
        out.append(_item(kind, rec.get("text", p.stem), rec.get("read_at") or p))
    return out


def _brief_questions(root: Path) -> list[dict]:
    from cairn.tools.operator_inbox.inbox import read_questions
    qdir = os.environ.get("CAIRN_QUESTIONS_DIR")
    data = read_questions(questions_dir=Path(qdir) if qdir else None)
    if data.get("error"):
        raise ValueError(data["error"])
    base = qdir or "CairnCommons/questions"
    return [_item("question", f"{q.get('id', '?')}: {str(q.get('question', ''))[:100]}",
                  f"{base}/{q.get('id', '?')}.json") for q in data["open"]]


def _brief_mail(root: Path) -> list[dict]:
    d = root / "mail"
    if not d.is_dir():
        return []
    # A count, never a read of every file: the mailbox has held 15,749 (2026-12-12).
    with os.scandir(d) as it:
        n = sum(1 for e in it if e.name.startswith("msg-") and e.name.endswith(".json"))
    return [_item("mail", f"{n} message(s) waiting", d)] if n else []


def _brief_slate(root: Path) -> list[dict]:
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("cairn_bin_slate_brief", str(_SLATE_PROGRAM))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    slate = importlib.util.module_from_spec(spec)
    loader.exec_module(slate)
    path, data, err = slate._newest_slate(slate._identity([]))
    if data is None:
        raise ValueError(err or "no slate")
    return [_item("slate", f"slate {data.get('id') or path.stem}: {str(data.get('at_sea', ''))[:100]}", path)]


_BRIEF_SOURCES = (("fixits", _brief_fixits), ("standing items", _brief_standing),
                  ("questions", _brief_questions), ("mail", _brief_mail), ("slate", _brief_slate))


def brief(n: int | None = BRIEF_DEFAULT_N, *, root: Path | str | None = None,
          skip: tuple[str, ...] = ()) -> list[dict]:
    """The top ``n`` items CC needs to know, by BRIEF_RANK (all of them when n is None).
    Never raises: a source that fails is an 'unreadable' item naming it."""
    r = Path(root) if root is not None else address.instance_path("cc", 0)
    items: list[dict] = []
    for name, read in _BRIEF_SOURCES:
        if name in skip:
            continue
        try:
            items.extend(read(r))
        except Exception as exc:
            items.append(_item("unreadable", f"{name} could not be read: {type(exc).__name__}: {exc}",
                               f"cairn/devices/cc/shim.py {read.__name__}"))
    ordered = sorted(enumerate(items), key=lambda t: (BRIEF_RANK[t[1]["kind"]], t[1]["priority"], t[0]))
    out = [it for _, it in ordered]
    return out if n is None else out[:max(0, n)]


def attention_count(*, root: Path | str | None = None) -> int:
    """How many items need CC: every item but context (the slate is skipped, never loaded)."""
    return sum(1 for it in brief(None, root=root, skip=("slate",))
               if it["kind"] not in BRIEF_CONTEXT_KINDS)


def brief_lines(items: list[dict]) -> list[str]:
    return [f"{i}. [{it['kind']}] {it['text']} — {it['read_at']}" for i, it in enumerate(items, 1)]


def brief_main(argv: list[str]) -> int:
    """``cairn cc brief [n]``: one line per item, nothing on the bus."""
    n = BRIEF_DEFAULT_N
    if argv:
        if not argv[0].isdigit():
            print(f"cairn cc brief: n must be a number, got: {argv[0]}")
            return 2
        n = int(argv[0])
    # CC asking is the event that converts (ticket 2c2e8f58a1c6); the hook's count never casts.
    try:
        convert_troubles()
    except Exception as exc:  # the briefing still answers; the fixits source names the failure
        _CAST_REFUSED.append({"trouble": "*", "path": str(_STORE_TOOL),
                              "lacks": [f"conversion could not run: {type(exc).__name__}: {exc}"]})
    lines = brief_lines(brief(n))
    print("\n".join(lines) if lines else "nothing to brief")
    return 0


if __name__ == "__main__":
    import sys
    _verbs = {"brief": brief_main, "fixit": fixit_main, "reviewed": reviewed_main,
              "reboot-ready": reboot_ready_main}
    if len(sys.argv) < 2 or sys.argv[1] not in _verbs:
        print(f"usage: python3 -m cairn.devices.cc.shim {'|'.join(_verbs)} ...")
        sys.exit(2)
    sys.exit(_verbs[sys.argv[1]](sys.argv[2:]))
