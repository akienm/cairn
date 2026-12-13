"""The scheduler — a device's own list of verbs to poke on a cadence (outline 5.9, 5.6.4.6;
ticket 185cee7cce24).

The base shim asks this tool, on every pulse, which entries of its device's list are due, and
fires each through its own poke path. This module is the pure half: it reads and writes the two
files and does the slot arithmetic. It holds no clock and no thread. The pulse is the clock.

  the list       cairn/devices/<device>/<instance>/schedule.json   (class-space, declared config)
                 [{"name", "cadence", "verb", "why"}, ...]
  the memory     ~/.cairn/devices/<device>/<instance>/scheduler/last_fired.json
                 {"<name>": "<ISO slot>", ...}                      (instance-space, runtime state)

A cadence is one of, in local time:
  hourly                    every hour on the hour
  daily@HH:MM               every day at HH:MM
  weekly@<Mon..Sun> HH:MM   once a week, that day at HH:MM

An entry is DUE when its latest slot fell after its last_fired and at or before the pulse
(5.6.4.6). Only the latest slot fires, so a gap that spans three slots fires once, and a beat
of any length fires each slot once. An entry seen for the first time is seeded to its latest
slot and fires nothing: a new entry owes nothing for the time before it existed (CC's call,
recorded as a hypothesis on the ticket). The shim moves last_fired only on an ok poke, so a
refused or unwired poke fires again on the next pulse.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

FIELDS = ("name", "cadence", "verb", "why")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def schedule_path(device: str, instance: int = 0, *, class_root: str | Path | None = None) -> Path:
    """Where a device instance's list lives: <class root>/<device>/<instance>/schedule.json.
    ``class_root`` defaults to $CAIRN_CLASS_ROOT, else the devices folder beside cairn/tools
    (the same default the shim's bin_shortcuts reads)."""
    root = class_root or os.environ.get("CAIRN_CLASS_ROOT") or Path(__file__).resolve().parents[2] / "devices"
    return Path(root) / device / str(instance) / "schedule.json"


def parse_cadence(text: str) -> tuple:
    """``('hourly',)`` | ``('daily', h, m)`` | ``('weekly', weekday, h, m)``, or ValueError
    naming the cadence."""
    raw = str(text).strip()
    low = raw.lower()
    if low == "hourly":
        return ("hourly",)
    try:
        kind, _, when = low.partition("@")
        if kind == "daily":
            h, m = _hhmm(when)
            return ("daily", h, m)
        if kind == "weekly":
            day, _, hm = when.strip().partition(" ")
            day = day[:3]
            if day not in DAYS:
                raise ValueError(day)
            h, m = _hhmm(hm)
            return ("weekly", DAYS.index(day), h, m)
    except ValueError:
        pass
    raise ValueError(f"cadence {raw!r} does not parse — hourly, daily@HH:MM or weekly@<Mon..Sun> HH:MM")


def _hhmm(text: str) -> tuple[int, int]:
    h, sep, m = text.strip().partition(":")
    if not sep or not h.isdigit() or not m.isdigit() or len(m) != 2:
        raise ValueError(text)
    h, m = int(h), int(m)
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError(text)
    return h, m


def _local(now) -> datetime:
    """``now`` as an aware local datetime. A naive time is read as local, as the cadences are."""
    if isinstance(now, str):
        now = datetime.fromisoformat(now)
    return now.astimezone()


def _at(day: datetime, h: int, m: int) -> datetime:
    # Built naive and then localised, so the offset is the one in force on THAT day (a slot on
    # the far side of a daylight-saving change carries its own offset, not the pulse's).
    return day.replace(tzinfo=None, hour=h, minute=m, second=0, microsecond=0).astimezone()


def latest_slot(cadence, now) -> datetime:
    """The latest slot of ``cadence`` at or before ``now``, aware, local."""
    c = parse_cadence(cadence) if isinstance(cadence, str) else cadence
    now = _local(now)
    if c[0] == "hourly":
        return now.replace(minute=0, second=0, microsecond=0)
    if c[0] == "daily":
        slot = _at(now, c[1], c[2])
        return slot if slot <= now else _at(now - timedelta(days=1), c[1], c[2])
    back = (now.weekday() - c[1]) % 7
    slot = _at(now - timedelta(days=back), c[2], c[3])
    return slot if slot <= now else _at(now - timedelta(days=back + 7), c[2], c[3])


def due(cadence, last_fired: str | None, now) -> datetime | None:
    """The slot to fire now, or None. None also when ``last_fired`` is None: a first sight
    seeds and fires nothing (the caller stamps ``latest_slot``)."""
    if last_fired is None:
        return None
    slot = latest_slot(cadence, now)
    return slot if slot > _local(last_fired) else None


def read_list(path: str | Path) -> tuple[list[dict], list[tuple[str, str]]]:
    """``(entries, bad)``: the entries that carry the four fields and a cadence that parses, and
    each that does not, as ``(name, why)``. A file that is not a JSON list raises — the caller
    reports it whole."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path}: schedule.json is a list of entries, not {type(data).__name__}")
    entries, bad = [], []
    for i, e in enumerate(data):
        name = e.get("name") if isinstance(e, dict) else None
        label = name or f"#{i}"
        if not isinstance(e, dict):
            bad.append((label, "an entry is an object"))
            continue
        lacks = [f for f in FIELDS if not isinstance(e.get(f), str) or not e.get(f).strip()]
        if lacks:
            bad.append((label, "lacks " + ", ".join(lacks)))
            continue
        try:
            parse_cadence(e["cadence"])
        except ValueError as exc:
            bad.append((label, str(exc)))
            continue
        entries.append(e)
    return entries, bad


def read_raw(path: str | Path) -> list:
    """The list exactly as written ([] when there is none), for list, show and get."""
    p = Path(path)
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


def read_last_fired(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def write_last_fired(path: str | Path, stamps: dict) -> None:
    from cairn.tools.artifact import artifact
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    artifact.write(p, json.dumps(stamps, indent=1, sort_keys=True) + "\n", verb="write",
                   why="scheduler: last_fired moves on an ok poke or a first sight")


def validate_set(entry: dict, declared_verbs) -> list[str]:
    """Every lack of an entry ``set`` is asked to write, each naming what it refuses; [] passes."""
    lacks = []
    for f in FIELDS:
        if not isinstance(entry.get(f), str) or not entry.get(f).strip():
            lacks.append(f"{f} is required")
    verb = entry.get("verb")
    if verb and verb not in set(declared_verbs):
        lacks.append(f"verb {verb!r} is not one this device declares "
                     f"({', '.join(sorted(declared_verbs)) or 'it declares none'})")
    if entry.get("cadence"):
        try:
            parse_cadence(entry["cadence"])
        except ValueError as exc:
            lacks.append(str(exc))
    return lacks


def write_list(path: str | Path, entries: list, *, why: str) -> None:
    """The list through the artifact door (the constraint on set, outline 2.4.10)."""
    from cairn.tools.artifact import artifact
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    artifact.write(p, json.dumps(entries, indent=1) + "\n", verb="write", why=why)
