"""Proof that build_inspector holds the validation record's one writer and its one-record shape,
one component at a time.

Ticket eadc004b7aef. The tester's proof test_validation_store held both by reading the whole tree
(census 2026-12-06: 1389 files outside the tester): a second writer to a validations/ path
anywhere in class-space, and a validations file holding other than one record. persist_validation
writes a one-element list, always (a48f95c51a41), so either shape is a write that came around the
door. Now the second writer is a row of ``a_retired_spelling_stays_retired`` (retired by
a48f95c51a41, excepted at the store's own home), and ``component_color``, which already reads every
seal, reds a seal file of any other shape.

Hermetic: every tooth reads a fixture tree under scratch, never the live tree. The writer's
spelling is never written in this file: the teeth plant the seed row's ``example``.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_validation_has_one_writer_and_one_record.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROVES = {"eadc004b7aef": {"1": "test_the_second_writer_is_a_declared_retired_row",
                        "2": "test_a_write_around_the_store_reds_and_its_home_reads_green",
                        "3": "test_a_seal_file_of_any_other_shape_reds"}}

PROOF_TIMEOUT_S = 600

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

RETIRED = "a_retired_spelling_stays_retired"
COLOR = "component_color"
DOOR = "a48f95c51a41"
STORE = "cairn/tools/validation_store"


def _component(root: Path, rel: str) -> Path:
    """The smallest thing the census calls a component: a dir with a charter, code and a proof."""
    d = root / rel
    (d / "proofs").mkdir(parents=True)
    rung = Path(rel).parts[-2].rstrip("s")
    charter = {"component": Path(rel).name, "runtime_role": rung, "gated_by": ["CC"],
               "how_it_learns": "fixture component, does not learn", "public_interface": [],
               "claim_provenance": {"role": "cc-read", "what": "cc-read", "why": "cc-read"}}
    (d / "intention+why.json").write_text(json.dumps(charter))
    (d / "code.py").write_text("def helper():\n    return 1\n")
    (d / "proofs" / "test_x.py").write_text("assert True\n")
    return d


def _found(root: Path, component: str, method: str) -> list[dict]:
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    r = inspect(root=root, component=component)
    assert method in r["sieves_run"], f"{method} did not run against {component}: {r['sieves_run']}"
    return [f for f in r["findings"] if f["method"] == method]


def _tree(tag: str) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir(f"one-writer-one-record-{tag}-") / "cairn"


def _row() -> dict:
    from cairn.devices.codemother.machines.build_inspector import inspector
    rows = (inspector.sieve_seeds().get(RETIRED) or {}).get("dials", {}).get("retired") or []
    mine = [r for r in rows if r.get("retired_by") == DOOR]
    assert len(mine) == 1, f"one retired row is the second writer, retired by {DOOR}: {mine}"
    return mine[0]


def test_the_second_writer_is_a_declared_retired_row():
    r = _row()
    assert re.search(r["spelling"], r["example"]), f"the row's example does not spell it: {r}"
    assert "validations" in r["example"], f"the example writes a validations path: {r}"
    assert r["suffixes"] == [".py"], f"the writer is a module: {r}"
    assert r.get("except") == [STORE], f"the store's home, and only it, may write the record: {r}"


def test_a_write_around_the_store_reds_and_its_home_reads_green():
    r = _row()
    root = _tree("writer")
    d = _component(root, "tools/bypass")
    (d / "writer.py").write_text("X = 1\n" + r["example"] + "\n", encoding="utf-8")
    got = _found(root, "bypass", RETIRED)
    assert len(got) == 1, f"one write around the store, one finding: {got}"
    assert "tools/bypass/writer.py:2" in got[0]["about"] and DOOR in got[0]["about"], got[0]["about"]
    home = _component(root, STORE.split("cairn/", 1)[1])
    (home / "validation_store.py").write_text(r["example"] + "\n", encoding="utf-8")
    assert _found(root, home.name, RETIRED) == [], "the store's own home read as a second writer"
    proofs = _component(root, "tools/forger")
    (proofs / "proofs" / "test_forge.py").write_text(r["example"] + "\n", encoding="utf-8")
    assert _found(root, "forger", RETIRED) == [], "a proof that forges a record read as a writer"


def _shape_findings(root: Path, component: str) -> list[str]:
    return [f["about"] for f in _found(root, component, COLOR) if f["about"].startswith("seal file ")]


def test_a_seal_file_of_any_other_shape_reds():
    root = _tree("shape")
    record = {"verdict": "green", "evidence": {}}
    d = _component(root, "tools/sealed")
    (d / "validations").mkdir()
    seal = d / "validations" / "test_x.json"
    seal.write_text(json.dumps([record]))
    assert _shape_findings(root, "sealed") == [], "a one-record seal read as the wrong shape"
    for shape in ([record, record], record, []):
        seal.write_text(json.dumps(shape))
        got = _shape_findings(root, "sealed")
        assert got == ["seal file test_x.json holds one record"], (shape, got)
    seal.write_text(json.dumps([record]))
    (d / "validations" / "test_gone.json").write_text(json.dumps([record, record]))
    got = _shape_findings(root, "sealed")
    assert got == ["seal file test_gone.json holds one record"], f"a seal whose proof is gone went unread: {got}"
    (d / "validations" / "test_gone.json").write_text(json.dumps([record]))
    assert _shape_findings(root, "sealed") == [], (
        "a one-record seal whose proof is gone is history (outline 1.3.7.1), never a finding")


def main() -> int:
    failed = 0
    teeth = PROVES["eadc004b7aef"]
    for name in teeth.values():
        try:
            globals()[name]()
            print(f"  ok    {name}")
        except Exception as e:  # noqa: BLE001 — the reason is the record
            failed += 1
            print(f"  FAIL  {name}\n        {type(e).__name__}: {str(e)[:400]}")
    print(f"{'RED' if failed else 'GREEN'} — {len(teeth) - failed}/{len(teeth)} teeth")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
