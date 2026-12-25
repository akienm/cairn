"""Proof: the installer carries pyproject's web extra wherever a web server is declared (ticket f3b7c7a87980).

Measured 2026-12-24 on akienlivingroom: no install path installs the `web` extra. bootstrap.sh and
recovery/floor.py run a bare editable install, and ensure_dev_extra installs [dev], which carries
starlette but not uvicorn. So listener.py's `import uvicorn` raised ModuleNotFoundError and the
pulse kept respawning a dead listener. ensure_web_extra reads the rack through the rack tool. Where
cairn/devices/web_server/ is declared, it asks the venv's python for each web-extra name and
installs '<repo>[web]' through the venv's own pip.

Nothing spawns and nothing reaches a network: the step takes its runner as `run`, and these teeth
hand it a recording stub over a scratch venv and a scratch repo. The step is imported inside each
tooth, so a hollow build reds per tooth.

    python3 cairn/devices/recovery/machines/installer/proofs/test_install_carries_the_web_extra.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
assert (REPO / "bin" / "cairn").exists(), f"REPO {REPO} does not hold bin/cairn"
sys.path.insert(0, str(REPO))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"f3b7c7a87980": {
    "1": "test_a_declared_web_server_without_uvicorn_is_offered_then_installed_with_web",
    "2": "test_a_full_venv_reads_applied_and_a_rack_without_web_server_reads_not_applicable",
    "3": "test_the_install_inspector_runs_the_web_extra_check",
}}

_PYPROJECT = """[project]
name = "scratch"
version = "0"

[project.optional-dependencies]
dev = [
  "pytest>=7",
]
web = [
  "starlette",
  # a comment between entries is not a requirement
  "uvicorn>=0.20",
]
"""


class Stub:
    """Stands in for subprocess.run: records every argv, answers `python -c import X` from `present`."""

    def __init__(self, present: set[str], pip_fixes: bool = True) -> None:
        self.present, self.pip_fixes, self.calls = set(present), pip_fixes, []

    def __call__(self, argv, **kw):
        argv = [str(a) for a in argv]
        self.calls.append(argv)
        if argv[1:2] == ["-c"]:
            mod = argv[2].split("import", 1)[1].strip()
            return subprocess.CompletedProcess(argv, 0 if mod in self.present else 1, "", "")
        if "pip" in Path(argv[0]).stem:
            if self.pip_fixes:
                self.present |= {"starlette", "uvicorn"}
            return subprocess.CompletedProcess(argv, 0, "", "")
        raise AssertionError(f"unexpected call {argv}")

    def pip_calls(self) -> list[list[str]]:
        return [c for c in self.calls if "pip" in Path(c[0]).stem]


def _world(web_server: bool = True) -> tuple[Path, Path]:
    venv, repo = scratch_dir("web-extra-venv-"), scratch_dir("web-extra-repo-")
    sub = "Scripts" if sys.platform == "win32" else "bin"
    (venv / sub).mkdir()
    exe = ".exe" if sys.platform == "win32" else ""
    (venv / sub / f"python{exe}").write_text("")
    (venv / sub / f"pip{exe}").write_text("")
    (repo / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
    (repo / "cairn" / "devices" / "cairn" / "0").mkdir(parents=True)
    if web_server:
        (repo / "cairn" / "devices" / "web_server" / "0").mkdir(parents=True)
    return venv, repo


def test_a_declared_web_server_without_uvicorn_is_offered_then_installed_with_web() -> None:
    from cairn.devices.recovery.machines.installer.installer import ensure_web_extra
    venv, repo = _world()
    stub = Stub({"starlette"})
    r = ensure_web_extra(dry_run=True, venv=venv, repo=repo, run=stub)
    assert r["id"] == "web_extra" and r["status"] == "offered", r
    assert "uvicorn" in r["detail"] and "starlette" not in r["detail"], r
    assert not stub.pip_calls(), f"a dry run installed: {stub.pip_calls()}"

    r = ensure_web_extra(venv=venv, repo=repo, run=stub)
    assert r["status"] == "applied", r
    pips = stub.pip_calls()
    assert len(pips) == 1, pips
    assert Path(pips[0][0]).parent.parent == venv, f"not the venv's own pip: {pips[0][0]}"
    assert pips[0][1:] == ["install", "--editable", f"{repo}[web]"], pips[0]
    # a pip that exits 0 and fixes nothing is a red, not an applied
    stub2 = Stub({"starlette"}, pip_fixes=False)
    r2 = ensure_web_extra(venv=venv, repo=repo, run=stub2)
    assert r2["status"] == "failed" and "uvicorn" in r2["detail"], r2


def test_a_full_venv_reads_applied_and_a_rack_without_web_server_reads_not_applicable() -> None:
    from cairn.devices.recovery.machines.installer.installer import ensure_web_extra
    venv, repo = _world()
    stub = Stub({"starlette", "uvicorn"})
    r = ensure_web_extra(venv=venv, repo=repo, run=stub)
    assert r["status"] == "already_applied", r
    assert not stub.pip_calls(), stub.pip_calls()
    assert len(stub.calls) == 2, f"expected one import probe per web module: {stub.calls}"

    venv, repo = _world(web_server=False)
    stub = Stub(set())
    r = ensure_web_extra(venv=venv, repo=repo, run=stub)
    assert r["status"] == "not_applicable", r
    assert not stub.calls, f"a rack without web_server asked the venv: {stub.calls}"


def test_the_install_inspector_runs_the_web_extra_check() -> None:
    from cairn.devices.recovery.machines.install_inspector.inspector import CHECKS
    want = "cairn.devices.recovery.machines.installer.installer:ensure_web_extra"
    assert want in [str(c) for c in CHECKS], f"CHECKS lacks {want}: {CHECKS}"


def _main() -> int:
    failed = []
    for name in [n for keys in PROVES.values() for n in keys.values()]:
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, none aborts the run
            print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")
            failed.append(name)
    print(f"\n{'RED — ' + str(len(failed)) + ' failed' if failed else 'GREEN — all 3 teeth pass'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
