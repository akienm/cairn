"""Proof for ticket 2c2e8f58a1c6: CC's shim turns each trouble into one fixit, and CC validates it.

Akien 2026-12-12: "instead of having trouble tickets piling up, they have to be converted to
fix-it tickets. That can be done automatically by the shim. And then they need to be gone over by
you to prove that they're valid. But once they're fix it tickets, they become part of your
workflow." cairn/devices/cc/shim.py converts on CC's ask (``cairn cc brief``), keeps a ledger
(trouble id -> fixit id), and records CC's verdict on each fixit.

Fixture: a scratch trouble store (live troubles at its top, one in cleared/), a scratch commons
holding the live ticket store charter, scratch sorted-door berths and trace, a scratch cc instance
root, and a scratch component carrying one proof sealed red and one sealed green. Every door is
the real one, pointed at scratch through shim.FIXIT_ROOTS, CAIRN_TROUBLES_DIR and the artifact
door's diagnostic roots. Nothing live is read or written.

  1. CC's ask casts one bug fixit, at design, for each live trouble with none, pointing at the
     trouble (box, id, path) and carrying its why and first detail; a second ask casts nothing;
  2. each fixit briefs as an item to validate; valid needs a proof red on disk and crosses the
     fixit to TICKETME naming it in fixes; not valid keeps it at design naming why; a judged
     fixit leaves the list and is not judged twice;
  3. the first pass is the backfill: every live trouble becomes a fixit in one ask;
  4. the shim never clears a trouble: the store reads byte for byte as it did;
  5. (ticket cbdd3b54adcd) a fixit's traces_to cites outline 3.4.3.8 phrase by phrase in the words of
     the outline item as it stands on disk.

    bin/cairn test cairn/devices/cc/proofs/test_the_shim_turns_each_trouble_into_one_fixit_cc_validates.py
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

# Tooth 5 reads outline 3.4.3.8 as text (ticket cbdd3b54adcd): an edit to it re-runs this proof.
SCANS = ["cairn/devices/cairn/requirements/03-ticket.md"]

PROVES = {"2c2e8f58a1c6": {
    "1": "test_cc_asking_casts_one_bug_fixit_per_live_trouble_pointing_at_it",
    "2": "test_cc_validates_each_fixit_and_only_a_red_proof_makes_it_valid",
    "3": "test_the_first_pass_backfills_every_live_trouble",
    "4": "test_the_shim_never_clears_a_trouble"},
    "cbdd3b54adcd": {"1": "test_a_fixits_traces_to_cites_outline_3_4_3_8_in_its_own_words"}}

RED = "cairn/x/proofs/test_reproduces.py"
GREEN = "cairn/x/proofs/test_already_green.py"


def _write(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj, indent=2), encoding="utf-8")


def _git(where: Path, *args: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    got = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True, env=env)
    assert got.returncode == 0, (args, got.stderr)


def _trouble(i: int) -> dict:
    return {"id": f"testing-trouble-{i:03d}", "standing": "OPEN", "why": f"WHY-{i:03d}: a fault",
            "count": 1, "first_seen": "2026-12-01T00:00:00+00:00", "last_seen": "2026-12-01T00:00:00+00:00",
            "occurrences": [{"at": "2026-12-01T00:00:00+00:00", "detail": f"FIRST-DETAIL-{i:03d}"}]}


@contextlib.contextmanager
def _world(live: int):
    from cairn.devices.cc import shim
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base import transitions
    from cairn.tools.base.ticket_log import _LIVE_CHARTER
    top = Path(scratch_dir("testing-2c2e8f58a1c6-"))
    store, cc, repo, commons = top / "troubles", top / "cc", top / "repo", top / "CairnCommons"
    for i in range(live):
        _write(store / f"testing-trouble-{i:03d}.json", _trouble(i))
    _write(store / "cleared" / "testing-trouble-cleared.json",
           {**_trouble(999), "id": "testing-trouble-cleared", "standing": "CLEARED"})
    for rel, verdict in ((RED, "red"), (GREEN, "green")):
        _write(repo / rel, '"""testing: a proof."""\n')
        stem = Path(rel).stem
        _write(repo / "cairn" / "x" / "validations" / f"{stem}.json",
               [{"claim": f"testing: {stem}", "verdict": verdict, "date": "2026-12-12T00:00:00"}])
    tickets = commons / "tickets"
    tickets.mkdir(parents=True)
    live_charter = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
        Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
    shutil.copyfile(live_charter, tickets / "_charter+why.json")
    for cmd in (["init", "-q"], ["config", "user.name", "testing"], ["config", "user.email", "testing@invalid"],
                ["add", "-A"], ["commit", "-q", "-m", "testing: the store charter"]):
        _git(commons, *cmd)
    saved_roots, saved_env = dict(shim.FIXIT_ROOTS), {k: os.environ.get(k) for k in
                                                     ("CAIRN_TROUBLES_DIR", transitions.PROOF_ENV)}
    saved_address = shim.address
    shim.FIXIT_ROOTS.update({"tickets": tickets, "berths": top / "berths", "trace": top / "trace",
                             "repo": None, "commons": commons})
    os.environ["CAIRN_TROUBLES_DIR"] = str(store)
    os.environ[transitions.PROOF_ENV] = "testing-2c2e8f58a1c6"
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": repo})
    # CC's own instance root is the scratch one: brief_main asks address for it at call time.
    shim.address = types.SimpleNamespace(instance_path=lambda *a, **k: cc)
    try:
        yield types.SimpleNamespace(top=top, store=store, cc=cc, repo=repo, commons=commons, tickets=tickets)
    finally:
        shim.address = saved_address
        shim.FIXIT_ROOTS.clear()
        shim.FIXIT_ROOTS.update(saved_roots)
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        A.set_diagnostic_roots(None)


def _ask(w) -> str:
    """CC asks its shim what it needs to know: ``cairn cc brief``, in process."""
    from cairn.devices.cc import shim
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = shim.brief_main(["50"])
    assert rc == 0, out.getvalue()
    return out.getvalue()


def _fixits(w) -> list[dict]:
    from cairn.tools.base import ticket_file as tf
    return [tf.read_ticket(p) for p in tf.plans(w.tickets)]


def _ledger(w) -> list[dict]:
    p = w.cc / "trouble_fixits.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def test_cc_asking_casts_one_bug_fixit_per_live_trouble_pointing_at_it():
    with _world(2) as w:
        _ask(w)
        docs = _fixits(w)
        assert len(docs) == 2, [d.get("title") for d in docs]
        by_trouble = {}
        for d in docs:
            assert d["node_class"] == "bug", d["node_class"]
            assert "[THINKME" in d["workflow_and_state"], d["workflow_and_state"]
            how = d["measured"][0]["how"]
            tid = next(t for t in ("testing-trouble-000", "testing-trouble-001") if t in how)
            by_trouble[tid] = d
            assert str(w.store / f"{tid}.json") in how and " on box " in how, how
            assert d["why"] == f"WHY-{tid[-3:]}: a fault", d["why"]
            assert f"FIRST-DETAIL-{tid[-3:]}" in d["measured"][0]["saw"], d["measured"][0]["saw"]
            assert Path(d["sorted_berth"]).is_file(), d["sorted_berth"]
        assert sorted(by_trouble) == ["testing-trouble-000", "testing-trouble-001"]
        assert not any("cleared" in d["measured"][0]["how"] for d in docs), "a cleared trouble was cast"
        led = _ledger(w)
        assert sorted((r["trouble"], r["fixit"]) for r in led) == sorted(
            (t, d["id"]) for t, d in by_trouble.items()), led
        first = sorted(p.name for p in w.tickets.glob("*.json"))
        _ask(w)
        assert sorted(p.name for p in w.tickets.glob("*.json")) == first, "a second ask cast again"
        assert len(_ledger(w)) == 2, _ledger(w)


def test_cc_validates_each_fixit_and_only_a_red_proof_makes_it_valid():
    from cairn.devices.cc import shim
    with _world(2) as w:
        out = _ask(w)
        led = {r["trouble"]: r["fixit"] for r in _ledger(w)}
        one, two = led["testing-trouble-000"], led["testing-trouble-001"]
        for f in (one, two):
            assert f"fixit {f} from trouble" in out and "validate it" in out, out
        before = {d["id"]: d["workflow_and_state"] for d in _fixits(w)}
        for bad in ((one, "valid", str(w.repo / GREEN)), (one, "valid", str(w.repo / "cairn/x/proofs/absent.py")),
                    ("ffffffffffff", "valid", str(w.repo / RED)), (one, "maybe", "x")):
            try:
                shim.judge_fixit(*bad, root=w.cc)
            except ValueError:
                pass
            else:
                raise AssertionError(f"judged without a red on disk: {bad}")
        assert {d["id"]: d["workflow_and_state"] for d in _fixits(w)} == before, "a refused verdict wrote"
        shim.judge_fixit(one, "valid", str(w.repo / RED), root=w.cc)
        shim.judge_fixit(two, "not-valid", "NO-PROOF-REDS: the fault did not reproduce", root=w.cc)
        docs = {d["id"]: d for d in _fixits(w)}
        assert "[TICKETME" in docs[one]["workflow_and_state"], docs[one]["workflow_and_state"]
        assert [Path(p).name for p in docs[one]["fixes"]] == [Path(RED).name], docs[one].get("fixes")
        assert "[THINKME" in docs[two]["workflow_and_state"], docs[two]["workflow_and_state"]
        assert "NO-PROOF-REDS" in json.dumps(docs[two].get("fixme")), docs[two].get("fixme")
        try:
            shim.judge_fixit(one, "not-valid", "twice", root=w.cc)
        except ValueError:
            pass
        else:
            raise AssertionError("a judged fixit was judged again")
        again = _ask(w)
        assert "validate it" not in again, again


def test_the_first_pass_backfills_every_live_trouble():
    from cairn.devices.cc import shim
    with _world(12) as w:
        waiting = [it for it in shim.brief(None, root=w.cc) if it["kind"] == "fixit"]
        assert len(waiting) == 1 and "12 live trouble(s), no fixit cast" in waiting[0]["text"], waiting
        out = _ask(w)
        assert len(_fixits(w)) == 12 and len(_ledger(w)) == 12, (len(_fixits(w)), len(_ledger(w)))
        assert out.count("validate it") == 12, out
        assert "no fixit cast" not in out, out


def test_the_shim_never_clears_a_trouble():
    from cairn.devices.cc import shim
    from cairn.devices.trouble.tools.store import store

    def snap(d: Path) -> dict:
        return {p.relative_to(d).as_posix(): p.read_bytes() for p in sorted(d.rglob("*")) if p.is_file()}

    with _world(3) as w:
        before, live = snap(w.store), len(store.live(root=w.store))
        _ask(w)
        led = {r["trouble"]: r["fixit"] for r in _ledger(w)}
        shim.judge_fixit(led["testing-trouble-000"], "valid", str(w.repo / RED), root=w.cc)
        shim.judge_fixit(led["testing-trouble-001"], "not-valid", "testing", root=w.cc)
        _ask(w)
        assert snap(w.store) == before, "the trouble store changed under the shim"
        assert len(store.live(root=w.store)) == live == 3


def _outline_item(num: str) -> str:
    """The outline item ``num`` as it stands on disk: its line through the line before the next item,
    case folded and whitespace collapsed."""
    import re
    lines = (ROOT / "cairn" / "devices" / "cairn" / "requirements" / "03-ticket.md").read_text(
        encoding="utf-8").splitlines()
    start = next(i for i, x in enumerate(lines) if x.lstrip().startswith(f"- {num} "))
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"\s*- \d", lines[i])), len(lines))
    return " ".join(" ".join(lines[start:end]).split()).casefold()


def test_a_fixits_traces_to_cites_outline_3_4_3_8_in_its_own_words():
    """Ticket cbdd3b54adcd: the fixit the shim casts cites 3.4.3.8 phrase by phrase in the outline's words."""
    import re
    item = _outline_item("3.4.3.8")
    with _world(1) as w:
        _ask(w)
        (doc,) = _fixits(w)
    got = re.search(r"outline 3\.4\.3\.8 \(([^)]*)\)", doc["traces_to"])
    assert got, f"the fixit's traces_to cites no outline 3.4.3.8: {doc['traces_to']!r}"
    phrases = [" ".join(p.split()).casefold() for p in got.group(1).split(";") if p.strip()]
    assert phrases, doc["traces_to"]
    for p in phrases:
        assert p in item, f"cited {p!r}, and outline 3.4.3.8 reads {item!r}"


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
