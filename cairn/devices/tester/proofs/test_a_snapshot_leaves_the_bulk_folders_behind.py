#!/usr/bin/env python3
"""A sealed run's snapshot leaves cc's scratch and mail and inferenceproxy's temp behind.

WHAT THIS DEFENDS (ticket d388aa882d62). Every sealed run copies the live instance root.
Measured 2026-12-02 on akiendelllinux: 2,969 MB in 64,085 files, 7.0-7.7 s per proof's copy,
and 2.8 GB of it three folders no proof reads the contents of: cc's scratch (hand-written
by CC sessions; no code names it), cc's mail (every mail proof moves shim._MAIL_DIR to a temp
dir) and inferenceproxy's temp (the one migration proof writes its dump under its own scratch
home). The copy without them took 2.1 s.

THE RULE IS logs/'s RULE, AT THREE MORE ADDRESSES: each arrives as an empty, writable
directory, so a subject that writes there still has somewhere to write, and the swap's
manifest diff still names the write. The match is by ADDRESS against the instance root: a
folder called ``mail`` or ``scratch`` or ``temp`` anywhere else is still copied whole.

The fixture root is the point, as in test_isolation: what is asserted is the rule, not a fact
about this laptop's ~/.cairn on the day it ran.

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

PROVES = {"d388aa882d62": {
    "1": "test_the_bulk_folders_arrive_empty_and_the_rest_byte_equal",
    "2": "test_a_write_into_an_emptied_folder_is_named",
    "3": "test_each_emptied_folder_is_present_and_writable",
}}

BULK = (
    ("devices", "cc", "0", "scratch"),
    ("devices", "cc", "0", "mail"),
    ("devices", "inferenceproxy", "0", "temp"),
)

# Same names, other addresses: these must still be copied whole (address match, not name).
DECOYS = (
    ("devices", "tester", "0", "mail"),
    ("devices", "cc", "1", "scratch"),
    ("devices", "inferenceproxy", "0", "cache", "temp"),
)


def _fixture_root() -> Path:
    root = scratch_dir("cairn-bulk-folders-proof-") / "cairn"
    for parts in BULK + DECOYS:
        d = root.joinpath(*parts)
        (d / "sub").mkdir(parents=True)
        (d / "a.json").write_text("/".join(parts))
        (d / "sub" / "b.txt").write_text("x" * 256)
    (root / "devices" / "cc" / "0" / "mail_ledger.jsonl").write_text('{"event": "delivered"}\n')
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


def test_the_bulk_folders_arrive_empty_and_the_rest_byte_equal():
    with _FixtureRoot(_fixture_root()) as root:
        snap = Path(_iso_mod.pristine_snapshot())
        for parts in BULK:
            d = snap.joinpath(*parts)
            assert d.is_dir(), f"{'/'.join(parts)} must survive as a directory"
            assert list(d.iterdir()) == [], (
                f"{'/'.join(parts)} must arrive empty; got {sorted(p.name for p in d.iterdir())}")
        live = _files(Path(root))
        bulk = tuple("/".join(p) + "/" for p in BULK)
        kept = {k: v for k, v in live.items() if not k.startswith(bulk)}
        assert len(kept) == 2 * len(DECOYS) + 1, f"the fixture carries too little outside the bulk: {sorted(kept)}"
        got = _files(snap)
        assert got == kept, (
            f"everything outside the three addresses must copy byte-equal; "
            f"missing {sorted(set(kept) - set(got))[:5]}, extra {sorted(set(got) - set(kept))[:5]}")


def test_a_write_into_an_emptied_folder_is_named():
    from cairn.devices.tester.device import _instance_writes, _manifest
    with _FixtureRoot(_fixture_root()):
        swap = _iso_mod.snapshot_instance_space()
        try:
            before = _manifest(swap)
            written = []
            for parts in BULK:
                p = Path(swap).joinpath(*parts, "written-in-the-swap.json")
                p.write_text("{}")
                written.append(str(p.relative_to(swap)))
            got = _instance_writes(swap, before)
            assert got["measured"] is True, got
            assert set(written) <= set(got["paths"]), (
                f"a write into an emptied folder went unnamed: wrote {written}, named {got['paths']}")
        finally:
            shutil.rmtree(Path(swap).parent, ignore_errors=True)


def test_each_emptied_folder_is_present_and_writable():
    # A proof that reds because a folder is missing is the failure clause 3 watches for; the
    # suite reseal is its full instrument, and this tooth is the part a fixture can hold.
    with _FixtureRoot(_fixture_root()):
        swap = _iso_mod.snapshot_instance_space()
        try:
            for parts in BULK:
                d = Path(swap).joinpath(*parts)
                assert d.is_dir(), f"{'/'.join(parts)} is missing from a proof's private copy"
                (d / "probe").write_text("ok")
                assert (d / "probe").read_text() == "ok"
        finally:
            shutil.rmtree(Path(swap).parent, ignore_errors=True)


def _main() -> int:
    checks = [
        test_the_bulk_folders_arrive_empty_and_the_rest_byte_equal,
        test_a_write_into_an_emptied_folder_is_named,
        test_each_emptied_folder_is_present_and_writable,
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
    print("green — the bulk folders arrive empty, writable, and a write into them is named")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
