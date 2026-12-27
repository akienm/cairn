"""Proof for ticket 68491904e999: the trouble fold applies emissions in the order they were written.

Measured 2026-12-27: ticket-unqueued-f0e7f3a6fe28-at-clearance emitted raise 16:39:07Z, clear
16:45:29Z, raise 16:48:42Z, all in ~/.cairn/logs/ticket/0. No read folded them for ~40 min, and the
read at 17:20:14Z folded raise, raise, then clear: _drain_walk walked per source, then per gate. The
store said CLEARED, at_count 2, while the last true event was a raise (Law 7).

1. raise, clear, raise for one pointer from one source, folded in one read, leave it live; raise,
   raise, clear leaves it cleared;
2. the same raise, clear, raise with the clear sent from a second source leaves it live;
3. a refused emission stops its source at its stamp, every gate of it: a clear that source wrote
   after it stays unfolded and its watermark does not move; the raise before it folds; another
   source's later raise still folds (one unreadable file never wedges the whole lane).

Scratch roots only. ``TroubleDevice`` is imported inside the teeth.

Run bare:  PYTHONPATH=. python3 cairn/devices/trouble/proofs/test_a_fold_applies_emissions_in_write_order.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {
    "68491904e999": {
        "1": "a_raise_after_a_clear_leaves_the_trouble_standing",
        "2": "write_order_holds_across_two_sources",
        "3": "a_refused_emission_stops_the_fold_at_its_stamp",
    },
}

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail:
        print(f"        {detail[:300]}")
    if not ok:
        FAILURES.append(name)


def _roots(world: Path) -> dict:
    return {k: world for k in ("repo", "commons", "instance")}


def _source(world: Path, device: str):
    from cairn.tools.base.diagnostic import DiagnosticBase

    class _Fixture(DiagnosticBase):
        @property
        def diagnostic_device(self) -> str:
            return device

    d = _Fixture()
    d.set_diagnostic_roots(_roots(world))
    return d


def _device(store: Path, world: Path):
    from cairn.devices.trouble.trouble import TroubleDevice
    dev = TroubleDevice(root=str(store), roots=_roots(world))
    dev.set_diagnostic_receiver(None)
    return dev


def _tick() -> None:
    time.sleep(0.002)  # emission names are microsecond stamps; keep them strictly ordered


def _raise(src, p: str, n: int) -> None:
    src.raise_trouble(p, why=f"fixture raise {n}", detail={"n": n})
    _tick()


def _clear(src, p: str) -> None:
    src.clear_trouble(p, by="fixture", what_changed="fixture clear")
    _tick()


def _live(store: Path, world: Path) -> list[str]:
    return sorted(t["id"] for t in _device(store, world).live())


def test_1(tmp: Path) -> None:
    name = PROVES["68491904e999"]["1"]
    try:
        world, store = tmp / "w1", tmp / "s1"
        a = _source(world, "a_fixture_source")
        _raise(a, "rcr", 1); _clear(a, "rcr"); _raise(a, "rcr", 2)
        _raise(a, "rrc", 1); _raise(a, "rrc", 2); _clear(a, "rrc")
        live = _live(store, world)
        check(name, live == ["rcr"], json.dumps({"live": live}))
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def test_2(tmp: Path) -> None:
    name = PROVES["68491904e999"]["2"]
    try:
        world, store = tmp / "w2", tmp / "s2"
        a, b = _source(world, "a_fixture_source"), _source(world, "b_fixture_source")
        _raise(a, "split", 1); _clear(b, "split"); _raise(a, "split", 2)
        live = _live(store, world)
        check(name, live == ["split"], json.dumps({"live": live}))
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def test_3(tmp: Path) -> None:
    name = PROVES["68491904e999"]["3"]
    try:
        world, store = tmp / "w3", tmp / "s3"
        a, b = _source(world, "a_fixture_source"), _source(world, "b_fixture_source")
        _raise(a, "held", 1)
        good = sorted((world / "logs" / "a_fixture_source").rglob("*.raise_trouble.json"))[-1]
        # a refused emission: a raise name stamped after the good one, whose body is not JSON
        stamp = good.name.split(".")
        stamp[2] = f"{int(stamp[2]) + 1:06d}"
        bad = good.with_name(".".join(stamp))
        bad.write_text("{not json", encoding="utf-8")
        _tick()
        _clear(a, "held")
        _raise(b, "elsewhere", 1)
        live = _live(store, world)
        from cairn.devices.trouble.shim import TroubleShim
        shim = TroubleShim(roots=_roots(world), root=store)
        marks = shim._load_watermarks()
        clear_marks = {k: v for k, v in marks.items() if k.endswith("::clear_trouble")}
        check(name, live == ["elsewhere", "held"] and not clear_marks,
              json.dumps({"live": live, "clear_marks": clear_marks}))
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="cairn-fold-order-proof-") as d:
        tmp = Path(d)
        test_1(tmp)
        test_2(tmp)
        test_3(tmp)
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    for f in FAILURES:
        print(f"  - {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
