#!/usr/bin/env python3
"""A sealed run's snapshot leaves fleet scratch behind: the work tree under a device's tools/scratch.

WHAT THIS DEFENDS (ticket 857241eab00e). Every sealed run is copied from a pristine of the live
instance root, and the pristine is rebuilt or refreshed past a 60 s bound. Measured 2026-12-29 on
akiendelllinux: the fleet berth ~/.cairn/devices/cc/0/tools/scratch/0/work held 5.2 GB of weather
DBs, so the pristine was 6.0 GB, and /proc/pressure/io full avg60 read 60.8%. With the DBs moved
out the pristine was 812 MB and the pressure ~2%. d388aa882d62 had emptied devices/cc/0/scratch by
exact address; the berth moved to tools/scratch/0/work on 12-17 (d87f262cbb99) and so came back
into every copy.

THE RULE IS NAMED BY WHAT THE BERTH IS, not by its size and not by one holder's address: any
devices/<device>/<instance>/tools/scratch/<n>/work under the instance root arrives as an empty,
writable directory. The scratch tool's own directory beside it (tools/scratch/<n>/) is kept, and a
folder called ``work`` anywhere else is still copied whole. No proof reads the berth's contents
through the instance root (the scratch tool's proofs build fixture homes), so nothing is blinded.

The fixture root is the point, as in test_a_snapshot_leaves_the_bulk_folders_behind: what is
asserted is the rule, never a fact about this box's ~/.cairn on the day it ran.

Proof: exit 0 = green.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.tester import isolation as _iso_mod            # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir              # noqa: E402

PROVES = {"857241eab00e": {
    "1": "test_each_fleet_berth_arrives_empty_and_the_rest_byte_equal",
    "2": "test_a_write_into_an_emptied_fleet_berth_is_named",
    "3": "test_the_refresh_walk_lists_nothing_beneath_a_fleet_berth",
}}

BERTHS = (
    ("devices", "cc", "0", "tools", "scratch", "0", "work"),
    ("devices", "x", "0", "tools", "scratch", "1", "work"),
)

# The same name at other addresses, and the scratch tool's own state beside a berth: copied whole.
KEPT = (
    ("devices", "cc", "0", "tools", "scratch", "0", "state"),
    ("devices", "cc", "0", "tools", "other", "0", "work"),
    ("devices", "cc", "0", "work"),
    ("devices", "cc", "0", "tools", "scratch", "0", "work-notes"),
)


def _fixture_root() -> Path:
    root = scratch_dir("fixture-857241-fleet-berth-") / "cairn"
    for parts in BERTHS + KEPT:
        d = root.joinpath(*parts)
        (d / "sub").mkdir(parents=True)
        (d / "a.json").write_text("/".join(parts))
        (d / "sub" / "b.db").write_bytes(b"\x00" * 512)
    (root / "devices" / "cc" / "0" / "tools" / "scratch" / "0" / "sweep.json").write_text("{}\n")
    (root / "logs").mkdir()
    return root


class _FixtureRoot:
    """Point the module's snapshot machinery at a fixture tree, and put it back after."""

    def __init__(self, root: Path) -> None:
        self._root = str(root)

    def __enter__(self) -> str:
        self._saved_root = _iso_mod._INSTANCE_ROOT
        self._saved_pristine = dict(_iso_mod._pristine)
        _iso_mod._INSTANCE_ROOT = self._root
        _iso_mod._pristine.update({"dir": None, "top": None, "builds": 0, "reuses": 0})
        return self._root

    def __exit__(self, *exc) -> None:
        _iso_mod._drop_pristine()
        _iso_mod._INSTANCE_ROOT = self._saved_root
        _iso_mod._pristine.update(self._saved_pristine)
        shutil.rmtree(Path(self._root).parent, ignore_errors=True)


def _files(root: Path) -> dict:
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def _under_a_berth(rel: str) -> bool:
    return any(rel.startswith("/".join(p) + "/") for p in BERTHS)


def test_each_fleet_berth_arrives_empty_and_the_rest_byte_equal():
    with _FixtureRoot(_fixture_root()) as root:
        snap = Path(_iso_mod.pristine_snapshot())
        for parts in BERTHS:
            d = snap.joinpath(*parts)
            assert d.is_dir(), f"{'/'.join(parts)} must survive as a directory"
            assert list(d.iterdir()) == [], (
                f"{'/'.join(parts)} must arrive empty; got {sorted(p.name for p in d.iterdir())}")
        kept = {k: v for k, v in _files(Path(root)).items() if not _under_a_berth(k)}
        assert len(kept) == 2 * len(KEPT) + 1, f"the fixture carries too little outside the berths: {sorted(kept)}"
        got = _files(snap)
        assert got == kept, (
            f"everything outside a fleet berth must copy byte-equal; "
            f"missing {sorted(set(kept) - set(got))[:5]}, extra {sorted(set(got) - set(kept))[:5]}")


def test_a_write_into_an_emptied_fleet_berth_is_named():
    from cairn.devices.tester.device import _instance_writes, _manifest
    with _FixtureRoot(_fixture_root()):
        swap = _iso_mod.snapshot_instance_space()
        try:
            before = _manifest(swap)
            written = []
            for parts in BERTHS:
                d = Path(swap).joinpath(*parts)
                assert d.is_dir(), f"{'/'.join(parts)} is missing from a proof's private copy"
                assert list(d.iterdir()) == [], (
                    f"{'/'.join(parts)} reached the swap carrying the live berth: "
                    f"{sorted(p.name for p in d.iterdir())}")
                p = d / "written-in-the-swap.json"
                p.write_text("{}")
                written.append(str(p.relative_to(swap)))
            got = _instance_writes(swap, before)
            assert got["measured"] is True, got
            assert set(written) <= set(got["paths"]), (
                f"a write into an emptied fleet berth went unnamed: wrote {written}, named {got['paths']}")
        finally:
            shutil.rmtree(Path(swap).parent, ignore_errors=True)


def test_the_refresh_walk_lists_nothing_beneath_a_fleet_berth():
    # The pristine is refreshed in place past its age bound by diffing this walk (ticket
    # 240646eb4f0b); an entry beneath a berth here would be copied back in on the next refresh.
    with _FixtureRoot(_fixture_root()) as root:
        listed = _iso_mod._manifest(Path(root))
        beneath = sorted(r for r in listed if _under_a_berth(r))
        assert beneath == [], f"the refresh walk lists entries beneath a fleet berth: {beneath[:5]}"
        for parts in BERTHS:
            assert "/".join(parts) in listed, f"{'/'.join(parts)} itself must stay in the walk"
        assert "devices/cc/0/tools/scratch/0/sweep.json" in listed, "the scratch tool's own file must stay"


def _main() -> int:
    checks = [
        test_each_fleet_berth_arrives_empty_and_the_rest_byte_equal,
        test_a_write_into_an_emptied_fleet_berth_is_named,
        test_the_refresh_walk_lists_nothing_beneath_a_fleet_berth,
    ]
    failed = 0
    for check in checks:
        try:
            check()
            print(f"  PASS  {check.__name__}")
        except Exception as exc:  # a tooth that fails prints FAIL and the next one still runs
            failed += 1
            print(f"  FAIL  {check.__name__}: {type(exc).__name__}: {exc}")
    if failed:
        print(f"red — {failed} of {len(checks)} teeth failed")
        return 1
    print("green — every fleet berth arrives empty and writable, and a write into one is named")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
