"""Proof for the build_inspector sieve that holds a declared list of retired spellings retired,
one component at a time.

Ticket 7ce64198f7b4. Four proofs each held one retired spelling by reading the whole tree, so each
seal staled on any edit anywhere (census 2026-12-06): learning_block's flat trace address,
chart_gate's deleted floor guard, outline_check's retired outline file name and watchme's probes
that posted watch to the harbor. ``a_retired_spelling_stays_retired`` reads the seed's
``retired`` rows and reds a component that spells one, naming file, line and the retiring ticket.

Hermetic: every tooth reads a fixture tree under scratch, never the live tree. The spellings are
never written in this file: each tooth plants a row's ``example`` read from the seed.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_retired_spelling_stays_retired.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROVES = {"7ce64198f7b4": {"1": "test_the_sieve_is_registered_with_a_readable_list",
                        "2": "test_each_rows_example_reds_naming_file_line_and_ticket",
                        "3": "test_a_skipped_part_an_excepted_home_or_a_lone_half_reads_green",
                        "4": "test_a_file_named_by_a_retired_spelling_reds",
                        "5": "test_a_nested_components_spelling_is_not_its_holders",
                        "6": "test_an_unreadable_list_reds_rather_than_reading_green"},
          "7ce7e5fa8c47": {"1": "test_a_file_named_by_a_retired_spelling_reds"}}

PROOF_TIMEOUT_S = 600

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

SIEVE = "a_retired_spelling_stays_retired"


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


def _found(root: Path, component: str) -> list[dict]:
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    r = inspect(root=root, component=component)
    assert SIEVE in r["sieves_run"], f"{SIEVE} did not run against {component}: {r['sieves_run']}"
    return [f for f in r["findings"] if f["method"] == SIEVE]


def _tree(tag: str) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir(f"retired-spelling-{tag}-") / "cairn"


def _rows() -> list[dict]:
    from cairn.devices.codemother.machines.build_inspector import inspector
    return inspector.sieve_seeds()[SIEVE]["dials"]["retired"]


def _plant(d: Path, r: dict, stem: str = "planted") -> str:
    """Write the row's example where the row reads, in its first suffix; return the rel path."""
    suffix = r["suffixes"][0]
    sub = Path(r["within_part"]) if r.get("within_part") else Path(".")
    (d / sub).mkdir(parents=True, exist_ok=True)
    rel = (sub / f"{stem}{suffix}").as_posix()
    (d / rel).write_text("X = 1\n" + r["example"] + "\n", encoding="utf-8")
    return rel


def test_the_sieve_is_registered_with_a_readable_list():
    from cairn.devices.codemother.machines.build_inspector import inspector
    assert SIEVE in inspector.SIEVES, f"{SIEVE} is not in SIEVES, so it judges nothing"
    rows = _rows()
    for r in rows:
        assert re.search(r["spelling"], r["example"]), f"a row's example does not spell it: {r}"
        assert re.fullmatch(r"[0-9a-f]{12}", r["retired_by"]), f"retired_by is not a ticket id: {r}"
        if r.get("with"):
            assert re.search(r["with"], r["example"]), f"the example lacks the row's with: {r}"


def test_each_rows_example_reds_naming_file_line_and_ticket():
    root = _tree("each")
    for i, r in enumerate(_rows()):
        d = _component(root, f"tools/bad{i}")
        rel = _plant(d, r)
        got = _found(root, f"bad{i}")
        assert len(got) == 1, f"row {i} ({r['retired_by']}): one planted spelling, one finding: {got}"
        about = got[0]["about"]
        assert f"tools/bad{i}/{rel}:2" in about and r["retired_by"] in about, about


def test_a_skipped_part_an_excepted_home_or_a_lone_half_reads_green():
    root = _tree("green")
    rows = _rows()
    for i, r in enumerate(rows):
        d = _component(root, f"tools/good{i}")
        for part in (r.get("skip_parts") or ("proofs", "validations", "__pycache__")):
            _plant(d / part, r)
        (d / f"other{'.txt' if '.txt' not in r['suffixes'] else '.json'}").write_text(r["example"] + "\n")
        assert _found(root, f"good{i}") == [], f"row {i}: a skipped part or an unread kind read red"
        # non-vacuity: the same component reds once a read file spells it
        _plant(d, r)
        assert len(_found(root, f"good{i}")) == 1, f"row {i}: the planted spelling went uncounted"
    # an excepted home spells its own address green
    for r in [r for r in rows if r.get("except")]:
        home = _component(root, r["except"][0].split("cairn/", 1)[1])
        _plant(home, r)
        assert _found(root, home.name) == [], f"{home} is the row's home and may spell it"
    # a row with a second half reds only when the file holds both
    for i, r in enumerate([r for r in rows if r.get("with")]):
        d = _component(root, f"tools/half{i}")
        half = re.sub(r["with"], "", r["example"])
        assert not re.search(r["with"], half) and re.search(r["spelling"], half), half
        sub = d / (r.get("within_part") or ".")
        sub.mkdir(parents=True, exist_ok=True)
        (sub / f"half{r['suffixes'][0]}").write_text(half + "\n")
        assert _found(root, f"half{i}") == [], f"row {r['retired_by']}: one half alone read red"
        # outside its within_part the full example reads green too
        if r.get("within_part"):
            (d / f"top{r['suffixes'][0]}").write_text(r["example"] + "\n")
            assert _found(root, f"half{i}") == [], "a file outside the row's within_part read red"


def test_a_file_named_by_a_retired_spelling_reds():
    """A fixture row whose spelling names a file, planted over the live seeds: no live row has to
    name a file for the behaviour to stay held (outline 1.3.7.1.1 deleted the one that did)."""
    from cairn.devices.codemother.machines.build_inspector import inspector
    real = inspector.sieve_seeds
    fname = "FixtureRetiredName.txt"
    row = {"spelling": r"FixtureRetiredName\.txt", "suffixes": [".py"], "retired_by": "0" * 12,
           "example": f'X = "{fname}"'}
    root = _tree("name")
    d = _component(root, "tools/holds")
    (d / fname).write_text("nothing spelled inside\n")
    try:
        inspector.sieve_seeds = lambda: {**real(), SIEVE: {"dials": {"retired": [row]}}}
        got = _found(root, "holds")
    finally:
        inspector.sieve_seeds = real
    assert len(got) == 1 and f"tools/holds/{fname} (its name)" in got[0]["about"], got


def test_a_nested_components_spelling_is_not_its_holders():
    root = _tree("nest")
    r = _rows()[0]
    _component(root, "devices/holder")
    nested = _component(root, "devices/holder/machines/nested")
    _plant(nested, r)
    assert _found(root, "holder") == [], "the holder wore its machine's spelling"
    assert len(_found(root, "nested")) == 1, "the machine's own spelling went uncounted"


def test_an_unreadable_list_reds_rather_than_reading_green():
    from cairn.devices.codemother.machines.build_inspector import inspector
    real = inspector.sieve_seeds
    root = _tree("bad")
    _component(root, "tools/plain")
    try:
        for broken in ({}, {"dials": {"retired": []}}, {"dials": {"retired": [{"spelling": "x"}]}},
                       {"dials": {"retired": [{"spelling": "(", "suffixes": [".py"],
                                               "retired_by": "0" * 12, "example": "("}]}}):
            inspector.sieve_seeds = lambda b=broken: {SIEVE: b}
            got = inspector.SIEVES[SIEVE]({"component": "plain", "dir": "tools/plain"}, root / "tools/plain")
            assert len(got) == 1 and got[0]["about"] == "retired spellings readable", (broken, got)
    finally:
        inspector.sieve_seeds = real


def main() -> int:
    failed = 0
    for name in dict.fromkeys(t for teeth in PROVES.values() for t in teeth.values()):
        try:
            globals()[name]()
            print(f"  ok    {name}")
        except Exception as e:  # noqa: BLE001 — the reason is the record
            failed += 1
            print(f"  FAIL  {name}\n        {type(e).__name__}: {str(e)[:400]}")
    print(f"{'RED' if failed else 'GREEN'} — {len(PROVES['7ce64198f7b4']) - failed}/{len(PROVES['7ce64198f7b4'])} teeth")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
