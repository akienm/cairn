"""Proof for ticket 0cfcf634b484: chain's readers live in reader.py and reach no bus.

Measured 2026-12-01: build_inspector's fire_path_unreachable redded inspector.py, whose import
closure reached socket through commons_client (commons_client/client.py:122 imports
bus_client.reach, 9d198e641). chain.py held every chain reader beside carry_berth, which imports commons_client (7d1acb0d4).

1. the_chain_reader_reaches_no_bus: reader.py's import closure holds no commons_client, bus_client or network module;
2. chain_re_exports_every_reader: chain.py re-exports every reader as the same object;
3. the_closure_check_bites: the closure check bites: over a fixture graph where a reader imports a commons_client module, it names that module;
4. a_knob_rebound_on_chain_reaches_the_reader: BERTHS_ROOT and _commons_mirror rebound on chain are what reader.py sees;
5. verdict_contract_reaches_no_bus: verdict_contract.py's import closure holds no commons_client module;

The closure teeth walk this component's own modules in the house tree's import graph
(cairn.tools.import_sieve.sieve, a tool); the bite tooth walks a dict fixture graph, no files.

Run bare:  PYTHONPATH=. python3 cairn/tools/chain/proofs/test_chain_reader_reaches_no_bus.py
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {
    "0cfcf634b484": {
        "1": "the_chain_reader_reaches_no_bus",
        "2": "chain_re_exports_every_reader",
        "3": "the_closure_check_bites",
        "4": "a_knob_rebound_on_chain_reaches_the_reader",
        "5": "verdict_contract_reaches_no_bus",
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


def _chain_same():
    import re
    src = (REPO / "cairn/tools/chain/reader.py").read_text(encoding="utf-8")
    # every top-level def, class and constant reader.py holds: a caller of chain may import any of
    # them (test_chart_notes.py imports ChartNoteRefused), so a reader-only count misses a lost class
    names = sorted((set(re.findall(r"^def ([a-zA-Z]\w*)\(", src, re.M))
                    | set(re.findall(r"^class ([a-zA-Z]\w*)\b", src, re.M))
                    | set(re.findall(r"^([A-Z][A-Z0-9_]*)\s*[:=]", src, re.M))) - {"carry_berth"})
    return _same("cairn.tools.chain.chain", "cairn.tools.chain.reader", names)


def _knobs():
    from cairn.tools.chain import chain, reader
    saved_root, saved_mirror = chain.BERTHS_ROOT, chain._commons_mirror
    try:
        chain.BERTHS_ROOT = "/fixture/berths"
        chain._commons_mirror = lambda: "/fixture/mirror"
        ok = (reader.BERTHS_ROOT == "/fixture/berths" and reader._commons_mirror() == "/fixture/mirror"
              and reader._mirror_for("/fixture/berths") == "/fixture/mirror")
    finally:
        chain.BERTHS_ROOT, chain._commons_mirror = saved_root, saved_mirror
    return ok and reader.BERTHS_ROOT == saved_root, f"reader.BERTHS_ROOT={reader.BERTHS_ROOT}"


def main() -> int:
    k = PROVES["0cfcf634b484"]
    tooth(k["1"], lambda: _closure_clean("cairn/tools/chain/reader.py"))
    tooth(k["2"], lambda: _chain_same())
    tooth(k["3"], lambda: _bites())
    tooth(k["4"], lambda: _knobs())
    tooth(k["5"], lambda: _closure_clean("cairn/tools/chain/verdict_contract.py"))
    print(f"{len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
