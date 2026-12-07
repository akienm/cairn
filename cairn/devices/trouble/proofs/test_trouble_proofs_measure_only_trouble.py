#!/usr/bin/env python3
"""Proof that trouble's proofs measure only trouble (ticket edf5835d2e95, RULE 1).

Until this ticket trouble's proofs imported the cairn device's log sweep, the cairn pane, the
cairn pane's probe and web_server's listener. Those teeth berth beside their owners now; what
trouble owes the end-to-end lane is measured here: a raise, poked, folded into the store, and
read back through the tool trouble publishes, inside the 1s budget ticket 9579a6f9cec6 names.

Teeth:
  (1) the inspector reds an import from trouble into cairn/devices/cairn, asked over a fixture; live,
      encapsulation_holds holds it at every inspection, and no tooth here asks the whole repo (a5c4e38ffef7);
  (2) the edited files name none of the forbidden modules;
  (3) a raise poked into trouble's shim is in the published store's live read, OPEN, count 1,
      inside 1s of the raise;
  (4) a second raise of one identity folds into that same row, count 2.

    bin/cairn test cairn/devices/trouble/proofs/test_trouble_proofs_measure_only_trouble.py
"""
from __future__ import annotations

import re
import sys
import tempfile
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"503292d62269": {"1": "test_the_sieve_names_a_planted_breach", "2": "test_the_sieve_names_a_planted_breach"}, "edf5835d2e95": {"1": "test_the_sieve_names_a_planted_breach", "2": "test_the_edited_proofs_name_no_other_device", "3": "test_a_raise_reaches_the_published_store_inside_the_budget", "4": "test_a_second_raise_folds_into_the_same_row"}, "a5c4e38ffef7": {"1": "test_no_tooth_here_asks_the_whole_repo"}}

COMP = "cairn/devices/trouble"
FORBID = {'cairn/devices/trouble/proofs/test_location_is_liveness.py': ['cairn.devices.cairn', 'cairn.devices.web_server'], 'cairn/devices/trouble/proofs/test_trouble_never_rides_the_bus.py': ['cairn.devices.cairn', 'cairn.devices.web_server']}

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def test_the_sieve_names_a_planted_breach() -> None:
    """Not blind (ticket 503292d62269): over a scratch tree holding one planted import from
    this component into cairn/devices/cairn, the sieve names exactly that row. Until this ticket the live tooth
    proved the sieve could see by requiring a breach somewhere else in the live tree, so it
    went red the day the tree came clean (measured 2026-11-16: 0 breaches at 07:45)."""
    from cairn.tools.inspect_wire.inspect_wire import ask
    from cairn.tools.scratch.scratch import scratch_dir
    root = Path(scratch_dir("testing-503292d62269-planted-breach-"))
    tgt = "cairn/devices/cairn"
    for comp in (COMP, tgt):
        parts = comp.split("/")
        for i in range(1, len(parts) + 1):
            d = root.joinpath(*parts[:i])
            d.mkdir(exist_ok=True)
            (d / "__init__.py").touch()
        (root / comp / "intention+why.json").write_text("{}\n", encoding="utf-8")
    (root / COMP / "planted.py").write_text("from cairn.devices.cairn import x\n", encoding="utf-8")
    found = [(b["file"], b["line"], b["source"], b["target"])
             for b in ask('encapsulation_breaches', str(root))]
    want = [(COMP + "/planted.py", 1, COMP, tgt)]
    check("test_the_sieve_names_a_planted_breach", found == want, f"found {found!r}")


def test_the_edited_proofs_name_no_other_device() -> None:
    named = {}
    for f, bad in FORBID.items():
        text = (_REPO / f).read_text(encoding="utf-8")
        hits = sorted({m for m in re.findall(r"cairn\.devices(?:\.[A-Za-z_0-9]+)+", text)
                       if m.startswith(tuple(bad))})
        if hits:
            named[f] = hits
    check("test_the_edited_proofs_name_no_other_device", not named, "; ".join(f"{f}: {h}" for f, h in named.items()))


def _raised(roots, times: int) -> tuple[list[dict], float, list[str]]:
    """Raise one identity `times` times through a raiser whose notifier is trouble's shim,
    then read the store back through the tool trouble publishes. Returns the live rows, the
    seconds from the first raise to the read, and each raise's poke outcome."""
    from cairn.devices.trouble.shim import TroubleShim
    from cairn.devices.trouble.tools.store import store
    from cairn.tools.base.diagnostic import DiagnosticBase

    class _Raiser(DiagnosticBase):
        @property
        def diagnostic_device(self) -> str:
            return "a_fixture_component"

    shim = TroubleShim(roots=roots)
    raiser = _Raiser()
    raiser.set_diagnostic_roots(roots)
    raiser.set_trouble_notifier(shim.receive_raise)
    started = time.monotonic()
    pokes = [raiser.raise_trouble("a-fixture-trouble-for-the-store",
                                  why="trouble must hold a raise nobody put in the store by hand")["poke"]
             for _ in range(times)]
    rows = store.live(roots)
    return rows, time.monotonic() - started, pokes


def test_a_raise_reaches_the_published_store_inside_the_budget() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        roots = {k: Path(tmp) for k in ("repo", "commons", "instance")}
        rows, elapsed, pokes = _raised(roots, 1)
        mine = [r for r in rows if r.get("id") == "a-fixture-trouble-for-the-store"]
        # The poke must be what delivered it: without it this tooth measures the beat.
        ok = (pokes == ["sent"] and len(rows) == 1 and len(mine) == 1
              and mine[0].get("standing") == "OPEN" and mine[0].get("count") == 1 and elapsed < 1.0)
        check("test_a_raise_reaches_the_published_store_inside_the_budget", ok,
              f"pokes={pokes} rows={rows} elapsed={elapsed:.3f}s")


def test_a_second_raise_folds_into_the_same_row() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        roots = {k: Path(tmp) for k in ("repo", "commons", "instance")}
        rows, _, pokes = _raised(roots, 2)
        ok = (pokes == ["sent", "sent"] and len(rows) == 1
              and rows[0].get("id") == "a-fixture-trouble-for-the-store" and rows[0].get("count") == 2)
        check("test_a_second_raise_folds_into_the_same_row", ok, f"pokes={pokes} rows={rows}")


def test_no_tooth_here_asks_the_whole_repo() -> None:
    """Ticket a5c4e38ffef7: a proof reads only its own component (RULE 1). encapsulation_breaches
    sees a breach only from a repo root (measured 2026-12-07: a planted trouble-to-other import
    reads 1 from the repo root, 0 from cairn/devices/trouble and 0 from its proofs/), so it
    cannot be narrowed to trouble; the live rule is build_inspector's encapsulation_holds,
    held at every component's inspection, and test_the_sieve_names_a_planted_breach asks it over a fixture. This
    tooth reds the whole-repo ask coming back: the retired tooth standing, a chdir, or an ask
    of encapsulation_breaches over anything but the fixture root."""
    import ast
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    fns = {f.name for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
    bad = [f"{GONE_NAME} stands"] if GONE_NAME in fns else []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == "chdir":
            bad.append(f"line {node.lineno}: chdir")
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "ask"
                and node.args and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == "encapsulation_breaches"
                and ast.unparse(node.args[1:]) != "str(root)"):
            bad.append(f"line {node.lineno}: asks over {ast.unparse(node.args[1:])}")
    check("test_no_tooth_here_asks_the_whole_repo", not bad, "; ".join(bad))


GONE_NAME = "test_no_trouble_proof_reaches_another_device"


TEETH = (test_no_tooth_here_asks_the_whole_repo, test_the_sieve_names_a_planted_breach, test_the_edited_proofs_name_no_other_device,
         test_a_raise_reaches_the_published_store_inside_the_budget, test_a_second_raise_folds_into_the_same_row)


def main() -> int:
    for tooth in TEETH:
        try:
            tooth()
        except Exception as exc:  # noqa: BLE001 — a tooth that cannot run is a red, loudly
            check(tooth.__name__, False, f"raised {type(exc).__name__}: {exc}")
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
