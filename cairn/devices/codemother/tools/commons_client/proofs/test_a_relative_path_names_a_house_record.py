"""Proof for ticket b0496cc209c3: a relative path given to the commons client names a record under the
house commons, never one under the caller's cwd.

Measured 2026-12-07 on akiendelllinux: ``client.write("measurements/x.jsonl", ...)`` run from
~/dev/src/cairn resolved the path against cwd, found it outside the house, wrote
``cairn/measurements/x.jsonl`` through the artifact door, committed nothing and returned None —
silently (Law 7). A relative path now resolves against the house root, and one that resolves
outside it raises before anything is asked or written.

The world: a scratch house and a separate scratch cwd, and a stub bus that records each ask and
answers it accepted. Nothing here reaches the live bus or the live commons.

    bin/cairn test cairn/devices/codemother/tools/commons_client/proofs/test_a_relative_path_names_a_house_record.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"b0496cc209c3": {
    "1": "test_a_relative_write_from_another_cwd_asks_for_the_house_record",
    "2": "test_a_relative_commit_from_another_cwd_asks_for_the_house_record",
    "3": "test_a_relative_path_escaping_the_house_raises_and_writes_nothing",
}}

REL = "measurements/planted-relative.jsonl"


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


def _world():
    from cairn.tools.scratch.scratch import scratch_dir
    base = scratch_dir("cairn-commons-relative-path-proof-")
    house, cwd = base / "house", base / "elsewhere"
    house.mkdir()
    cwd.mkdir()
    return house, cwd


def _in(cwd: Path, call):
    here = os.getcwd()
    os.chdir(cwd)
    try:
        return call()
    finally:
        os.chdir(here)


def _under_cwd(cwd: Path) -> list[str]:
    return sorted(p.relative_to(cwd).as_posix() for p in cwd.rglob("*") if p.is_file())


def test_a_relative_write_from_another_cwd_asks_for_the_house_record() -> None:
    house, cwd = _world()
    bus = _Bus()
    err = None
    try:
        sha = _in(cwd, lambda: _client().write(REL, "measure", "{}\n", "proof", bus=bus, house=house))
    except Exception as exc:  # noqa: BLE001
        sha, err = None, f"{type(exc).__name__}: {exc}"
    paths = [w["path"] for r in bus.requests for w in (r.get("body") or {}).get("writes", [])]
    assert err is None and sha == "0" * 40 and paths == [REL] and not _under_cwd(cwd), (
        f"a relative write from another cwd must ask for the house record {REL}: "
        f"err={err} sha={sha} asked={paths} written under cwd={_under_cwd(cwd)}")


def test_a_relative_commit_from_another_cwd_asks_for_the_house_record() -> None:
    house, cwd = _world()
    bus = _Bus()
    err = None
    try:
        sha = _in(cwd, lambda: _client().commit_all([(REL, "measure", "proof:writer")], "proof",
                                                    bus=bus, house=house))
    except Exception as exc:  # noqa: BLE001
        sha, err = None, f"{type(exc).__name__}: {exc}"
    paths = [c["path"] for r in bus.requests for c in (r.get("body") or {}).get("commits", [])]
    assert err is None and sha == "0" * 40 and paths == [REL], (
        f"a relative commit from another cwd must ask for the house record {REL}: "
        f"err={err} sha={sha} asked={paths}")


def test_a_relative_path_escaping_the_house_raises_and_writes_nothing() -> None:
    house, cwd = _world()
    bus = _Bus()
    raised = None
    try:
        _in(cwd, lambda: _client().write("../elsewhere/escaped.jsonl", "measure", "{}\n", "proof",
                                         bus=bus, house=house))
    except Exception as exc:  # noqa: BLE001
        raised = f"{type(exc).__name__}: {exc}"
    assert raised and "ValueError" in raised and not bus.requests and not _under_cwd(cwd), (
        f"a relative path resolving outside the house must raise before any ask or write: "
        f"raised={raised} asks={len(bus.requests)} written under cwd={_under_cwd(cwd)}")


def main() -> int:
    failed = 0
    for name in PROVES["b0496cc209c3"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['b0496cc209c3']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
