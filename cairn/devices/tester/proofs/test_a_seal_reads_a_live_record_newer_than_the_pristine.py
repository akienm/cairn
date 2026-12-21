"""A seal more than a minute later reads the live record, and a rebuild never pulls a copy from under a reader.

WHAT THIS DEFENDS (ticket 3be2b40b8c31, ruled CODE 2026-12-21, the tooth it fixes unchanged).
The tester keeps one PRISTINE copy of the instance root per process and copies every proof's
swap from it. It used to rebuild only when the live top-level names moved. A tier runs inside
the bus process, so the copy lived as long as the bus did. Measured 2026-12-21: the bus (pid
308380) built its pristine at 12-20 10:08 and reused it 2221 times, and the 01:19 seal of
cairn/devices/cairn/machines/ground_loop/proofs/test_the_beat_calls_nothing.py read a beat
54697 s old while the live ground loop beat every 60 s. The copy now has an age bound,
isolation._PRISTINE_MAX_AGE_S (60 s, the beat).

The bus serves requests on threads and the tester declares run and exec beside its tier verbs,
so a rebuild can happen while another thread is still cp-ing a swap out of the old copy. The old
copy is removed only after the last such reader lets go.

Teeth (each a hollow build fails):
  1. A record changed in the live root after the first snapshot is what a swap made more than
     60 s later carries. The top-level names do not move, so the old build reuses the stale copy
     and this reds.
  2. While one thread is copying a swap out of the pristine, a rebuild in another thread leaves
     the old copy in place; the reader's copy completes whole, and the old copy is gone once it
     has. The old build removed the copy mid-read.

The fixture root is the point, as in test_isolation: the rule is asserted, not a fact about this
laptop's ~/.cairn.

Proof: exit 0 = green.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.tester import isolation as _iso_mod            # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir              # noqa: E402

PROVES = {"3be2b40b8c31": {
    "1": "test_a_swap_made_after_the_age_bound_carries_the_live_record",
    "2": "test_a_rebuild_leaves_the_old_copy_until_its_reader_is_done",
}}

PROOF_TIMEOUT_S = 300

_BEAT = ("devices", "cairn", "0", "groundloop", "beat.json")
_AGE_WAIT_S = 61.0     # past the 60 s bound, by the wall clock: no clock is patched


def _fixture_root() -> Path:
    root = scratch_dir("cairn-pristine-age-proof-") / "cairn"
    beat = root.joinpath(*_BEAT)
    beat.parent.mkdir(parents=True)
    beat.write_text('{"last_run": "FIRST"}')
    (root / "devices" / "tester" / "0").mkdir(parents=True)
    (root / "devices" / "tester" / "0" / "state.json").write_text('{"kept": true}')
    (root / "logs").mkdir()
    return root


class _FixtureRoot:
    """Point the module's snapshot machinery at a fixture tree, and put it back after."""

    def __init__(self, root: Path) -> None:
        self._root = str(root)

    def __enter__(self) -> Path:
        self._saved_root = _iso_mod._INSTANCE_ROOT
        self._saved_pristine = dict(_iso_mod._pristine)
        _iso_mod._INSTANCE_ROOT = self._root
        _iso_mod._pristine.update({"dir": None, "top": None, "builds": 0, "reuses": 0})
        return Path(self._root)

    def __exit__(self, *exc) -> None:
        _iso_mod._drop_pristine()
        _iso_mod._INSTANCE_ROOT = self._saved_root
        _iso_mod._pristine.update(self._saved_pristine)
        shutil.rmtree(Path(self._root).parent, ignore_errors=True)


def _drop(*copies) -> None:
    for c in copies:
        shutil.rmtree(Path(c).parent, ignore_errors=True)


def test_a_swap_made_after_the_age_bound_carries_the_live_record():
    with _FixtureRoot(_fixture_root()) as root:
        first = _iso_mod.snapshot_instance_space()
        assert Path(first).joinpath(*_BEAT).read_text() == '{"last_run": "FIRST"}', (
            "the first swap must carry the record as it stood")
        root.joinpath(*_BEAT).write_text('{"last_run": "LATER"}')
        soon = _iso_mod.snapshot_instance_space()
        builds_soon = _iso_mod.pristine_stats()["builds"]
        refreshes_soon = _iso_mod.pristine_stats().get("refreshes", 0)
        time.sleep(_AGE_WAIT_S)
        late = _iso_mod.snapshot_instance_space()
        seen = Path(late).joinpath(*_BEAT).read_text()
        # Past the bound the copy is rebuilt whole or, since ticket 240646eb4f0b, refreshed in
        # place: either one is the copy brought up to date, and exactly one must have happened.
        builds_late = (_iso_mod.pristine_stats()["builds"]
                       + _iso_mod.pristine_stats().get("refreshes", 0) - refreshes_soon)
        _drop(first, soon, late)
        # The cache is still a cache: inside the bound the copy is reused, so this is not a
        # build that copies the live root for every proof and passes for that reason.
        # A refresh counts too (ticket 240646eb4f0b): inside the bound nothing is brought up to date.
        assert builds_soon + refreshes_soon == 1, (
            f"a swap inside the age bound rebuilt or refreshed the pristine ({builds_soon} builds, "
            f"{refreshes_soon} refreshes)")
        assert seen == '{"last_run": "LATER"}', (
            f"a swap made {_AGE_WAIT_S:.0f} s after the record changed carried {seen}: the pristine "
            f"outlived its age bound")
        assert builds_late == 2, (
            f"expected one rebuild or refresh past the bound, saw {builds_late} builds and refreshes")


def test_a_rebuild_leaves_the_old_copy_until_its_reader_is_done():
    with _FixtureRoot(_fixture_root()) as root:
        old = _iso_mod.pristine_snapshot()
        in_cp, let_go = threading.Event(), threading.Event()
        real_run = subprocess.run
        result: dict = {}

        def held_cp(argv, *a, **kw):
            # Only the reader thread's swap copy is held; anything else runs as it was.
            if (threading.current_thread().name == "reader" and argv[:1] == ["cp"]
                    and argv[-2:-1] == [old]):
                in_cp.set()
                assert let_go.wait(30), "the test never released the held copy"
            return real_run(argv, *a, **kw)

        def reader():
            try:
                result["swap"] = _iso_mod.snapshot_instance_space()
            except Exception as e:   # noqa: BLE001 - the assertion below names it
                result["error"] = repr(e)

        _iso_mod.subprocess.run = held_cp
        try:
            t = threading.Thread(target=reader, name="reader")
            t.start()
            assert in_cp.wait(30), "the reader never reached its copy"
            # A rebuild while the read is in flight. A new top-level name forces it on either
            # build, so this tooth does not lean on the age bound.
            (root / "a_new_device_appeared").mkdir()
            new = _iso_mod.pristine_snapshot()
            old_still_there = Path(old).is_dir()
            let_go.set()
            t.join(60)
        finally:
            _iso_mod.subprocess.run = real_run
        assert new != old, "the rebuild did not happen, so this tooth measured nothing"
        assert old_still_there, "the rebuild removed the old copy while a reader was copying out of it"
        assert "error" not in result, f"the reader's copy failed: {result.get('error')}"
        swap = Path(result["swap"])
        assert swap.joinpath(*_BEAT).read_text() == '{"last_run": "FIRST"}', (
            "the reader's swap did not arrive whole")
        assert not Path(old).exists(), "the old copy outlived its last reader"
        _drop(swap)


def _main() -> int:
    checks = [globals()[n] for n in PROVES["3be2b40b8c31"].values()]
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
    print("green — a late swap carries the live record, and a rebuild waits for its reader")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
