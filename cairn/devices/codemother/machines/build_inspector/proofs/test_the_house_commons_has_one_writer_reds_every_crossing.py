"""PROOF: a hand commit to the house commons reds every crossing (ticket c605d4e8fe69).

The sieve sibling of 696eac5779a5 (outline 9.4.15). ``one_writer_holds`` names house-commons
commits after the charter's cutover that lack ``Commons-Writer: codemother``. The build_inspector
sieve ``the_house_commons_has_one_writer`` runs it at every crossing, as working_tree_clean is run,
so the builder who made a hand commit meets the red at its next crossing (orchestrator, 2026-12-13).

The world is a scratch git repo named as the house through CAIRN_COMMONS_CLIENT_HOUSE, with the
cutover patched to a scratch sha. No live repo is read.

Run: bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_the_house_commons_has_one_writer_reds_every_crossing.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"c605d4e8fe69": {
    "1": "an_unsigned_commit_after_the_cutover_reds_the_inspection",
    "2": "a_signed_history_reads_green",
    "3": "an_unresolvable_cutover_is_loud",
    "4": "every_crossing_reads_the_one_writer_check",
    "5": "the_inspector_reads_the_house_without_reaching_the_bus",
    "6": "the_inspector_names_no_device_module",
    "10": "the_device_modules_reexport_the_tool",
}}

SIGNED = "\n\nAsked-by: cc\nCommons-Writer: codemother"
HOUSE_ENV = "CAIRN_COMMONS_CLIENT_HOUSE"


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


class _House:
    """A scratch house commons: a hand commit, the cutover, a signed commit after it.

    Names the repo as the house and patches the tool's cutover, which the sieve calls with the
    commons machine's charter, for the life of the block."""

    def __enter__(self):
        from cairn.tools.commons_house import commons_house
        from cairn.tools.scratch.scratch import scratch_dir
        self.repo = scratch_dir("one-writer-sieve-") / "CairnCommons"
        self.repo.mkdir(parents=True)
        _git(self.repo, "init", "-q", "-b", "main")
        _commit(self.repo, "a.json", "a hand commit before the cutover")
        self.cut = _commit(self.repo, "b.json", "the cutover")
        _commit(self.repo, "c.json", "c through the machine" + SIGNED)
        self._ow, self._cutover = commons_house, commons_house.cutover
        self._env = os.environ.get(HOUSE_ENV)
        os.environ[HOUSE_ENV] = str(self.repo)
        commons_house.cutover = lambda *a, **k: self.cut
        return self

    def __exit__(self, *exc):
        self._ow.cutover = self._cutover
        if self._env is None:
            os.environ.pop(HOUSE_ENV, None)
        else:
            os.environ[HOUSE_ENV] = self._env
        return False


def _sieve(component: str = "commons"):
    from cairn.devices.codemother.machines.build_inspector import inspector
    return inspector.the_house_commons_has_one_writer({"component": component}, _REPO)


def an_unsigned_commit_after_the_cutover_reds_the_inspection():
    with _House() as h:
        stray = _commit(h.repo, "d.json", "a hand commit after the cutover\n\nAsked-by: cc")
        found = _sieve()
        assert len(found) == 1, f"expected one finding, saw {found}"
        assert stray in str(found[0]), f"the finding does not name {stray[:9]}: {found[0]}"


def a_signed_history_reads_green():
    with _House():
        assert _sieve() == [], "a signed history after the cutover read red"


def an_unresolvable_cutover_is_loud():
    with _House() as h:
        h._ow.cutover = lambda *a, **k: "0" * 40
        assert _sieve(), "a cutover the house does not hold read as green"

        def _no_cutover(*a, **k):
            raise KeyError("one_writer_cutover")
        h._ow.cutover = _no_cutover
        assert _sieve(), "a charter with no cutover read as green"


def every_crossing_reads_the_one_writer_check():
    from cairn.devices.codemother.machines.build_inspector import inspector
    assert inspector.SIEVES.get("the_house_commons_has_one_writer") is \
        inspector.the_house_commons_has_one_writer, "the sieve is not registered in SIEVES"
    with _House() as h:
        stray = _commit(h.repo, "d.json", "a hand commit after the cutover")
        found = _sieve("verdict")
        assert found and stray in str(found), \
            f"a crossing of an unrelated component did not red on {stray[:9]}: {found}"


def the_inspector_reads_the_house_without_reaching_the_bus():
    """The sieve reads the house root, and the inspector may reach no bus (fire_path_unreachable;
    test_the_inspector_never_reaches_the_crossing). The house resolver it imports must dial nothing:
    the inspector's static import reach holds no cairn/tools/bus_client/ module."""
    from cairn.tools.import_sieve import sieve
    rel = "cairn/devices/codemother/machines/build_inspector/inspector.py"
    reached = sieve.reaches(sieve.import_graph(str(_REPO)), rel)
    bus = sorted(m for m in reached if "cairn/tools/bus_client/" in str(m))
    assert not bus, f"the inspector reaches the bus through its imports: {bus}"


def the_inspector_names_no_device_module():
    """The inspector reaches no device, its own included (test_encapsulation_holds tooth 7, ticket
    135a905eac3c): no line of inspector.py imports from cairn.devices, so the sieve composes the
    tool cairn/tools/commons_house rather than codemother's commons machine or commons_client."""
    src = (_REPO / "cairn/devices/codemother/machines/build_inspector/inspector.py").read_text()
    reach = [ln.strip() for ln in src.splitlines()
             if ln.lstrip().startswith(("from cairn.devices", "import cairn.devices"))]
    assert reach == [], f"the inspector names a device module: {reach}"


def the_device_modules_reexport_the_tool():
    """commons_client/client.py and the commons machine's one_writer.py re-export the tool's objects,
    not copies, so every importer of either resolves as before; one_writer.cutover() still reads the
    machine's own charter; commons_client/root.py is gone."""
    from cairn.tools.commons_house import commons_house
    from cairn.devices.codemother.tools.commons_client import client
    from cairn.devices.codemother.machines.commons import one_writer
    assert client.house is commons_house.house, "client.house is not the tool's resolver"
    assert client.HOUSE_ENV == commons_house.HOUSE_ENV
    assert one_writer.one_writer_holds is commons_house.one_writer_holds, "one_writer re-exports a copy"
    assert one_writer.CutoverUnreadable is commons_house.CutoverUnreadable
    assert one_writer.TRAILER == commons_house.TRAILER
    assert one_writer.cutover() == commons_house.cutover(one_writer.CHARTER)
    assert not (_REPO / "cairn/devices/codemother/tools/commons_client/root.py").exists(), \
        "commons_client/root.py still stands beside the tool"


TEETH = (an_unsigned_commit_after_the_cutover_reds_the_inspection,
         a_signed_history_reads_green,
         an_unresolvable_cutover_is_loud,
         every_crossing_reads_the_one_writer_check,
         the_inspector_reads_the_house_without_reaching_the_bus,
         the_inspector_names_no_device_module,
         the_device_modules_reexport_the_tool)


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
