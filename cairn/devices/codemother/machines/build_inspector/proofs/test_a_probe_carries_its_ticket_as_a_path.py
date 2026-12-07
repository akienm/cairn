"""Proof that build_inspector holds the probe carry, one component at a time: a probe that carries
a ticket carries the path owning_ticket resolved, never a bare id.

Ticket 768f4c460f4a. Base's test_probe_carry held this by walking every probe in the repo (census
2026-12-06: it read 107 files outside base); the sieve ``a_probe_carries_its_ticket_as_a_path``
holds it per component, each bare id landing on the row that holds the probe.

Hermetic: every tooth reads a fixture tree under scratch, never the live tree.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_probe_carries_its_ticket_as_a_path.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROVES = {"768f4c460f4a": {"1": "test_a_bare_id_reds_the_component_that_carries_it",
                        "2": "test_a_probe_the_scan_cannot_read_reds",
                        "3": "test_a_probe_outside_the_census_lands_on_build_inspector"}}

PROOF_TIMEOUT_S = 600

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

CARRY = "a_probe_carries_its_ticket_as_a_path"
HOME = "devices/codemother/machines/build_inspector"
BARE = "0123abcd4567"


def _probe(ticket_line: str, bind: str = "", carry: bool = True) -> str:
    """A probe module's text: an optional binding, a carrier returning the ticket, the carry."""
    return (f"{bind}\n\ndef _carrier(ctx):\n    return {{{ticket_line}}}\n\n\n"
            + ("PROBE = dict(carry=_carrier)\n" if carry else "PROBE = dict(c=_carrier)\n"))


def _component(root: Path, rel: str) -> Path:
    """The smallest thing the census calls a component: a dir with a charter, code and a proof."""
    d = root / rel
    (d / "proofs").mkdir(parents=True)
    (d / "probes").mkdir()
    rung = Path(rel).parts[-2].rstrip("s")
    charter = {"component": Path(rel).name, "runtime_role": rung, "gated_by": ["CC"],
               "how_it_learns": "fixture component, does not learn", "public_interface": [],
               "claim_provenance": {"role": "cc-read", "what": "cc-read", "why": "cc-read"}}
    (d / "intention+why.json").write_text(json.dumps(charter))
    (d / "code.py").write_text("def helper():\n    return 1\n")
    (d / "proofs" / "test_x.py").write_text("assert True\n")
    return d


def _found(root: Path, component: str) -> list[str]:
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    r = inspect(root=root, component=component)
    assert CARRY in r["sieves_run"], f"{CARRY} did not run against {component}: {r['sieves_run']}"
    return [f["about"] for f in r["findings"] if f["method"] == CARRY]


def _tree(tag: str) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir(f"probe-carry-{tag}-") / "cairn"


def test_a_bare_id_reds_the_component_that_carries_it():
    root = _tree("bare")
    d = _component(root, "tools/carrier")
    p = d / "probes"
    (p / "literal.py").write_text(_probe(f'"ticket": "{BARE}"'))
    (p / "unbound.py").write_text(_probe('"ticket": _TICKET', f'_TICKET = "{BARE}"'))
    (p / "resolved.py").write_text(_probe('"ticket": _TICKET',
                                          f'from cairn.tools.base.probe import owning_ticket\n'
                                          f'_TICKET = owning_ticket("{BARE}")'))
    (p / "path.py").write_text(_probe('"ticket": "tick' + f'ets/{BARE}-x.json"'))
    (p / "uncarried.py").write_text(_probe(f'"ticket": "{BARE}"', carry=False))
    (p / "_private.py").write_text(_probe(f'"ticket": "{BARE}"'))
    _component(root, "tools/bystander")
    got = sorted(_found(root, "carrier"))
    want = [f"cairn/tools/carrier/probes/literal.py:4 carries {BARE} as a bare id (literal)",
            "cairn/tools/carrier/probes/unbound.py:4 carries _TICKET as a bare id (unbound)"]
    named = [w for w in want if any(g.startswith(w) for g in got)]
    assert named == want and len(got) == 2, f"two bare ids, two findings, each naming its site: {got}"
    assert _found(root, "bystander") == [], "a bare id landed on a row that does not hold it"


def test_a_probe_the_scan_cannot_read_reds():
    """Inside a component the census itself refuses an unreadable .py (measured 2026-12-07: the
    inspection raises UnicodeDecodeError from _census_of), so the sieve's own read only meets one
    outside the census root, under skills/ or bin/, and there it reds on build_inspector's row."""
    root = _tree("unread")
    _component(root, HOME)
    d = root.parent / "skills" / "door" / "probes"
    d.mkdir(parents=True)
    (d / "garbled.py").write_bytes(b"carry=\xff\xfe\n")
    got = _found(root, "build_inspector")
    assert len(got) == 1 and got[0].startswith("skills/door/probes/garbled.py:0 carries "
                                               "UnicodeDecodeError as a bare id (unreadable)"), (
        f"a probe the scan cannot read reds, never passes: {got}")


OUTSIDE = ("bin", "skills/door", "skills/bare", "press_office")   # every site test_probe_carry read
CHARTERED = ("bin", "skills/door")


def test_a_probe_outside_the_census_lands_on_build_inspector():
    """A bare id planted at every site outside cairn/ the retired tooth read (bin/, a skill with a
    charter, a bare skill, press_office/) reds on build_inspector's row. The control: a probe beside
    each one carrying a resolved path reds nowhere, and the bystander row stays empty."""
    root = _tree("outside")
    _component(root, HOME)
    _component(root, "tools/bystander")
    for where in OUTSIDE:
        d = root.parent / where
        (d / "probes").mkdir(parents=True)
        if where in CHARTERED:
            (d / "intention+why.json").write_text(json.dumps({"component": Path(where).name}))
        (d / "probes" / "watch.py").write_text(_probe(f'"ticket": "{BARE}"'))
        (d / "probes" / "control.py").write_text(_probe('"ticket": "tick' + f'ets/{BARE}-x.json"'))
    got = sorted(_found(root, "build_inspector"))
    want = sorted(f"{w}/probes/watch.py:4 carries" for w in OUTSIDE)
    named = [w for w in want if any(g.startswith(w) for g in got)]
    assert named == want and len(got) == len(OUTSIDE), (
        f"a bare id in bin/, skills/ (charter or none) and press_office/ lands on build_inspector's "
        f"row, the path-carrying control nowhere: {got}")
    assert _found(root, "bystander") == [], "a probe outside every component landed on another row"


def main() -> int:
    failed = 0
    teeth = PROVES["768f4c460f4a"]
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
