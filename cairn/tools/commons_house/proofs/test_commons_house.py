"""PROOF: the house resolver and the one-writer check stand in a tool that reaches no device (ticket c605d4e8fe69).

The build inspector reads both at every crossing and may reach no device, its own included
(test_encapsulation_holds tooth 7, ticket 135a905eac3c), and no bus (fire_path_unreachable). So
house() and one_writer_holds moved to cairn/tools/commons_house. This proof reads the tool alone, since a
tool's proof imports no device (RULE 1); that commons_client/client.py and machines/commons/one_writer.py
re-export these same objects is held by the build inspector's proof (codemother's own). Every subject is bound at call time, so a hollow
reading that takes the tool away reds each tooth instead of crashing the file.

The world is a scratch git repo and a scratch env. No live repo is read.

Run: bin/cairn test cairn/tools/commons_house/proofs/test_commons_house.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"c605d4e8fe69": {
    "7": "the_house_resolves_from_the_tool",
    "8": "the_one_writer_check_runs_from_the_tool",
    "9": "the_tool_reaches_no_device_and_no_bus",
}}

SIGNED = "\n\nAsked-by: cc\nCommons-Writer: codemother"
HOUSE_ENV = "CAIRN_COMMONS_CLIENT_HOUSE"
TOOL = "cairn/tools/commons_house"


def _git(cwd: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), "-c", "user.name=scratch", "-c",
                          "user.email=scratch@example.invalid", "-c", "core.hooksPath=/dev/null",
                          *args], capture_output=True, text=True, env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout.strip()


def _commit(repo: Path, name: str, message: str) -> str:
    (repo / name).write_text(name + "\n")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def the_house_resolves_from_the_tool():
    from cairn.tools.commons_house import commons_house
    from cairn.tools.scratch.scratch import scratch_dir
    where = scratch_dir("commons-house-") / "CairnCommons"
    where.mkdir(parents=True)
    saved = os.environ.get(HOUSE_ENV)
    os.environ[HOUSE_ENV] = str(where)
    try:
        assert commons_house.house() == where.resolve(), f"house() did not honour {HOUSE_ENV}"
    finally:
        if saved is None:
            os.environ.pop(HOUSE_ENV, None)
        else:
            os.environ[HOUSE_ENV] = saved
    assert commons_house.HOUSE_ENV == HOUSE_ENV


def the_one_writer_check_runs_from_the_tool():
    from cairn.tools.commons_house import commons_house
    from cairn.tools.scratch.scratch import scratch_dir
    repo = scratch_dir("commons-house-ow-") / "CairnCommons"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    before = _commit(repo, "a.json", "a hand commit before the cutover")
    cut = _commit(repo, "b.json", "the cutover")
    _commit(repo, "c.json", "c through the machine" + SIGNED)
    assert commons_house.one_writer_holds(repo, cut) == [], "a signed history after the cutover read red"
    stray = _commit(repo, "d.json", "a hand commit after the cutover\n\nAsked-by: cc")
    named = commons_house.one_writer_holds(repo, cut)
    assert named == [stray] and before not in named, f"expected only {stray[:9]}, saw {named}"
    assert commons_house.head(repo) == stray, "head() did not read the commons HEAD"
    try:
        commons_house.one_writer_holds(repo, "0" * 40)
    except commons_house.CutoverUnreadable:
        pass
    else:
        raise AssertionError("an unknown cutover read as green")
    charter = repo.parent / "charter.json"
    charter.write_text(json.dumps({"one_writer_cutover": {"sha": cut}}))
    assert commons_house.cutover(charter) == cut, "cutover() did not read the charter's sha"


def the_tool_reaches_no_device_and_no_bus():
    from cairn.tools.import_sieve import sieve
    graph = sieve.import_graph(str(_REPO))
    for rel in (f"{TOOL}/commons_house.py", f"{TOOL}/__init__.py"):
        assert (_REPO / rel).is_file(), f"{rel} is not on disk"
        reached = sieve.reaches(graph, rel)
        bad = sorted(str(m) for m in reached
                     if "cairn/devices/" in str(m) or "cairn/tools/bus_client/" in str(m))
        assert not bad, f"{rel} reaches a device or the bus: {bad}"


TEETH = (the_house_resolves_from_the_tool,
         the_one_writer_check_runs_from_the_tool,
         the_tool_reaches_no_device_and_no_bus)


def main() -> int:
    failed = 0
    for tooth in TEETH:
        try:
            tooth()
            print("  green %s" % tooth.__name__)
        except Exception as exc:  # a tooth's red is any failure, named
            failed += 1
            print("  RED   %s: %s: %s" % (tooth.__name__, type(exc).__name__, exc))
    print("%d passed, %d failed out of %d" % (len(TEETH) - failed, failed, len(TEETH)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
