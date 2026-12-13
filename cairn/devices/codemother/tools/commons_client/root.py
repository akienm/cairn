"""The house commons root, resolved with nothing that dials (ticket c605d4e8fe69).

``house()`` was born in ``client.py`` (ticket 0f0ef29552ee). It moved here, unchanged, because
``client.py`` also asks codemother's commons machine over the bus, and an import graph counts that
ask's ``bus_client`` import wherever it sits. The build inspector reads the house to judge the one
writer at every crossing, and the inspector may reach no bus and no host
(``fire_path_unreachable``; ``test_the_inspector_never_reaches_the_crossing``). So the resolver
stands alone: os, json, re, importlib.metadata and pathlib, and nothing else. ``client.py``
re-exports it, so ``client.house()`` stays the one resolver every caller already names.
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import re
from pathlib import Path

_REPO = Path(__file__).resolve().parents[5]
HOUSE_ENV = "CAIRN_COMMONS_CLIENT_HOUSE"


def house() -> Path:
    """The box's house commons, whatever checkout this code runs from (ticket 0f0ef29552ee).

    ``CAIRN_COMMONS_CLIENT_HOUSE`` when set; else the sibling CairnCommons of the checkout the
    installed ``cairn`` package points at (its editable install's ``direct_url.json``, the anchor
    the bus reads its house root from, ticket 3deafc9e36de); else this code's own sibling.
    Measured 2026-12-06: with the code's sibling as the house, a retire run from a worktree's
    module wrote the real house by hand, unjournaled, because the house read as "anywhere else"."""
    env = os.environ.get(HOUSE_ENV)
    if env:
        return Path(env).expanduser().resolve()
    try:
        doc = json.loads(importlib.metadata.distribution("cairn").read_text("direct_url.json") or "{}")
    except (importlib.metadata.PackageNotFoundError, OSError, ValueError):
        doc = {}
    url = str(doc.get("url") or "")
    if (doc.get("dir_info") or {}).get("editable") and url.startswith("file://"):
        return Path(_file_url_path(url)).resolve().parent / "CairnCommons"
    return _REPO.parent / "CairnCommons"


def _file_url_path(url: str) -> str:
    """The local path a ``file://`` URL names, read with urllib.parse alone (urllib's request module is the
    inference door's import, which sole_path_holds keeps to one place). A Windows drive URL,
    ``file:///C:/Users/...``, parses to ``/C:/Users/...``; the slash before the drive is dropped."""
    from urllib.parse import unquote, urlparse
    p = unquote(urlparse(url).path)
    return p[1:] if re.match(r"/[A-Za-z]:", p) else p
