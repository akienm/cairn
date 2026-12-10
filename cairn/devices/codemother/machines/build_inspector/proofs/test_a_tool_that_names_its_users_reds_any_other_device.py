"""Proof for ticket 71375fdabc76 — a tool that names its users reds any other device that imports it.

Outline 6.6.3.8 (Akien's answer to Q#279): the system device reads the host in normal operation,
Recovery when the system device is down, the two share the code through tools and machines, "and
only those two devices use them". 6.6.3.8.3: that is a rule about users and nothing enforces it.
17.26.2: such a tool's charter names its two users. Measured 2026-12-09: no charter under cairn/
carried a users list, so nothing could red a third device reaching the shared host code.

The sieve ``only_named_users_import_a_tool`` in build_inspector reads a top-level ``users`` list
in each charter and reds every import of that component from a device the list does not name.
The world is a scratch repo of three devices (a holds the tool and names a and b; c names
nobody), a tool with no users list, and a skill; it never reads or reds the live house.

Named teeth, one per clause; the inspector is resolved at call time, so a hollow revert of
inspector.py reads red tooth by tooth rather than dying at import.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_tool_that_names_its_users_reds_any_other_device.py
"""
import json
import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402  the fixture door; swept at exit


class _Late:
    """The build's names resolve AT CALL TIME (the hollow pattern of test_encapsulation_holds)."""

    def __init__(self, module):
        self._module = module

    def __getattr__(self, name):
        import importlib
        return getattr(importlib.import_module(self._module), name)


_inspector = _Late("cairn.devices.codemother.machines.build_inspector.inspector")

PROVES = {
    "71375fdabc76": {
        "1": "a_device_the_list_does_not_name_reds_naming_file_line_module_and_users",
        "2": "a_named_user_and_a_tool_with_no_list_raise_nothing",
        "3": "a_users_list_that_is_not_well_formed_is_a_finding_and_opens_nothing",
    },
}

SIEVE = "only_named_users_import_a_tool"
CHARTER = "intention" + "+why.json"
TOOL = "cairn/devices/a/tools/h"

PASS = 0
FAIL = 0
_TMP: list[str] = []


def _tooth(name, fn):
    global PASS, FAIL
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 — a proof reports, never hides
        FAIL += 1
        print(f"  RED   {name}: {type(exc).__name__}: {exc}")
    else:
        PASS += 1
        print(f"  green {name}")


def _charter(**extra):
    return json.dumps({"what": "a fixture component", "why": "a fixture component", **extra})


def _world(users=("a", "b"), **more) -> str:
    """Three devices, a tool held by a naming its users, a tool with no list, a skill."""
    files = {
        f"cairn/devices/a/{CHARTER}": _charter(), "cairn/devices/a/a.py": "from cairn.devices.a.tools.h import host\n",
        f"cairn/devices/b/{CHARTER}": _charter(), "cairn/devices/b/b.py": "import json\nfrom cairn.devices.a.tools.h import host\n",
        f"cairn/devices/c/{CHARTER}": _charter(),
        "cairn/devices/c/c.py": "import json\nimport os\nfrom cairn.devices.a.tools.h import host\nfrom cairn.tools.o import o\n",
        f"{TOOL}/{CHARTER}": _charter(published_by_device=True,
                                      **({} if users is None else {"users": users})),
        f"{TOOL}/host.py": "from cairn.devices.a.tools.h import helper\n",
        f"{TOOL}/helper.py": "X = 1\n",
        f"cairn/tools/o/{CHARTER}": _charter(), "cairn/tools/o/o.py": "Y = 1\n",
        f"skills/s/{CHARTER}": _charter(), "skills/s/door.py": "from cairn.devices.a.tools.h import host\n",
        **more,
    }
    root = str(scratch_dir("t7137-users-"))
    _TMP.append(root)
    for rel, text in files.items():
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


def _sieve(root: str, comp: str) -> list[dict]:
    """The registered sieve run at one census row of the scratch repo."""
    _inspector._BREACH_CACHE.clear()
    _inspector._CENSUS_DIRS.clear()
    row = {"dir": comp[len("cairn/"):], "component": comp.rsplit("/", 1)[-1]}
    return _inspector.run_sieve(SIEVE, row, Path(root) / comp)


def a_device_the_list_does_not_name_reds_naming_file_line_module_and_users():
    root = _world()
    rows = [(b["file"], b["line"], b["module"], b["target"], b["users"])
            for b in _inspector.named_user_breaches(root)]
    assert sorted(rows) == [
        ("cairn/devices/c/c.py", 3, "cairn.devices.a.tools.h.host", TOOL, ["a", "b"]),
        ("skills/s/door.py", 1, "cairn.devices.a.tools.h.host", TOOL, ["a", "b"]),
    ], rows
    got = _sieve(root, "cairn/devices/c")
    assert [(f["method"], f["values"]["file"], f["values"]["reason"]) for f in got] == \
        [(SIEVE, "cairn/devices/c/c.py", "not_a_named_user")], got
    assert "cairn/devices/c/c.py:3" in got[0]["about"] and "cairn.devices.a.tools.h.host" in got[0]["about"] \
        and "'a', 'b'" in got[0]["about"], got[0]["about"]
    on_tool = _sieve(root, TOOL)
    assert [f["values"]["file"] for f in on_tool] == ["skills/s/door.py"], \
        f"a reach from outside the census must land on the tool it reaches: {on_tool}"


def a_named_user_and_a_tool_with_no_list_raise_nothing():
    root = _world()
    for comp in ("cairn/devices/a", "cairn/devices/b", "cairn/tools/o"):
        assert _sieve(root, comp) == [], (comp, _sieve(root, comp))
    assert not [b for b in _inspector.named_user_breaches(root)
                if b["file"].startswith((TOOL + "/", "cairn/devices/a/", "cairn/devices/b/"))
                or b["module"] == "cairn.tools.o.o"]
    open_root = _world(users=None)
    assert _inspector.named_user_breaches(open_root) == []
    for comp in ("cairn/devices/c", TOOL):
        assert _sieve(open_root, comp) == [], (comp, _sieve(open_root, comp))
    assert _inspector.encapsulation_breaches(root) == _inspector.encapsulation_breaches(open_root) == [], \
        "a published tool's users list moved encapsulation_holds' rows"
    _inspector._BREACH_CACHE.clear()
    _inspector._CENSUS_DIRS.clear()
    enc = _inspector.encapsulation_holds({"dir": "devices/c", "component": "c"}, Path(root) / "cairn/devices/c")
    assert enc == [], f"encapsulation_holds read the users rule: {enc}"


def a_users_list_that_is_not_well_formed_is_a_finding_and_opens_nothing():
    for bad in ("a", [], ["a", "zz"], ["a/b"], [3]):
        root = _world(users=bad)
        got = _sieve(root, TOOL)
        lacks = [f for f in got if f["values"].get("reason") == "users_not_well_formed"]
        assert len(lacks) == 1 and lacks[0]["method"] == SIEVE and lacks[0]["actual"] == bad, (bad, got)
        assert _inspector.users_lack(bad, root), bad
        for comp in ("cairn/devices/a", "cairn/devices/b", "cairn/devices/c"):
            reds = [f for f in _sieve(root, comp) if f["values"].get("reason") == "not_a_named_user"]
            assert reds, f"users {bad!r} opened {comp} to the tool — a malformed list must name nobody"
    assert _inspector.users_lack(["a", "b"], _world()) is None


TEETH = [
    a_device_the_list_does_not_name_reds_naming_file_line_module_and_users,
    a_named_user_and_a_tool_with_no_list_raise_nothing,
    a_users_list_that_is_not_well_formed_is_a_finding_and_opens_nothing,
]

if __name__ == "__main__":
    try:
        for fn in TEETH:
            _tooth(fn.__name__, fn)
    finally:
        for d in _TMP:
            shutil.rmtree(d, ignore_errors=True)
    print(f"{PASS} passed, {FAIL} failed out of {PASS + FAIL}")
    sys.exit(1 if FAIL else 0)
