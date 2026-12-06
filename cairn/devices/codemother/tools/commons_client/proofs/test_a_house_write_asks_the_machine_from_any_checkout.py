"""Proof for ticket 0f0ef29552ee: the commons client treats a path under the house commons as the house, whatever
checkout its code runs from.

Measured 2026-12-06: codemother's retire door, run from a worktree's module with ``commons=`` the house
(~/dev/src/CairnCommons), wrote its record and its citing ticket's row straight through the artifact door:
no ask, no commit, no journal line in the house. The client's house was ``_REPO.parent / "CairnCommons"``,
the sibling of the code's own checkout, so from a worktree the real house read as "anywhere else", the
scratch branch. The unjournaled writes are kept at ~/.akien/temp/retire-orphans-20261206b/.

The house is now the box's, not the checkout's: ``client.house()`` reads ``CAIRN_COMMONS_CLIENT_HOUSE``,
else the sibling CairnCommons of the checkout the installed ``cairn`` package points at (its editable
install's ``direct_url.json``, the anchor the bus reads its house root from, ticket 3deafc9e36de), else the
code's own sibling as before. A proof that sets ``client.HOUSE`` still names its scratch house.

    bin/cairn test cairn/devices/codemother/tools/commons_client/proofs/test_a_house_write_asks_the_machine_from_any_checkout.py
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"0f0ef29552ee": {
    "1": "test_a_write_under_the_named_house_asks_and_a_write_elsewhere_rides_the_door",
    "2": "test_with_no_name_the_house_is_the_installed_checkouts_sibling",
}}

_ENV = "CAIRN_COMMONS_CLIENT_HOUSE"


def _client():
    # bound at call time, so a hollow reading that takes the tool away reds tooth by tooth
    from cairn.devices.codemother.tools.commons_client import client
    return client


class _Bus:
    def __init__(self) -> None:
        self.requests: list[dict] = []

    def request(self, **kw):
        self.requests.append(kw)
        return {"body": {"accepted": True, "sha": "0" * 40}}


def test_a_write_under_the_named_house_asks_and_a_write_elsewhere_rides_the_door():
    from cairn.tools.scratch.scratch import scratch_dir
    from cairn.tools.artifact import artifact
    client = _client()
    base = scratch_dir("cairn-commons-client-house-proof-")
    house, other = base / "house" / "CairnCommons", base / "worktree" / "CairnCommons"
    for c in (house, other):
        (c / "ideas").mkdir(parents=True)
    was_env, was_house = os.environ.get(_ENV), client.HOUSE
    try:
        os.environ[_ENV] = str(house)
        client.HOUSE = None
        artifact.set_diagnostic_roots({"CairnCommons": other, "cairn": _REPO_ROOT})
        bus = _Bus()
        doc = json.dumps({"id": "x", "text": "y"}, indent=2) + "\n"
        sha = client.write_all([(house / "ideas" / "2026-12-06-in-the-house.json", "idea", doc),
                                (other / "ideas" / "2026-12-06-in-a-worktree.json", "idea", doc)],
                               "proof: one write in the house, one elsewhere", bus=bus)
        asked = [w["path"] for r in bus.requests for w in r["body"]["writes"]]
        assert asked == ["ideas/2026-12-06-in-the-house.json"], \
            f"the house write was not the one ask (the 2026-12-06 worktree retire): asked {asked}"
        assert sha == "0" * 40, sha
        assert not (house / "ideas" / "2026-12-06-in-the-house.json").exists(), \
            "the client wrote the house tree by hand"
        assert (other / "ideas" / "2026-12-06-in-a-worktree.json").read_text() == doc, \
            "the write outside the house did not ride the artifact door"
    finally:
        artifact.set_diagnostic_roots(None)
        client.HOUSE = was_house
        if was_env is None:
            os.environ.pop(_ENV, None)
        else:
            os.environ[_ENV] = was_env
        shutil.rmtree(base, ignore_errors=True)


def test_with_no_name_the_house_is_the_installed_checkouts_sibling():
    client = _client()
    # the install URL's three forms, as strings: no Windows box needed to measure the Windows one
    for url, path in (("file:///C:/Users/akien/dev/src/cairn", "C:/Users/akien/dev/src/cairn"),
                      ("file:///home/akien/dev/src/cairn", "/home/akien/dev/src/cairn"),
                      ("file:///home/a%20b/cairn", "/home/a b/cairn")):
        got = client._file_url_path(url)
        assert got == path, f"{url} reads as {got!r}, not {path!r}"
    was_env = os.environ.pop(_ENV, None)
    try:
        try:
            doc = json.loads(importlib.metadata.distribution("cairn").read_text("direct_url.json") or "{}")
        except importlib.metadata.PackageNotFoundError:
            doc = {}
        url = str(doc.get("url") or "")
        if (doc.get("dir_info") or {}).get("editable") and url.startswith("file://"):
            from urllib.parse import unquote, urlsplit
            local = unquote(urlsplit(url).path)
            if len(local) > 2 and local[0] == "/" and local[2] == ":":
                local = local[1:]
            want = Path(local).resolve().parent / "CairnCommons"
        else:
            want = _REPO_ROOT.parent / "CairnCommons"
        got = client.house()
        assert Path(got).resolve() == want.resolve(), f"house() is {got}, the box's house is {want}"
    finally:
        if was_env is not None:
            os.environ[_ENV] = was_env


if __name__ == "__main__":
    failed = 0
    for name in PROVES["0f0ef29552ee"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs and says what it saw
            failed += 1
            print(f"  FAIL  {name}  — {type(exc).__name__}: {exc}")
    print("GREEN" if not failed else f"RED — {failed} failure(s)")
    raise SystemExit(1 if failed else 0)
