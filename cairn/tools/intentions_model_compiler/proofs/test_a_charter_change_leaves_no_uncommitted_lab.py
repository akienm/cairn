"""Proof for ticket 09b1565a2045: a charter change and its compiled lab copy reach the commons together,
so the lab never sits as uncommitted dirt that aborts a pull.

Measured on akienyoga9i and akienasus: recompile_gate.sh wrote the lab in place in the house commons, the
copies sat uncommitted, and the next ``git pull`` aborted on local changes. The house commons has one
writer, codemother's commons machine (outline 9.4.15), so the recompile now hands the lab's difference to
``commons_client.write_all`` as one ask (``lab_land.recompile``, which the gate calls).

The world: a scratch house commons on ``main`` with a bare origin and a second clone, a scratch code root
holding beside-code charters, and codemother's real commons machine answering through her published
``commons_client.house.answerer``. Each tooth drives ``recompile`` in-process with that answerer, as the
gate does after a post-merge, so nothing here dials the live bus or touches a real tree.

    bin/cairn test cairn/tools/intentions_model_compiler/proofs/test_a_charter_change_leaves_no_uncommitted_lab.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"09b1565a2045": {
    "1": "test_a_merged_charter_change_lands_as_one_machine_commit_and_the_next_pulls_run",
    "2": "test_a_lab_copy_already_dirty_rides_the_same_ask",
    "3": "test_a_refused_ask_writes_nothing_logs_every_path_and_the_gate_exits_0",
    "4": "test_off_the_house_the_lab_is_written_in_place_and_nothing_is_asked",
    "5": "test_a_recompile_that_changes_nothing_asks_nothing",
}}

_LAB = "intentions-congruency-lab"
_HOMELESS = "intentions-not-beside-code"
_CHARTER = "intention" + "+why.json"
_BASE = "cairn-tools-base--" + _CHARTER
_OLD = "cairn-tools-old--" + _CHARTER
_GATE = Path(__file__).resolve().parents[1] / "recompile_gate.sh"


def _git(cwd, *args, ok=True) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), "-c", "user.name=scratch",
                          "-c", "user.email=scratch@example.invalid", "-c", "commit.gpgsign=false",
                          *args], capture_output=True, text=True, encoding="utf-8",
                         errors="replace", env=env)
    if ok:
        assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out


def _out(cwd, *args) -> str:
    return _git(cwd, *args).stdout


def _land():
    from cairn.tools.intentions_model_compiler import lab_land
    return lab_land


class _World:
    def __init__(self) -> None:
        self.base = scratch_dir("cairn-lab-lands-")
        os.environ["CAIRN_LB_TRACE_ROOT"] = str(self.base / "traces")
        os.environ["CAIRN_LOG_DIR"] = str(self.base / "logs")
        self.origin = self.base / "origin.git"
        self.house = self.base / "CairnCommons"
        self.code = self.base / "cairn"
        self.other = self.base / "other"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.house))
        (self.house / _HOMELESS).mkdir()
        (self.house / _HOMELESS / "telos.md").write_text("the frame\n", encoding="utf-8")
        for comp, what in (("base", "substrate"), ("old", "a component since retired")):
            d = self.code / "cairn" / "tools" / comp
            d.mkdir(parents=True)
            (d / _CHARTER).write_text(json.dumps({"what": what}) + "\n", encoding="utf-8")
        from cairn.tools.intentions_model_compiler.compiler import copy_to_lab
        copy_to_lab(commons_root=str(self.house), code_root=str(self.code),
                    out_dir=str(self.house / _LAB))
        _git(self.house, "add", "-A")
        _git(self.house, "commit", "-q", "-m", "seed")
        _git(self.house, "remote", "add", "origin", str(self.origin))
        _git(self.house, "push", "-q", "-u", "origin", "main")
        _git(self.base, "clone", "-q", str(self.origin), str(self.other))
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots({"CairnCommons": self.house, "cairn": _REPO_ROOT})
        from cairn.devices.codemother.tools.commons_client import house
        self.bus = house.answerer(self.house)

    def recompile(self, bus=None) -> dict:
        return _land().recompile(commons_root=str(self.house), code_root=str(self.code),
                                 bus=bus or self.bus, house=self.house)

    def change_charters(self) -> None:
        (self.code / "cairn" / "tools" / "base" / _CHARTER).write_text(
            json.dumps({"what": "substrate, revised"}) + "\n", encoding="utf-8")
        shutil.rmtree(self.code / "cairn" / "tools" / "old")

    def head(self) -> str:
        return _out(self.house, "rev-parse", "HEAD").strip()

    def dirt(self) -> str:
        return _out(self.house, "status", "--porcelain").strip()

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_merged_charter_change_lands_as_one_machine_commit_and_the_next_pulls_run():
    w = _World()
    try:
        # A peer's commit changes a homeless intention; the house merges it (the post-merge's event),
        # and a beside-code charter changed and another was retired in the same stretch.
        (w.other / _HOMELESS / "telos.md").write_text("the frame, restated\n", encoding="utf-8")
        _git(w.other, "commit", "-q", "-am", "telos restated")
        _git(w.other, "push", "-q")
        _git(w.house, "pull", "-q", "--no-rebase", "--ff-only")
        w.change_charters()
        before = w.head()
        got = w.recompile()
        assert got["landed"] is True and got["sha"], f"the lab lands through the machine: {got}"
        assert sorted(got["written"]) == sorted([_BASE, "telos.md"]), got
        assert got["removed"] == [_OLD], got
        new = _out(w.house, "rev-list", f"{before}..HEAD").split()
        assert len(new) == 1, f"one ask, one commit: {new}"
        body = _out(w.house, "show", "-s", "--format=%B", new[0])
        assert "Commons-Writer: codemother" in body, f"the machine's commit, not the gate's: {body}"
        changed = _out(w.house, "show", "--name-status", "--format=", new[0])
        for line in (f"M\t{_LAB}/{_BASE}", f"M\t{_LAB}/telos.md", f"D\t{_LAB}/{_OLD}"):
            assert line in changed, f"{line!r} rides the commit: {changed!r}"
        assert w.dirt() == "", f"0 dirty files in the house after the recompile: {w.dirt()!r}"
        _git(w.house, "fetch", "-q")
        assert _out(w.house, "rev-parse", "origin/main").strip() == w.head(), "and it was pushed"
        pulled = _git(w.other, "pull", "-q", "--ff-only", ok=False)
        assert pulled.returncode == 0, f"a clone's next pull runs: {pulled.stderr}"
        (w.other / "README").write_text("a peer moves origin\n", encoding="utf-8")
        _git(w.other, "add", "README")
        _git(w.other, "commit", "-q", "-m", "peer")
        _git(w.other, "push", "-q")
        again = _git(w.house, "pull", "-q", "--rebase", ok=False)
        assert again.returncode == 0, f"the house's next pull does not abort: {again.stderr}"
        assert w.dirt() == "", w.dirt()
    finally:
        w.close()


def test_a_lab_copy_already_dirty_rides_the_same_ask():
    w = _World()
    try:
        w.change_charters()
        # the old gate's habit: the fresh copy written in place, uncommitted, plus a stray untracked copy
        from cairn.tools.intentions_model_compiler.compiler import copy_to_lab
        scratch = w.base / "fresh"
        copy_to_lab(commons_root=str(w.house), code_root=str(w.code), out_dir=str(scratch))
        shutil.copyfile(scratch / _BASE, w.house / _LAB / _BASE)
        (w.house / _LAB / "stray--intention+why.json").write_text("{}\n", encoding="utf-8")
        assert w.dirt(), "the world starts dirty"
        got = w.recompile()
        assert got["landed"] is True, got
        assert _BASE in got["written"], f"a dirty copy equal to the compile still rides the ask: {got}"
        assert "stray--intention+why.json" in got["removed"], got
        assert w.dirt() == "", f"the recompile leaves the house clean: {w.dirt()!r}"
    finally:
        w.close()


def test_a_refused_ask_writes_nothing_logs_every_path_and_the_gate_exits_0():
    w = _World()
    try:
        w.change_charters()
        _git(w.house, "checkout", "-q", "-b", "side")   # the machine commits only onto main
        lab = w.house / _LAB
        bytes_before = {n: (lab / n).read_bytes() for n in os.listdir(lab)}
        got = w.recompile()
        assert got["landed"] is False and got["refused"], f"the refusal is said, not raised: {got}"
        assert {n: (lab / n).read_bytes() for n in os.listdir(lab)} == bytes_before, \
            "nothing written in the house lab"
        assert w.dirt() == "", w.dirt()
        log = (Path(os.environ["CAIRN_LOG_DIR"]) / "recompile-gate.log").read_text(encoding="utf-8")
        assert "FAILED" in log, log
        for name in (_BASE, _OLD):
            assert name in log, f"the log names the unlanded {name}: {log!r}"
        # and the gate itself, over a tree it cannot write, still exits 0
        blocker = w.base / "blocker"
        blocker.write_text("x", encoding="utf-8")
        env = {**os.environ, "CAIRN_COMMONS_ROOT": str(w.house), "CAIRN_CODE_ROOT": str(w.code),
               "CAIRN_LAB_OUT": str(blocker / "cannot" / "lab")}
        r = subprocess.run([shutil.which("bash") or "bash", _GATE.as_posix()], capture_output=True,
                           text=True, env=env)
        assert r.returncode == 0, f"the gate never blocks its caller: {r.returncode} {r.stderr!r}"
    finally:
        w.close()


class _NoAsk:
    def __init__(self) -> None:
        self.requests: list[dict] = []

    def request(self, **kw):
        self.requests.append(kw)
        raise AssertionError(f"nothing off the house may be asked: {kw}")


def test_off_the_house_the_lab_is_written_in_place_and_nothing_is_asked():
    w = _World()
    try:
        w.change_charters()
        bus = _NoAsk()
        tree = w.base / "scratch-tree"
        shutil.copytree(w.house / _HOMELESS, tree / _HOMELESS)
        shutil.copytree(w.house / _LAB, tree / _LAB)
        got = _land().recompile(commons_root=str(tree), code_root=str(w.code), bus=bus,
                                house=w.house)
        assert bus.requests == [], bus.requests
        assert got["landed"] is True, got
        lab = tree / _LAB
        assert not (lab / _OLD).exists(), "the stale copy is removed in place"
        assert json.loads((lab / _BASE).read_text(encoding="utf-8")) == {"what": "substrate, revised"}
        assert (lab / "telos.md").read_text(encoding="utf-8") == "the frame\n"
    finally:
        w.close()


def test_a_recompile_that_changes_nothing_asks_nothing():
    w = _World()
    try:
        before = w.head()
        got = w.recompile()
        assert got["asked"] is False, f"an equal compile asks nothing: {got}"
        assert w.bus.requests == [], w.bus.requests
        assert w.head() == before and w.dirt() == ""
    finally:
        w.close()


def main() -> int:
    tests = [test_a_merged_charter_change_lands_as_one_machine_commit_and_the_next_pulls_run,
             test_a_lab_copy_already_dirty_rides_the_same_ask,
             test_a_refused_ask_writes_nothing_logs_every_path_and_the_gate_exits_0,
             test_off_the_house_the_lab_is_written_in_place_and_nothing_is_asked,
             test_a_recompile_that_changes_nothing_asks_nothing]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
        except Exception as exc:
            failed += 1
            print(f"  FAIL  {t.__name__}: {type(exc).__name__}: {exc}")
    print("GREEN" if not failed else f"RED — {failed} failure(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
