"""Proof for ticket 93ced771770e: CC's shim puts a periodic review-and-prioritise item into its briefing.

Akien 2026-12-12 (relayed): the shim injects a periodic "review and prioritise" item, so the
fixits' priorities are reviewed on a cadence instead of never. On its pulse the shim writes ONE
item into the briefing store (briefing/review-and-prioritise.json) when the last recorded review
is older than the cadence (a hypothesis in the cc charter, hypotheses.review_cadence_hours), or a
fixit stands without a reviewed priority. ``cairn cc reviewed <fixit>=<priority> ...`` records the
priorities, stamps the time and clears the item.

Fixture: a scratch cc instance root (shim.address patched to it) holding a fixit ledger, and a
fake clock handed to the real CCShim.on_pulse. Nothing live is read or written.

  1. on its pulse, one review item appears when the review is stale or unreviewed fixits stand;
     never two;
  2. reviewed clears the item and stamps the time; the next pulse inside the cadence adds none.

    bin/cairn test cairn/devices/cc/proofs/test_the_shim_asks_for_a_review_on_its_pulse.py
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"93ced771770e": {
    "1": "test_the_pulse_puts_one_review_item_when_stale_or_unreviewed",
    "2": "test_reviewed_clears_the_item_and_the_next_pulse_inside_the_cadence_adds_none"}}

T0 = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)


@contextlib.contextmanager
def _world(fixits=("f1", "f2")):
    from cairn.devices.cc import shim
    with scratch_dir("cc-review") as d:
        root = Path(d) / "cc0"
        root.mkdir()
        with open(root / "trouble_fixits.jsonl", "w", encoding="utf-8") as fh:
            for i, f in enumerate(fixits):
                fh.write(json.dumps({"trouble": f"t{i}", "fixit": f, "at": T0.isoformat()}) + "\n")
        real = shim.address
        shim.address = types.SimpleNamespace(instance_path=lambda dev, inst: root)
        try:
            yield shim, root
        finally:
            shim.address = real


def _items(root: Path) -> list[Path]:
    return sorted((root / "briefing").glob("*.json")) if (root / "briefing").exists() else []


def _pulse(shim, at) -> dict:
    s = shim.CCShim()
    s.probes = lambda: []          # the probe set is not this ticket's; the review rides beside it
    return s.on_pulse(at, {})


def _reviewed(shim, *args) -> int:
    with contextlib.redirect_stdout(io.StringIO()):
        return shim.reviewed_main(list(args))


def test_the_pulse_puts_one_review_item_when_stale_or_unreviewed():
    with _world() as (shim, root):
        cad = shim.review_cadence()
        assert cad == timedelta(hours=24), f"the charter's cadence hypothesis reads {cad}"
        rec = _pulse(shim, T0)
        assert rec["review"]["due"] is True, rec["review"]
        _pulse(shim, T0 + timedelta(minutes=5))
        items = _items(root)
        assert len(items) == 1, f"two pulses left {len(items)} items: {items}"
        item = json.loads(items[0].read_text())
        assert item["kind"] == "review" and "2 without a reviewed priority" in item["text"], item
        briefed = [i for i in shim.brief(None, root=root) if i["kind"] == "review"]
        assert len(briefed) == 1, f"the briefing carries {len(briefed)} review items"
    # stale alone: every fixit reviewed, but the review is older than the cadence
    with _world() as (shim, root):
        assert _reviewed(shim, "f1=1", "f2=2") == 0
        assert not _items(root)
        assert _pulse(shim, datetime.now(timezone.utc) + timedelta(hours=25))["review"]["due"] is True
        assert len(_items(root)) == 1
    # unreviewed alone: a fresh review, then a new fixit stands without a priority
    with _world() as (shim, root):
        assert _reviewed(shim, "f1=1", "f2=2") == 0
        with open(root / "trouble_fixits.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"trouble": "t9", "fixit": "f9"}) + "\n")
        rec = _pulse(shim, datetime.now(timezone.utc))
        assert rec["review"]["due"] is True and rec["review"]["stale"] is False, rec["review"]
        assert len(_items(root)) == 1


def test_reviewed_clears_the_item_and_the_next_pulse_inside_the_cadence_adds_none():
    with _world() as (shim, root):
        _pulse(shim, T0)
        assert len(_items(root)) == 1
        before = datetime.now(timezone.utc)
        assert _reviewed(shim, "f1=2", "f2=1") == 0
        assert not _items(root), "reviewed left the item standing"
        stamp = json.loads((root / "review_stamp.json").read_text())
        assert datetime.fromisoformat(stamp["at"]) >= before and stamp["fixits"] == {"f1": 2, "f2": 1}
        led = [json.loads(x) for x in (root / "trouble_fixits.jsonl").read_text().splitlines()]
        assert {(r["fixit"], r["priority"]) for r in led if "priority" in r} == {("f1", 2), ("f2", 1)}
        rec = _pulse(shim, datetime.now(timezone.utc) + timedelta(hours=23))
        assert rec["review"]["due"] is False and not _items(root), "a pulse inside the cadence added one"
        # a refused review writes nothing and keeps any item
        _pulse(shim, datetime.now(timezone.utc) + timedelta(hours=30))
        assert _reviewed(shim, "nope=1") == 1 and len(_items(root)) == 1
        assert _reviewed(shim, "f1=high") == 1 and len(_items(root)) == 1


def main() -> int:
    fails = 0
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"  FAIL {name}  — {type(exc).__name__}: {exc}")
    print(f"\n{'GREEN' if not fails else 'RED'} — {len(tests) - fails}/{len(tests)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
