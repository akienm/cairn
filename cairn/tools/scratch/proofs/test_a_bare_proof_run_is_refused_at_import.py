"""PROOF for ticket 45f6d7b749c3: a bare proof run is refused at import.

dda0e72b9c67 refuses a proof that enters the scratch door outside the tester's seal, but only at the
CALL (scratch_dir, home_env): a bare `python3 proofs/test_x.py` still imports, runs every line above
its first scratch call, and fails mid-tooth. Importing the door is the earliest moment the run can
be told it is bare. So when a proofs/test_*.py run as __main__ loads cairn.tools.scratch with neither
tester marker set (CAIRN_TESTER_TEST_ID, CAIRN_TESTER_INSTANCE_SEALED=1), the import writes one line
naming `bin/cairn test <path>` and exits 2.

The teeth write fixture files into a scratch dir and run them as subprocesses with both markers
stripped from the environment. A fixture writes nothing but its own sentinel, inside that dir.

    1. a fixture proofs/test_*.py importing the door, run bare, exits 2 before the line after its
       import (no sentinel) and names `bin/cairn test <path>` on stderr;
    2. the same fixture with CAIRN_TESTER_TEST_ID set imports the door, writes its sentinel, exits 0;
    3. a script not under proofs/ importing the door, and a script importing a proofs/test_*.py
       module without running it as __main__, both run to their end with exit 0.

    bin/cairn test cairn/tools/scratch/proofs/test_a_bare_proof_run_is_refused_at_import.py
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {"45f6d7b749c3": {
    "1": "test_a_bare_proof_run_exits_2_before_the_line_after_its_import",
    "2": "test_a_run_carrying_the_run_id_imports_the_door",
    "3": "test_a_script_off_proofs_and_an_imported_proof_run_to_their_end",
}}

_MARKERS = ("CAIRN_TESTER_TEST_ID", "CAIRN_TESTER_INSTANCE_SEALED")

_FIXTURE = """import sys
sys.path.insert(0, {repo!r})
from cairn.tools.scratch import scratch  # noqa: F401 — the import is the subject
open({sentinel!r}, "w").write("ran")
"""

_IMPORTER = """import importlib.util, sys
sys.path.insert(0, {repo!r})
spec = importlib.util.spec_from_file_location("fixture_imported", {target!r})
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
open({sentinel!r}, "w").write("ran")
"""


def _dir(tag: str) -> Path:
    from cairn.tools.scratch import scratch  # bound at call time

    return scratch.scratch_dir(f"bare-import-{tag}")


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _run(script: Path, **extra: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in _MARKERS}
    env.update(extra)
    return subprocess.run([sys.executable, str(script)], env=env, cwd=str(script.parent),
                          capture_output=True, text=True, timeout=60)


def _fixture(d: Path, name: str) -> tuple[Path, Path]:
    sentinel = d / f"{name}.sentinel"
    script = _write(d / "proofs" / f"{name}.py", _FIXTURE.format(repo=str(REPO), sentinel=str(sentinel)))
    return script, sentinel


def test_a_bare_proof_run_exits_2_before_the_line_after_its_import():
    d = _dir("bare")
    script, sentinel = _fixture(d, "test_fixture_bare")
    r = _run(script)
    assert r.returncode == 2, (f"a bare proof run that imports the scratch door exited {r.returncode}, "
                               f"not 2: stdout={r.stdout[-300:]!r} stderr={r.stderr[-300:]!r}")
    assert not sentinel.exists(), "the line after the import ran: the refusal came after the import, not at it"
    assert "bin/cairn test" in r.stderr and str(script) in r.stderr, \
        f"the refusal does not name `bin/cairn test {script}`: {r.stderr[-400:]!r}"


def test_a_run_carrying_the_run_id_imports_the_door():
    d = _dir("marked")
    script, sentinel = _fixture(d, "test_fixture_marked")
    r = _run(script, CAIRN_TESTER_TEST_ID="test-45f6d7b749c3-fixture")
    assert r.returncode == 0 and sentinel.exists(), (f"a run carrying the tester's run id was refused: "
                                                     f"rc={r.returncode} stderr={r.stderr[-400:]!r}")


def test_a_script_off_proofs_and_an_imported_proof_run_to_their_end():
    d = _dir("off")
    off_sentinel = d / "off.sentinel"
    off = _write(d / "tools" / "run_me.py", _FIXTURE.format(repo=str(REPO), sentinel=str(off_sentinel)))
    r = _run(off)
    assert r.returncode == 0 and off_sentinel.exists(), (f"a script not under proofs/ was refused at import: "
                                                         f"rc={r.returncode} stderr={r.stderr[-400:]!r}")
    target, target_sentinel = _fixture(d, "test_fixture_imported")
    imp_sentinel = d / "importer.sentinel"
    importer = _write(d / "importer.py", _IMPORTER.format(repo=str(REPO), target=str(target),
                                                          sentinel=str(imp_sentinel)))
    r = _run(importer)
    assert r.returncode == 0 and target_sentinel.exists() and imp_sentinel.exists(), (
        f"a proof module imported (not run as __main__) was refused at import: rc={r.returncode} "
        f"stderr={r.stderr[-400:]!r}")


_TEETH = (test_a_bare_proof_run_exits_2_before_the_line_after_its_import,
          test_a_run_carrying_the_run_id_imports_the_door,
          test_a_script_off_proofs_and_an_imported_proof_run_to_their_end)


def _main() -> int:
    failed = 0
    for tooth in _TEETH:
        try:
            tooth()
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            failed += 1
            print(f"  FAIL  {tooth.__name__}  — {type(exc).__name__}: {exc}")
        else:
            print(f"  ok    {tooth.__name__}")
    print(("RED" if failed else "GREEN") + f" — {len(_TEETH) - failed}/{len(_TEETH)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
