"""Proof for ticket 607be82223f4 — the inference proxy keeps nests, not gates: no proof under it
runs its sibling proofs.

Akien's answer to Q#381: "the inference proxy should have nests, i do not believe it needs a gate".
Measured 2026-12-21: one red in the orient tooth of test_inferenceproxy_answers_the_bus.py also
showed as red in test_the_proxy_keeps_its_answers_in_a_tree_and_its_meter_in_the_log.py
(every_other_proof_under_the_device_stays_green) and test_the_proxy_stands_at_its_outline_address.py
(every_other_proof_under_the_device_is_green). Each of those teeth subprocessed every other proof
under the device and redded on any of them, so one sibling's red read as every runner's red: a gate.
Each proof's own seal already measures it.

  1. no proof under cairn/devices/inferenceproxy launches another file it got from a glob over
     proofs/ — by subprocess, runpy, os.system or an os.exec*/spawn* call.

THIS PROOF MEASURES STRUCTURE, AND SAYS WHY. The behaviour meant is "a planted red sibling does not
red another proof". Measured 2026-12-22, it cannot be run in isolation: both runner teeth loop over
the module global DEVICE, and each subject derives its repo root from its own __file__, so a scratch
copy of the proofs dir cannot import them, and planting a sibling in the house dir mutates the
house. The only working harness imports each subject, points its DEVICE at a scratch dir holding
the plant, and runs every tooth in its TEETH: every live-bus tooth, the db-provisioned tooth, and
PROOF_TIMEOUT_S 3600 apiece, for a loop the build deletes. Ruled by the orchestrator 2026-12-22
(option A). The scan reads the mechanism, not a spelling: a launch whose argument is the loop
variable of a proofs/ glob, so a renamed loop or tooth still reds. Before it judges the device the
tooth checks that the scan catches a planted renamed runner, so a blind scan cannot read green.

Reads only files under cairn/devices/inferenceproxy (RULE 1).

    bin/cairn test cairn/devices/inferenceproxy/proofs/test_no_proof_under_the_proxy_runs_its_siblings.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

DEVICE = _REPO / "cairn" / "devices" / "inferenceproxy"

# The scan reads every proof under the device as text, by the same rglob it walks
# (a_proof_declares_what_it_reads_as_text), so a sibling that grows a runner stales this seal.
SCANS = ["cairn/devices/inferenceproxy/**/proofs/test_*.py"]

PROVES = {
    "607be82223f4": {
        "1": "test_no_proof_under_the_proxy_runs_its_siblings",
    },
}

_GLOBS = {"glob", "rglob", "iglob"}
_LAUNCH_MODULES = {"subprocess", "runpy"}
_LAUNCH_OS = {"system", "popen", "execv", "execve", "execvp", "execvpe", "execl", "execlp",
              "spawnv", "spawnve", "spawnl", "spawnlp", "posix_spawn"}


def _globs_proofs(node: ast.AST) -> bool:
    """``node`` holds a glob call whose pattern (or the path it globs) names proofs/."""
    for c in ast.walk(node):
        if isinstance(c, ast.Call):
            f = c.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
            if name in _GLOBS:
                text = ast.unparse(c)
                if "proofs" in text:
                    return True
    return False


def _is_launch(call: ast.Call) -> bool:
    f = call.func
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
        if f.value.id in _LAUNCH_MODULES:
            return True
        if f.value.id == "os" and f.attr in _LAUNCH_OS:
            return True
    return False


def _names(node: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def runners(source: str) -> list[str]:
    """Every launch of a file drawn from a proofs/ glob in ``source``: ``["line N: <call>"]``.
    Covers for-loops and comprehensions whose iterable globs proofs/; a launch counts when its
    arguments reach the loop variable."""
    tree = ast.parse(source)
    found: list[str] = []
    loops: list[tuple[set[str], list[ast.AST]]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.For, ast.AsyncFor)) and _globs_proofs(node.iter):
            loops.append((_names(node.target), node.body))
        elif isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            for gen in node.generators:
                if _globs_proofs(gen.iter):
                    body = [node.elt] if not isinstance(node, ast.DictComp) else [node.key, node.value]
                    loops.append((_names(gen.target), body))
    for targets, body in loops:
        for stmt in body:
            for c in ast.walk(stmt):
                if isinstance(c, ast.Call) and _is_launch(c):
                    reached = set().union(*(_names(a) for a in c.args), *(_names(k.value) for k in c.keywords)) \
                        if (c.args or c.keywords) else set()
                    if reached & targets:
                        found.append(f"line {c.lineno}: {ast.unparse(c)[:120]}")
    return sorted(set(found))


_PLANTED = '''
import runpy, subprocess, sys
def a_renamed_runner(here):
    for q in sorted(here.rglob("proofs/test_*.py")):
        subprocess.run([sys.executable, str(q)])
def another(here):
    return [runpy.run_path(str(s)) for s in here.glob("proofs/*.py")]
def not_a_runner(here):
    for q in here.rglob("proofs/test_*.py"):
        print(q)
    subprocess.run(["true"])
'''


def test_no_proof_under_the_proxy_runs_its_siblings():
    planted = runners(_PLANTED)
    assert len(planted) == 2, f"the scan must catch both planted runners and nothing else: {planted}"
    found = {}
    for p in sorted(DEVICE.rglob("proofs/test_*.py")):
        hits = runners(p.read_text(encoding="utf-8"))
        if hits:
            found[p.relative_to(DEVICE).as_posix()] = hits
    assert not found, f"proofs under the proxy run their siblings (a gate, not a nest; Q#381): {found}"


_TEETH = [test_no_proof_under_the_proxy_runs_its_siblings]

if __name__ == "__main__":
    failed = 0
    for _fn in _TEETH:
        try:
            _fn()
            print(f"PASS {_fn.__name__}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
            failed += 1
            print(f"FAIL {_fn.__name__}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
