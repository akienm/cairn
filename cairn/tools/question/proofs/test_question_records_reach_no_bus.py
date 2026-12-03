"""Proof for ticket af66095efcff: question's readers live in records.py and reach no bus.

Measured 2026-12-01: build_inspector's fire_path_unreachable redded inspector.py, whose import
closure reached socket through commons_client (commons_client/client.py:122 imports
bus_client.reach, 9d198e641). question.py held its readers beside the writers that import commons_client, and _fold imported base.cross.

1. the_question_records_reach_no_bus: records.py's import closure holds no commons_client, bus_client or network module;
2. question_re_exports_every_reader: question.py re-exports every reader as the same object;
3. the_closure_check_bites: the closure check bites: over a fixture graph where a reader imports a commons_client module, it names that module;
4. fold_spells_the_forward_slash: _fold folds a backslash path to forward slashes and returns a non-string unchanged;

The closure teeth walk this component's own modules in the house tree's import graph
(cairn.tools.import_sieve.sieve, a tool); the bite tooth walks a dict fixture graph, no files.

Run bare:  PYTHONPATH=. python3 cairn/tools/question/proofs/test_question_records_reach_no_bus.py
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {
    "af66095efcff": {
        "1": "the_question_records_reach_no_bus",
        "2": "question_re_exports_every_reader",
        "3": "the_closure_check_bites",
        "4": "fold_spells_the_forward_slash",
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


def _fold_holds():
    from cairn.tools.question.question import _fold
    a = _fold("C:\\Users\\akien\\x.json")
    return a == "C:/Users/akien/x.json" and _fold(None) is None and _fold(3) == 3, repr(a)


def main() -> int:
    k = PROVES["af66095efcff"]
    tooth(k["1"], lambda: _closure_clean("cairn/tools/question/records.py"))
    tooth(k["2"], lambda: _same("cairn.tools.question.question", "cairn.tools.question.records", ["QUESTIONS_DIR", "PREFIX", "_dir", "_ticket_file", "links_of", "spawned_of", "_berth_of", "_fold", "_all", "open_for", "for_ticket", "list_open"]))
    tooth(k["3"], lambda: _bites())
    tooth(k["4"], lambda: _fold_holds())
    print(f"{len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
