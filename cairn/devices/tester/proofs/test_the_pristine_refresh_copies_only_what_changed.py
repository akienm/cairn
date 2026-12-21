"""Past its age bound the pristine is refreshed: only what changed in the live root is copied.

WHAT THIS DEFENDS (ticket 240646eb4f0b, orchestrator ruling 2026-12-21 on 3be2b40b8c31: keep the
60 s bound, make the rebuild cheap). Ticket 3be2b40b8c31 gave the tester's one PRISTINE copy of
the instance root an age bound and rebuilt the whole copy each time it crossed it. Measured
2026-12-21: a whole rebuild of the live ~/.cairn (689 MB after _snapshot_ignore) took 5.4-13.7 s
with a tier running, about +9% to +23% of a tier's wall at one rebuild a minute, while in the same
minutes exactly one file (2398 bytes) changed and a size+mtime walk of the 46829 kept files took
0.42-0.56 s. So a copy past its bound is brought up to date in place by copying what changed.

Teeth (each a hollow build fails):
  1. Past the age bound, a file changed in the live root and a file new in it arrive in the
     pristine, a file deleted from it leaves, and a file that did not change is not copied: it
     keeps its inode. A whole rebuild makes every file new and reds on that inode.
  2. A reader holding a lease on the pristine while it is brought up to date gets a whole copy,
     byte-equal to the pristine as it was when the lease was taken: a leased copy is never
     changed in place. (A guard: the whole rebuild of 3be2b40b8c31 already holds it, and a
     refresh that wrote into a leased copy would red it.)
  3. A refreshed copy keeps the snapshot's rules: a bulk folder arrives empty however much lands
     in it, a scheduler/last_fired.json changed in the live root reads nothing-due in the copy,
     and a top-level change still rebuilds whole.

The age is crossed by setting _pristine['built'] back, not by waiting. The fixture root is the
point, as in test_isolation: the rule is asserted, not a fact about this laptop's ~/.cairn.

Proof: exit 0 = green.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.tester import isolation as _iso_mod            # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir              # noqa: E402

PROVES = {"240646eb4f0b": {
    "1": "test_past_the_bound_only_what_changed_is_copied",
    "2": "test_a_leased_copy_is_never_changed_in_place",
    "3": "test_a_refreshed_copy_keeps_the_snapshots_rules",
}}

_CHANGED = ("devices", "cairn", "0", "groundloop", "beat.json")
_UNCHANGED = ("devices", "tester", "0", "state.json")
_GONE = ("devices", "tester", "0", "old.json")
_NEW = ("devices", "tester", "0", "new.json")
_FIRED = ("devices", "cairn", "0", "scheduler", "last_fired.json")


def _fixture_root() -> Path:
    root = scratch_dir("cairn-pristine-refresh-proof-") / "cairn"
    for rel, body in ((_CHANGED, '{"last_run": "FIRST"}'), (_UNCHANGED, '{"kept": true}'),
                      (_GONE, '{"going": true}'),
                      (_FIRED, json.dumps({"nightly": "2026-12-21T00:00:00+00:00"}))):
        p = root.joinpath(*rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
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
        _iso_mod._pristine.update({"dir": None, "top": None, "builds": 0, "reuses": 0,
                                  "refreshes": 0, "manifest": None})
        return Path(self._root)

    def __exit__(self, *exc) -> None:
        _iso_mod._drop_pristine()
        _iso_mod._INSTANCE_ROOT = self._saved_root
        _iso_mod._pristine.clear()
        _iso_mod._pristine.update(self._saved_pristine)
        shutil.rmtree(Path(self._root).parent, ignore_errors=True)


def _age_out() -> None:
    """Cross the age bound without waiting: the copy reads as built one bound and a second ago."""
    _iso_mod._pristine["built"] -= _iso_mod._PRISTINE_MAX_AGE_S + 1.0


def _refreshes() -> int:
    return int(_iso_mod.pristine_stats().get("refreshes", 0))


def test_past_the_bound_only_what_changed_is_copied():
    with _FixtureRoot(_fixture_root()) as root:
        first = Path(_iso_mod.pristine_snapshot())
        # An open descriptor pins the inode: a rebuild that removed the old copy cannot hand the
        # freed inode number to its new file (tmpfs reuses them), so a rebuild reds here.
        pin = os.open(first.joinpath(*_UNCHANGED), os.O_RDONLY)
        kept_inode = os.fstat(pin).st_ino
        root.joinpath(*_CHANGED).write_text('{"last_run": "LATER, and longer"}')
        root.joinpath(*_NEW).write_text('{"new": true}')
        root.joinpath(*_GONE).unlink()
        _age_out()
        now = Path(_iso_mod.pristine_snapshot())
        changed = now.joinpath(*_CHANGED).read_text()
        new_there = now.joinpath(*_NEW).is_file()
        gone_there = now.joinpath(*_GONE).exists()
        same_inode = now.joinpath(*_UNCHANGED).stat().st_ino == kept_inode
        unchanged_body = now.joinpath(*_UNCHANGED).read_text()
        os.close(pin)
        assert changed == '{"last_run": "LATER, and longer"}', (
            f"past the bound the pristine carried {changed}: the changed file did not arrive")
        assert new_there, "a file new in the live root did not arrive in the pristine"
        assert not gone_there, "a file deleted from the live root is still in the pristine"
        assert unchanged_body == '{"kept": true}', "the unchanged file's bytes moved"
        assert same_inode, (
            "the unchanged file was copied again (its inode moved): the pristine was rebuilt "
            "whole, not refreshed")
        assert _refreshes() == 1, f"expected one refresh, the stats say {_refreshes()}"


def test_a_leased_copy_is_never_changed_in_place():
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
            # Past the bound with the top-level names unchanged, while the lease is held.
            root.joinpath(*_CHANGED).write_text('{"last_run": "LATER"}')
            _age_out()
            new = _iso_mod.pristine_snapshot()
            old_body = Path(old).joinpath(*_CHANGED).read_text() if Path(old).is_dir() else None
            let_go.set()
            t.join(60)
        finally:
            _iso_mod.subprocess.run = real_run
        assert old_body == '{"last_run": "FIRST"}', (
            f"the leased copy changed under its reader (it reads {old_body})")
        assert "error" not in result, f"the reader's copy failed: {result.get('error')}"
        swap = Path(result["swap"])
        seen = swap.joinpath(*_CHANGED).read_text()
        assert seen == '{"last_run": "FIRST"}', (
            f"the reader's swap carried {seen}, not the pristine as it was when the lease was taken")
        assert new != old, "a leased copy was handed out as the brought-up-to-date pristine"
        assert Path(new).joinpath(*_CHANGED).read_text() == '{"last_run": "LATER"}', (
            "the pristine that replaced the leased copy does not carry the change")
        assert not Path(old).exists(), "the old copy outlived its last reader"
        shutil.rmtree(swap.parent, ignore_errors=True)


def test_a_refreshed_copy_keeps_the_snapshots_rules():
    with _FixtureRoot(_fixture_root()) as root:
        first = Path(_iso_mod.pristine_snapshot())
        (root / "logs" / "today.log").write_text("x" * 4096)
        root.joinpath(*_FIRED).write_text(json.dumps({"nightly": "2026-12-21T09:00:00+00:00"}))
        _age_out()
        now = Path(_iso_mod.pristine_snapshot())
        logs = sorted(p.name for p in (now / "logs").iterdir())
        fired = json.loads(now.joinpath(*_FIRED).read_text())
        refreshed = _refreshes()
        builds_before_top = _iso_mod.pristine_stats()["builds"]
        (root / "a_new_device_appeared").mkdir()
        _age_out()
        after_top = Path(_iso_mod.pristine_snapshot())
        builds_after_top = _iso_mod.pristine_stats()["builds"]
        refreshes_after_top = _refreshes()
        assert refreshed == 1, (
            f"nothing was refreshed past the bound ({refreshed} refreshes), so the rules below "
            f"were not measured over a refreshed copy")
        assert now == first, "the refresh handed out a different directory, not the pristine brought up to date"
        assert logs == [], f"a bulk folder arrived with contents in the refreshed copy: {logs}"
        assert fired == {"nightly": _iso_mod._NOTHING_DUE}, (
            f"the refreshed copy's last_fired.json reads {fired}, not nothing-due")
        assert after_top != now and (after_top / "a_new_device_appeared").is_dir(), (
            "a top-level change did not rebuild the pristine whole")
        assert builds_after_top == builds_before_top + 1 and refreshes_after_top == refreshed, (
            f"a top-level change was refreshed, not rebuilt (builds {builds_before_top} -> "
            f"{builds_after_top}, refreshes {refreshed} -> {refreshes_after_top})")


def _main() -> int:
    checks = [globals()[n] for n in PROVES["240646eb4f0b"].values()]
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
    print("green — past its bound the pristine copies only what changed, and keeps its rules")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
