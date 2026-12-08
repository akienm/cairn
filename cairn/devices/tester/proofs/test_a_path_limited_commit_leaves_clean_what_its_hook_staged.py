"""A commit leaves the house clean of what its own pre-commit hook staged, whatever its shape.

WHAT IS BEING PROVED (ticket 4cc5c7161598). Measured 2026-12-07, case 4dab538ae85f in
CairnCommons/measurements/a-reversed-land-leaves-what-its-reseal-wrote.jsonl: ``sail.py cross``
committed path-limited, the hook's reseal ladder staged a seal and its journal line, both rode
the commit, and the house still read ``MM .artifact-journal.jsonl``. A path-limited commit
builds its tree from a temporary index; git rewrites the real index afterwards with only the
named paths, so what the hook staged stayed old there. The next land stopped on a DIRTY tree.

The tooth drives the real ``stage_clean_seals`` from a scratch repo's own pre-commit hook and
commits three ways: ``git commit -- <path>``, a plain commit, and ``-a``. Each must carry the
fresh seal and journal line in HEAD and leave ``git status`` empty.

EVERY COMMIT RUNS IN A SCRATCH GIT REPO, NEVER THE LIVE TREE, and every git call here drops
the caller's GIT_* environment: the reseal that runs this proof is itself inside a commit hook.

    bin/cairn test cairn/devices/tester/proofs/test_a_path_limited_commit_leaves_clean_what_its_hook_staged.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROVES = {"4cc5c7161598": {"1": "test_every_commit_shape_leaves_clean_what_its_hook_staged"}}

_PROOF = "widget/proofs/test_widget.py"
_VALIDATION = "widget/validations/test_widget.json"
_JOURNAL = ".artifact-journal.jsonl"

# The hook body: the real door, over the scratch repo it fires in (git runs hooks at the top).
_HOOK = """#!/bin/sh
exec "{py}" -c "import sys; sys.path.insert(0, '{repo}'); from pathlib import Path; \\
from cairn.devices.tester.reseal import stage_clean_seals; \\
stage_clean_seals([{{'proof': '{proof}', 'outcome': 'resealed'}}], root=Path.cwd())"
"""


def _env() -> dict:
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True, env=_env()).stdout


def _repo(shape: str) -> Path:
    """One committed component, a hook that stages through the door, then a fresh unstaged seal
    and journal line, as the reseal ladder leaves them before it stages."""
    repo = scratch_dir(f"cairn-hookstage-{shape}-") / "repo"
    (repo / "widget" / "proofs").mkdir(parents=True)
    (repo / "widget" / "validations").mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "proof@cairn.invalid")
    _git(repo, "config", "user.name", "hook-stage proof")
    _git(repo, "config", "core.hooksPath", str(repo / ".git" / "hooks"))
    (repo / "widget" / "code.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / _PROOF).write_text("assert True\n", encoding="utf-8")
    (repo / _VALIDATION).write_text("[]\n", encoding="utf-8")
    (repo / _JOURNAL).write_text("", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "fixture")
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(_HOOK.format(py=sys.executable, repo=_REPO_ROOT.as_posix(), proof=_PROOF),
                    encoding="utf-8")
    hook.chmod(0o755)
    seal = {"verdict": "green", "seal": "sealed",
            "evidence": {"fingerprint_closure": ["widget/code.py", _PROOF]}}
    (repo / _VALIDATION).write_text(json.dumps([seal]) + "\n", encoding="utf-8")
    (repo / _JOURNAL).write_text(f'{{"rel": "{_VALIDATION}", "shape": "{shape}"}}\n', encoding="utf-8")
    (repo / "widget" / "code.py").write_text("VALUE = 2\n", encoding="utf-8")
    return repo


def test_every_commit_shape_leaves_clean_what_its_hook_staged():
    bad = []
    for shape, commit in (("path-limited", ["commit", "-qm", "c", "--", "widget/code.py"]),
                          ("plain", None),
                          ("all", ["commit", "-qam", "c"])):
        repo = _repo(shape)
        if commit is None:
            _git(repo, "add", "widget/code.py")
            commit = ["commit", "-qm", "c"]
        _git(repo, *commit)
        carried = (_git(repo, "show", f"HEAD:{_VALIDATION}") == (repo / _VALIDATION).read_text(encoding="utf-8")
                   and shape in _git(repo, "show", f"HEAD:{_JOURNAL}"))
        status = _git(repo, "status", "--porcelain").strip()
        if not carried or status:
            bad.append(f"{shape}: carried={carried} status={status!r}")
    assert not bad, "a commit left what its hook staged behind: " + "; ".join(bad)


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
