"""Proof: an import of a namespace package (an in-tree directory with no __init__.py) is a site.

import_sites resolved a dotted name to <path>.py or <path>/__init__.py and dropped anything
else, so `import cairn.devices.tester.reach` (reach/ has no __init__.py) recorded no site at
all, and RULE 1's sieve read it as clean; `from cairn.devices.system_rackmount.tools import
presence` (tools/ and presence/ have none) slipped past the named-users sieve the same way.
Measured 2026-12-25 (ticket df63e87ecca8). A dropped site reads exactly like no import.

  1. `import pkg.ns` and `from pkg import ns`, ns a directory without __init__.py, under a
     package parent and under a namespace parent, each yield a site targeting that directory;
  2. a .py or __init__.py target resolves as before, a name in a package's __init__.py still
     lands on that file, and a stdlib import is still no site.

    bin/cairn test cairn/tools/import_sieve/proofs/test_a_namespace_package_import_is_a_site.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir

PROVES = {
    "df63e87ecca8": {
        "1": "test_a_namespace_package_import_lands_on_its_directory",
        "2": "test_file_targets_and_the_stdlib_are_unchanged",
    },
}


def _tree(files: dict[str, str]) -> str:
    root = str(scratch_dir("encapsulation_fixture_namespace_sites_"))
    for rel, src in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(src)
    return root


def _sites(root: str, file: str) -> list[dict]:
    # Resolved at call time through the package's public face (RULE 1), so a hollow build
    # reds the tooth instead of crashing the proof.
    from cairn.tools.import_sieve import import_sites
    return [s for s in import_sites(root) if s["file"] == file]


# pkg is a package; pkg/ns is not. nsparent is a namespace; nsparent/ns2 is one too.
_FIXTURE = {
    "pkg/__init__.py": "X = 1\n",
    "pkg/ns/m.py": "",
    "nsparent/ns2/m.py": "",
    "a.py": "import pkg.ns\n",
    "b.py": "from pkg import ns\n",
    "c.py": "import nsparent.ns2\n",
    "d.py": "from nsparent import ns2\n",
}


def test_a_namespace_package_import_lands_on_its_directory():
    root = _tree(_FIXTURE)
    for file, module, target, kind in (
            ("a.py", "pkg.ns", os.path.join("pkg", "ns"), "import"),
            ("b.py", "pkg.ns", os.path.join("pkg", "ns"), "from"),
            ("c.py", "nsparent.ns2", os.path.join("nsparent", "ns2"), "import"),
            ("d.py", "nsparent.ns2", os.path.join("nsparent", "ns2"), "from")):
        sites = _sites(root, file)
        assert sites == [{"file": file, "line": 1, "module": module,
                          "target": target, "kind": kind}], (file, sites)


def test_file_targets_and_the_stdlib_are_unchanged():
    root = _tree({**_FIXTURE,
                  "pkg/q.py": "",
                  "e.py": "from pkg import q\n",
                  "f.py": "from pkg import X\n",
                  "g.py": "import pkg.ns.m\n",
                  "h.py": "import os, json\nfrom collections import deque\n"})
    assert [s["target"] for s in _sites(root, "e.py")] == [os.path.join("pkg", "q.py")], \
        _sites(root, "e.py")
    assert [s["target"] for s in _sites(root, "f.py")] == [os.path.join("pkg", "__init__.py")], \
        _sites(root, "f.py")
    assert [s["target"] for s in _sites(root, "g.py")] == [os.path.join("pkg", "ns", "m.py")], \
        _sites(root, "g.py")
    assert _sites(root, "h.py") == [], _sites(root, "h.py")


def _main() -> int:
    checks = [test_a_namespace_package_import_lands_on_its_directory,
              test_file_targets_and_the_stdlib_are_unchanged]
    failed = 0
    for check in checks:
        try:
            check()
            print(f"  PASS  {check.__name__}")
        except Exception as exc:              # noqa: BLE001 — every tooth reports
            failed += 1
            print(f"  RED   {check.__name__}: {type(exc).__name__}: {exc}")
    if failed:
        print(f"red — namespace import sites: {failed} of {len(checks)} teeth")
        return 1
    print(f"green — namespace import sites: {len(checks)} teeth; an import of an in-tree "
          "directory is a site, and file targets are unchanged")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
