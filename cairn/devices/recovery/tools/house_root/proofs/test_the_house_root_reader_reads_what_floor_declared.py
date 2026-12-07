"""Proof for ticket 9376fc60cdcf, clauses 7 and 8: recovery publishes ``house_root``, the one reader of
the house declaration that ``floor.py declare`` writes.

  7. test_the_reader_reads_what_floor_declared: a full scratch checkout declares itself through
     floor.declare under a scratch HOME; read() returns that record, read(<that ~/.cairn>) the same,
     floor names the file through this tool (floor.house_file IS house_root.house_file), and the
     tool's charter says published_by_device and publishes exactly its one module;
  8. test_no_declaration_is_none_and_an_unreadable_one_is_loud: with none standing read() is None;
     a file that is not JSON, or names no root, raises ValueError naming the file (Law 7).

HOME is a scratch directory throughout, so the real declaration is never read or written.

    bin/cairn test cairn/devices/recovery/tools/house_root/proofs/test_the_house_root_reader_reads_what_floor_declared.py
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"9376fc60cdcf": {
    "7": "test_the_reader_reads_what_floor_declared",
    "8": "test_no_declaration_is_none_and_an_unreadable_one_is_loud",
}}

HERE = Path(__file__).resolve().parents[1]
MODULE = "cairn.devices.recovery.tools.house_root.house_root"


def _tool():
    return importlib.import_module(MODULE)


def _home(monkeypatch) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    home = Path(scratch_dir("testing-hr-home-")).resolve()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("CAIRN_VENV", raising=False)
    return home


def test_the_reader_reads_what_floor_declared(monkeypatch):
    home = _home(monkeypatch)
    tool = _tool()
    floor = importlib.import_module("cairn.devices.recovery.floor")
    house = home / "house"
    (house / "cairn").mkdir(parents=True)
    (house / ".git").mkdir()
    monkeypatch.setattr(floor, "_ROOT", house)
    out = floor.declare()
    assert out.get("declared") is True, f"testing-hr: the scratch checkout could not declare: {out}"
    want = {k: v for k, v in out.items() if k != "declared"}
    got = tool.read()
    assert got == want, f"read() did not return what floor.declare wrote: {got} != {want}"
    assert tool.read(home / ".cairn") == want, "read(cairn_home) did not read the same declaration"
    assert floor.house_file is tool.house_file, "floor.py names the declaration's file itself, not through house_root"
    charter = json.loads((HERE / ("intention" + "+why.json")).read_text(encoding="utf-8"))
    assert charter.get("published_by_device") is True and charter.get("public_interface") == [MODULE], (
        f"the charter does not publish exactly {MODULE}: {charter.get('published_by_device')} {charter.get('public_interface')}")


def test_no_declaration_is_none_and_an_unreadable_one_is_loud(monkeypatch):
    home = _home(monkeypatch)
    tool = _tool()
    f = tool.house_file()
    assert f.is_relative_to(home / ".cairn"), f"the declaration is not under the account's ~/.cairn: {f}"
    assert tool.read() is None, f"read() with no declaration standing was not None: {tool.read()}"
    f.parent.mkdir(parents=True)
    for bad in ("{not json", json.dumps({"venv": "/v"}), json.dumps(["root"])):
        f.write_text(bad, encoding="utf-8")
        with pytest.raises(ValueError, match="house_root.json"):
            tool.read()


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
