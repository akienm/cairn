"""Proof for ticket 9f219f88d5a2: rehearsal's readers live in standing.py and reach no bus.

Measured 2026-12-01: build_inspector's fire_path_unreachable redded inspector.py, whose import
closure reached socket through commons_client (commons_client/client.py:122 imports
bus_client.reach, 9d198e641). rehearsal.py held its readers beside the writer that imports commons_client (rehearsal.py:777, 1b8d2f997).

1. the_rehearsal_standing_reaches_no_bus: standing.py's import closure holds no commons_client, bus_client or network module;
2. rehearsal_re_exports_every_reader: rehearsal.py re-exports the root-free readers as the same object;
3. the_closure_check_bites: the closure check bites: over a fixture graph where a reader imports a commons_client module, it names that module;
4. a_rebound_commons_points_the_reads: with rehearsal.commons rebound, records_for reads that root;

The closure teeth walk this component's own modules in the house tree's import graph
(cairn.tools.import_sieve.sieve, a tool); the bite tooth walks a dict fixture graph, no files.

Run bare:  PYTHONPATH=. python3 cairn/machines/rehearsal/proofs/test_rehearsal_standing_reaches_no_bus.py
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {
    "9f219f88d5a2": {
        "1": "the_rehearsal_standing_reaches_no_bus",
        "2": "rehearsal_re_exports_every_reader",
        "3": "the_closure_check_bites",
        "4": "a_rebound_commons_points_the_reads",
    },
}

FAILURES: list[str] = []

# What a reader may not reach: the commons client and the bus client, by module, and the network
# itself, for a module that would dial without either.
_MESH = ("cairn.devices.codemother.tools.commons_client", "cairn.tools.bus_client",
         "socket", "http.client", "urllib.request", "requests", "httpx", "aiohttp")


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail:
        print(f"        {detail[:600]}")
    if not ok:
        FAILURES.append(name)


def tooth(name: str, fn) -> None:
    try:
        ok, detail = fn()
        check(name, ok, detail)
    except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
        check(name, False, f"{type(exc).__name__}: {exc}")


def _hits(name: str) -> bool:
    return any(name == m or name.startswith(m + ".") for m in _MESH)


def _reached(graph: dict, start: str) -> list[str]:
    """Every route from ``start`` that ends in a file importing a mesh module, or in a mesh
    module's own file; [] when the closure is clean."""
    from cairn.tools.import_sieve import sieve
    trail = sieve.reaches(graph, start)
    trail[start] = [start]
    bad = []
    for path, route in sorted(trail.items()):
        mod = sieve.module_name(path) or ""
        own = [i for i in graph.get(path, ()) if _hits(i)]
        if _hits(mod) or own:
            bad.append(" -> ".join(route) + (f" imports {sorted(own)}" if own else ""))
    return bad


_GRAPH: dict = {}


def _graph() -> dict:
    if not _GRAPH:
        from cairn.tools.import_sieve import sieve
        _GRAPH.update(sieve.import_graph(str(REPO)))
    return _GRAPH


def _closure_clean(start: str):
    bad = _reached(_graph(), start)
    return not bad, "; ".join(bad[:3]) or f"{start}: closure clean"


def _bites():
    fx = {"fx/reader.py": {"fx.writer"},
          "fx/writer.py": {"cairn.devices.codemother.tools.commons_client.client"},
          "cairn/devices/codemother/tools/commons_client/client.py": {"cairn.tools.bus_client.remote"},
          "cairn/tools/bus_client/remote.py": {"socket"}}
    bad = _reached(fx, "fx/reader.py")
    return (any("commons_client/client.py" in b for b in bad) and _reached({"fx/reader.py": set()}, "fx/reader.py") == [],
            "; ".join(bad))


def _same(writer: str, reader: str, names):
    import importlib
    w, r = importlib.import_module(writer), importlib.import_module(reader)
    diff = [n for n in names if getattr(w, n, None) is not getattr(r, n)]
    return not diff, f"not re-exported as the same object: {diff}" if diff else f"{len(names)} names"


def _rebound():
    import tempfile
    from cairn.machines.rehearsal import rehearsal
    with tempfile.TemporaryDirectory() as tmp:
        saved = rehearsal.commons
        seen = []
        rehearsal.commons = lambda r=None: (seen.append(r), Path(tmp))[1]
        try:
            got = rehearsal.records_dir()
        finally:
            rehearsal.commons = saved
        return bool(seen) and str(got).startswith(tmp), f"records_dir -> {got}"


def main() -> int:
    k = PROVES["9f219f88d5a2"]
    tooth(k["1"], lambda: _closure_clean("cairn/machines/rehearsal/standing.py"))
    tooth(k["2"], lambda: _same("cairn.machines.rehearsal.rehearsal", "cairn.machines.rehearsal.standing", ["commons", "_sha", "design_sha", "_collision_n"]))
    tooth(k["3"], lambda: _bites())
    tooth(k["4"], lambda: _rebound())
    print(f"{len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
