"""Proof: a published tool's directory reads as published to the RULE 1 sieve (ticket 50bce6a91e93).

RULE 1's path check (outline 17.13.1) admits a reach into another device when it lands on a tool
that device publishes: cairn/devices/<y>/tools/<t>/, its charter saying published_by_device.
_published_tool read only FILE targets (six path parts or more), so an import whose target is
the tool's own directory (a namespace package with no __init__.py, which import_sieve records
once ticket df63e87ecca8 lands) would read as a breach. Measured 2026-12-25: with df63's draft
in place, 'from cairn.devices.system_rackmount.tools import presence' read into_device though
presence is published.

At HEAD no import target is a directory, so a tooth through encapsulation_breaches cannot red;
the teeth ask _published_tool itself, which lives in this proof's own component.

  1. _published_tool('cairn/devices/d/tools/client', root) is True when that charter says
     published_by_device true;
  2. the same directory is False when its charter does not say so, and the 4-part
     'cairn/devices/d/tools' is False.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_published_tools_directory_is_published.py
"""
import json
import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402  the fixture door

PROVES = {
    "50bce6a91e93": {"1": "a_published_tools_directory_reads_published",
                     "2": "an_unpublished_directory_and_the_tools_folder_read_unpublished"},
}

PASS = 0
FAIL = 0
_TMP: list[str] = []


def _published_tool(target: str, root: str) -> bool:
    # Resolved at call time, so a hollow revert reds the tooth instead of killing the proof.
    import importlib
    mod = importlib.import_module("cairn.devices.codemother.machines.build_inspector.inspector")
    return mod._published_tool(target, root)


def _repo() -> str:
    root = str(scratch_dir("encapsulation_fixture_published_dir_"))
    _TMP.append(root)
    for rel, doc in {"cairn/devices/d/intention+why.json": {"what": "d", "why": "d"},
                     "cairn/devices/d/tools/client/intention+why.json":
                         {"what": "c", "why": "c", "published_by_device": True},
                     "cairn/devices/d/tools/hidden/intention+why.json": {"what": "h", "why": "h"}}.items():
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc))
    (Path(root) / "cairn/devices/d/tools/client/client.py").write_text("X = 1\n")
    return root


def a_published_tools_directory_reads_published():
    root = _repo()
    assert _published_tool("cairn/devices/d/tools/client/client.py", root) is True, \
        "the file target no longer reads published"
    assert _published_tool("cairn/devices/d/tools/client", root) is True, \
        "a published tool's directory target reads unpublished"


def an_unpublished_directory_and_the_tools_folder_read_unpublished():
    root = _repo()
    assert _published_tool("cairn/devices/d/tools/hidden", root) is False
    assert _published_tool("cairn/devices/d/tools", root) is False
    assert _published_tool("cairn/devices/d/tools/nothere", root) is False


def _tooth(fn):
    global PASS, FAIL
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 — a proof reports, never hides
        FAIL += 1
        print(f"  RED   {fn.__name__}: {type(exc).__name__}: {exc}")
    else:
        PASS += 1
        print(f"  green {fn.__name__}")


TEETH = [a_published_tools_directory_reads_published,
         an_unpublished_directory_and_the_tools_folder_read_unpublished]

if __name__ == "__main__":
    try:
        for fn in TEETH:
            _tooth(fn)
    finally:
        for d in _TMP:
            shutil.rmtree(d, ignore_errors=True)
    print(f"{PASS} passed, {FAIL} failed out of {PASS + FAIL}")
    sys.exit(1 if FAIL else 0)
