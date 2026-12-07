"""Proof that a site outside the census root (bin/, skills/, press_office/) is shaken: the retired
spelling, file lane and resting-debt sieves each red it on build_inspector's row, never on a row no
inspection reads.

Ticket b862f6ca7be4. Measured 2026-12-07: bin/ and skills/<x>/ carry charters, so ``_components``
lists them, and a_file_lane_is_never_asked_over_the_bus homed a site there and went silent;
a_retired_spelling_stays_retired read only census rows. The proofs those sieves retired read
bin/, skills/ and press_office/ (outline_check 740a76eb89dc, learning_block e9150486582e).

Hermetic: one scratch repo, committed so the inspection's repo_truth reads it and no_iou_stands' git grep reads it; never the live tree.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_site_outside_the_census_root_is_shaken.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROVES = {"b862f6ca7be4": {"1": "test_a_retired_spelling_outside_cairn_reds_on_build_inspector",
                         "2": "test_a_lane_ask_outside_cairn_reds_on_build_inspector",
                         "3": "test_an_iou_outside_cairn_reds_on_build_inspector",
                         "4": "test_a_site_inside_a_component_stays_on_its_row"}}

PROOF_TIMEOUT_S = 900

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

HOME = "devices/codemother/machines/build_inspector"
RETIRED, LANE, DEBT = ("a_retired_spelling_stays_retired", "a_file_lane_is_never_asked_over_the_bus",
                       "no_iou_stands")
OUTSIDE = ["bin/planted", "skills/door/planted.py", "skills/bare/planted.py", "press_office/planted.py"]
INSIDE = "tools/inside/planted.py"
_FOUND: dict[str, dict[str, list[str]]] = {}


def _component(root: Path, rel: str) -> None:
    d = root / rel
    (d / "proofs").mkdir(parents=True)
    charter = {"component": Path(rel).name, "runtime_role": Path(rel).parts[-2].rstrip("s"),
               "gated_by": ["CC"], "how_it_learns": "fixture component, does not learn",
               "public_interface": [],
               "claim_provenance": {"role": "cc-read", "what": "cc-read", "why": "cc-read"}}
    (d / "intention+why.json").write_text(json.dumps(charter))
    (d / "code.py").write_text("def helper():\n    return 1\n")
    (d / "proofs" / "test_x.py").write_text("assert True\n")


def _body() -> str:
    """Line 1 a retired spelling, line 2 a file-lane ask, line 3 a resting debt: each read from
    its sieve's own seed or word, never spelled here."""
    from cairn.devices.codemother.machines.build_inspector.inspector import sieve_seeds
    seeds = sieve_seeds()
    spelled = next(r for r in seeds[RETIRED]["dials"]["retired"] if "" in r["suffixes"]
                   and ".py" in r["suffixes"] and not r.get("with") and not r.get("within_part"))
    ask = seeds[LANE]["dials"]["lanes"][0]["example"]
    return f"{spelled['example']}\n{ask}\n# {'I' + 'OU'}: a planted debt\n"


def _found() -> dict[str, dict[str, list[str]]]:
    """Plant once, inspect build_inspector, inside and bystander once each: {row: {sieve: [about]}}."""
    if _FOUND:
        return _FOUND
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    from cairn.tools.scratch.scratch import scratch_dir
    repo = scratch_dir("outside-census-")
    root = repo / "cairn"
    for rel in (HOME, "tools/inside", "tools/bystander"):
        _component(root, rel)
    body = _body()
    (root / INSIDE).write_text(body)
    for rel in OUTSIDE:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(body)
    for d in ("bin", "skills/door"):
        (repo / d / "intention+why.json").write_text(json.dumps({"component": Path(d).name}))
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=fixture", "-c", "user.email=fixture@invalid",
                    "-c", "core.hooksPath=/dev/null", "commit", "-q", "--no-verify", "-m", "fixture"], check=True)
    for comp in ("build_inspector", "inside", "bystander"):
        r = inspect(root=root, component=comp)
        _FOUND[comp] = {m: [f["about"] for f in r["findings"] if f["method"] == m]
                        for m in (RETIRED, LANE, DEBT)}
    return _FOUND


def _sites(abouts: list[str], line: int, prefix: str = "") -> list[str]:
    return sorted(t for a in abouts for t in a.split() if t.endswith(f":{line}") and "/" in t
                  and (not prefix or t.startswith(prefix)))


def test_a_retired_spelling_outside_cairn_reds_on_build_inspector():
    got = _sites(_found()["build_inspector"][RETIRED], 1)
    assert got == sorted(f"{s}:1" for s in OUTSIDE), (
        f"a retired spelling in bin/, skills/ (charter or none) and press_office/ reds on "
        f"build_inspector's row: {got}")


def test_a_lane_ask_outside_cairn_reds_on_build_inspector():
    got = _sites(_found()["build_inspector"][LANE], 2)
    assert got == sorted(f"{s}:2" for s in OUTSIDE), (
        f"a file-lane ask in bin/, skills/ (charter or none) and press_office/ reds on "
        f"build_inspector's row: {got}")


def test_an_iou_outside_cairn_reds_on_build_inspector():
    got = _sites(_found()["build_inspector"][DEBT], 3)
    assert got == sorted(f"{s}:3" for s in OUTSIDE), (
        f"a resting debt in bin/, skills/ (charter or none) and press_office/ reds on "
        f"build_inspector's row: {got}")


def test_a_site_inside_a_component_stays_on_its_row():
    f = _found()
    inside = {m: _sites(v, n) for (m, v), n in zip(f["inside"].items(), (1, 2, 3))}
    assert inside == {RETIRED: [f"tools/inside/planted.py:1"],
                      LANE: [f"cairn/{INSIDE}:2"], DEBT: [f"cairn/{INSIDE}:3"]}, (
        f"the site inside a component reds on that row, once per sieve: {inside}")
    assert all(not v for v in f["bystander"].values()), f"a site landed on a bystander: {f['bystander']}"
    leaked = [a for v in f["build_inspector"].values() for a in v if "inside/planted" in a]
    assert not leaked, f"a site inside a component also landed on build_inspector: {leaked}"


def main() -> int:
    failed = 0
    teeth = PROVES["b862f6ca7be4"]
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
