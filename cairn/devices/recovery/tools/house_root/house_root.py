"""recovery's published reader of the house declaration (ticket 9376fc60cdcf).

``floor.py declare`` is the one writer of the house declaration, ``house_root.json`` in recovery's
own instance-space (outline 2.3.4, 2.3.5): it names the checkout that owns a venv. Every reader,
inside recovery or out, finds and reads that file through this tool and never joins its path
itself (RULE 1: a device's interface is the bus plus the tools it publishes). A bus verb cannot
serve it: the bus client reads the house root to decide whether to spawn the bus at all.

Stdlib only, so the floor imports it before any venv stands.

    from cairn.devices.recovery.tools.house_root import house_root
    house_root.read()                    # {root, venv, at, by, ticket} or None
    house_root.read(cairn_home)          # the same, under another account's ~/.cairn
"""
from __future__ import annotations

import json
import os
from pathlib import Path


def _cairn_home() -> Path:
    return Path(os.environ.get("HOME") or os.environ.get("USERPROFILE") or Path.home()) / ".cairn"


def house_file(cairn_home: Path | None = None) -> Path:
    """Where the declaration stands: under ``cairn_home`` (default: this account's ~/.cairn)."""
    base = Path(cairn_home) if cairn_home is not None else _cairn_home()
    return base / "devices" / "recovery" / "0" / "house_root.json"


def read(cairn_home: Path | None = None) -> dict | None:
    """The declaration as written, or None when none stands. One that stands but cannot be read,
    or names no root and venv, raises ValueError naming the file: a record of truth that cannot
    be read is never collapsed into "none" (Law 7)."""
    f = house_file(cairn_home)
    try:
        raw = f.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as e:
        raise ValueError(f"the house declaration {f} is unreadable: {type(e).__name__}: {e}") from e
    try:
        d = json.loads(raw)
    except ValueError as e:
        raise ValueError(f"the house declaration {f} is not JSON: {e}") from e
    if not isinstance(d, dict) or not isinstance(d.get("root"), str) or not d["root"].strip() \
            or not isinstance(d.get("venv"), str) or not d["venv"].strip():
        raise ValueError(f"the house declaration {f} must be a JSON object naming root and venv: {raw[:160]!r}")
    return d
