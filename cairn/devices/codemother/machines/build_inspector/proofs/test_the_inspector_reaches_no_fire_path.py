"""Proof for ticket e9ccd629cead: build_inspector's verdict path reaches no bus.

Measured 2026-12-01: build_inspector's fire_path_unreachable redded inspector.py, whose import
closure reached socket through commons_client (commons_client/client.py:122 imports
bus_client.reach, 9d198e641). inspector.py read question, rehearsal, chain and ticket_log state through modules that held commons_client writers.

1. fire_path_unreachable_reads_empty: fire_path_unreachable over the house tree returns [];
2. the_inspector_reads_chain_reader: every chain import in inspector.py names cairn.tools.chain.reader;
3. the_closure_check_bites: the closure check bites: over a fixture graph where a reader imports a commons_client module, it names that module;

The closure teeth walk this component's own modules in the house tree's import graph
(cairn.tools.import_sieve.sieve, a tool); the bite tooth walks a dict fixture graph, no files.

Run bare:  PYTHONPATH=. python3 cairn/devices/codemother/machines/build_inspector/proofs/test_the_inspector_reaches_no_fire_path.py
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {
    "e9ccd629cead": {
        "1": "fire_path_unreachable_reads_empty",
        "2": "the_inspector_reads_chain_reader",
        "3": "the_closure_check_bites",
    },
}

# What the teeth read as files through the import graph, not by import: the seal's fingerprint
# covers them, so an edit to the inspector or to a reader it relies on re-runs this proof
# (ticket 76a5e369f7b6) instead of leaving a green that measured the code before the edit.
SCANS = ["cairn/devices/codemother/machines/build_inspector/inspector.py",
         "cairn/tools/question/records.py",
         "cairn/machines/rehearsal/standing.py",
         "cairn/tools/chain/reader.py",
         "cairn/tools/base/ticket_file.py",
         "cairn/tools/proof_coverage/proof_coverage.py",
         "cairn/machines/skill_block/skill_block.py"]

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


def _sieve_empty():
    from cairn.devices.codemother.machines.build_inspector import inspector
    found = inspector.fire_path_unreachable({"component": "build_inspector"}, Path(inspector.__file__).parent)
    return found == [], "; ".join(str(f.get("actual") or f.get("detail") or f)[:200] for f in found[:3])


def _reads_reader():
    src = (REPO / "cairn/devices/codemother/machines/build_inspector/inspector.py").read_text(encoding="utf-8")
    bad = src.count("from cairn.tools.chain.chain import") + src.count("from cairn.tools.chain import chain")
    good = src.count("from cairn.tools.chain.reader import") + src.count("from cairn.tools.chain import reader")
    return good >= 2 and bad == 0, f"reader imports {good}, chain.chain imports {bad}"


def main() -> int:
    k = PROVES["e9ccd629cead"]
    tooth(k["1"], lambda: _sieve_empty())
    tooth(k["2"], lambda: _reads_reader())
    tooth(k["3"], lambda: _bites())
    print(f"{len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
