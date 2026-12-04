"""Proof for tools/scratch — a proof's throwaway directory cannot survive the run.

The defect this seals was MEASURED, not imagined: on 2026-08-03 there were 3581 leaked
entries and 33M sitting in /tmp, from thirty-one temp-directory sites that each forgot
the same cleanup. Teeth a hollow door could not pass:

  - THE DIRECTORY IS GONE AFTER THE PROCESS EXITS. Measured from OUTSIDE, in a real
    subprocess, because that is the only place "after exit" exists. A check inside the
    same process can only observe the registration, never the removal.
  - NON-VACUITY: THE BARE CALL STILL LEAKS. The same subprocess using ``tempfile.mkdtemp``
    directly LEAVES its directory behind. If that ever stops being true, the tooth above
    is measuring the operating system, not this door, and this whole file is theatre.
  - A SWEEP THAT CANNOT SWEEP SAYS SO. An unremovable directory prints to stderr and does
    NOT take down the run. Silence here would reproduce the original defect exactly —
    invisible accumulation — with the added insult of a door that claims to have handled it.
  - NO PROOF REACHES THE SYSTEM TEMP DIRECTORY EXCEPT THROUGH THE DOOR. This is what
    makes the fix PHYSICS rather than a one-time cleanup (Law 4). Thirty-four sites were
    fixed by hand; the thirty-fifth is what it catches. The live rule is held per component
    by build_inspector's ``no_proof_reaches_temp_bare`` sieve (0f970c223920), which composes
    this tool's ``bare_temp_reach``; here the scan itself is proved on fixture trees.

This file reads no repo file outside its component (eb58a0fdac09): a tooth that rglobbed the
whole tree read 1009 proofs as text, so its seal staled on any edit anywhere. The temp words
this file must plant (a control group, scan fixtures) are spelled apart as ``_MK``/``_GT``, so
the per-component sieve reads none of its lines as a reach and nothing is exempted.

    python3 cairn/tools/scratch/proofs/test_scratch.py     # exit 0 = green
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

PROVES = {"e038544a9b60": {"1": "test_a_with_block_holds_the_scratch",
                            "2": "test_a_with_block_holds_the_scratch",
                            "3": "test_a_with_block_holds_the_scratch",
                            "4": "test_every_with_scratch_dir_site_in_the_repo_enters"},
          "b4d39f3610f3": {"all": "test_bare_temp_reach_names_a_bare_proof_and_not_a_routed_one"},
          "852b6b5fa4bd": {"1": "test_bare_temp_reach_names_a_windows_relative_path_with_forward_slashes",
                           "2": "test_a_sweep_a_windows_handle_holds_is_loud_and_not_fatal"},
          "b563bf636e5d": {"1": "test_bare_temp_reach_names_a_string_only_where_it_runs"},
          "eb58a0fdac09": {"1": "test_every_with_scratch_dir_site_in_the_repo_enters",
                           "2": "test_every_with_scratch_dir_site_in_the_repo_enters"}}

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

# The two temp words, spelled apart: a line of this file that names one is a planted fixture
# or the control group, never a reach of this proof's own (see the module docstring).
_MK = "mk" + "dtemp"
_GT = "gettemp" + "dir"

# Run a snippet in a FRESH interpreter that exits normally, so atexit actually fires.
# Its last stdout line is the path we then interrogate from out here, after it is dead.
_RUNNER = (
    "import sys; sys.path.insert(0, {repo!r})\n"
    "{body}\n"
)


def _in_a_dead_process(body: str) -> tuple[str, str]:
    """Run ``body`` to completion in its own interpreter. Returns (last stdout line, stderr)."""
    r = subprocess.run([sys.executable, "-c", _RUNNER.format(repo=str(REPO), body=body)],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"the fixture process itself failed: {r.returncode}\n{r.stderr}"
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    assert lines, f"the fixture process printed no path\nstderr: {r.stderr}"
    return lines[-1], r.stderr


def test_the_scratch_is_gone_once_the_process_is():
    body = ("from cairn.tools.scratch.scratch import scratch_dir\n"
            "d = scratch_dir('scratch-proof-gone-')\n"
            "(d / 'a_file').write_text('x')\n"          # non-empty: rmtree must be recursive
            "assert d.is_dir()\n"
            "print(d)\n")
    path, _ = _in_a_dead_process(body)
    assert not Path(path).exists(), \
        f"the door registered a sweep that never ran — {path} outlived its process"


def test_a_with_block_holds_the_scratch():
    """Python 3.13 removed Path's context-manager methods; 27 sealed sites hold a scratch
    path in a with-block. The door's path must still enter, still be a Path, and still go."""
    body = ("from cairn.tools.scratch.scratch import scratch_dir\n"
            "with scratch_dir('scratch-proof-with-') as d:\n"
            "    (d / 'a_file').write_text('x')\n"
            "    assert d.is_dir()\n"
            "print(d)\n")
    path, _ = _in_a_dead_process(body)
    assert not Path(path).exists(), f"the with-block scratch {path} outlived its process"


def _with_sites(root: Path) -> list[tuple[str, str]]:
    """Every ``with scratch_dir(<constant args>)`` site under ``root``'s ``proofs/test_*.py``,
    by AST, as (``<relpath>:<line>``, the call's exact source)."""
    import ast
    sites = []
    for py in sorted(Path(root).rglob("proofs/test_*.py")):
        if "__pycache__" in py.parts:
            continue
        try:
            tree = ast.parse(py.read_text(errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.With):
                for item in node.items:
                    c = item.context_expr
                    if (isinstance(c, ast.Call) and getattr(c.func, "id", None) == "scratch_dir"
                            and all(isinstance(a, ast.Constant) for a in c.args) and not c.keywords):
                        sites.append((f"{py.relative_to(root).as_posix()}:{node.lineno}",
                                      ast.unparse(c)))
    return sites


def _enter_each(sites: list[tuple[str, str]]) -> tuple[list[str], list[str]]:
    """Enter each site's exact call through the door as it stands, in ONE dead process.
    Returns (the paths entered, one ``<site>: <error>`` per site the door could not enter)."""
    import json
    body = ("from cairn.tools.scratch.scratch import scratch_dir\nimport json\n"
            "seen, failed = [], []\n")
    for site, call in sites:
        body += (f"try:\n    with {call} as d:\n        assert d.is_dir(), {site!r}\n"
                 f"        seen.append(str(d))\n"
                 f"except Exception as e:\n"
                 f"    failed.append({site!r} + ': ' + type(e).__name__ + ': ' + str(e))\n")
    body += "print(json.dumps([seen, failed]))\n"
    out, _ = _in_a_dead_process(body)
    seen, failed = json.loads(out)
    return seen, failed


def test_every_with_scratch_dir_site_in_the_repo_enters():
    """Clause 4 measured at its cause, not by running other components' proofs (RULE 1):
    test_component_color, test_history_integrity and test_inspector failed with the
    context-manager TypeError because each holds ``with scratch_dir(<literal>) as d``. Each
    such site is collected by AST and its exact call is entered, in one dead process, through
    the door as it stands — so a door that cannot enter reds here.

    OVER A FIXTURE TREE (eb58a0fdac09). The live census read 1009 repo files and staled this
    seal on any edit anywhere; the live rule is held per component by build_inspector's
    ``every_with_scratch_dir_site_enters`` sieve (0f970c223920). The fixture holds the one
    shape the live census found (32 sites, measured 2026-12-03: one constant prefix), the
    shapes it must skip, and an offender — a keyword-free second literal the door cannot
    take — which must be named by file and line. Every file the census opens is recorded,
    and each must sit under the fixture root: the tooth reads no live file."""
    import io
    from cairn.tools.scratch.scratch import scratch_dir
    root = scratch_dir("with-site-fixture-")
    (root / "proofs").mkdir()
    (root / "proofs" / "test_sites.py").write_text(
        "from cairn.tools.scratch.scratch import scratch_dir\n"
        "PREFIX = 'fixture-named-'\n"
        "def test_it():\n"
        "    with scratch_dir('fixture-one-') as d:\n"
        "        pass\n"
        "    with scratch_dir('fixture-two-') as e:\n"
        "        pass\n"
        "    with scratch_dir(PREFIX) as f:\n"          # not constant: not a census site
        "        pass\n"
        "    g = scratch_dir('fixture-bare-call-')\n")  # not a with: not a census site

    opened = []
    real_open = io.open

    def _spy(file, *a, **k):
        opened.append(file)
        return real_open(file, *a, **k)

    io.open = _spy
    try:
        sites = _with_sites(root)
    finally:
        io.open = real_open
    assert opened, "the census opened nothing, so the read audit below measures nothing"
    outside = [str(f) for f in opened
               if not Path(f).resolve().is_relative_to(Path(root).resolve())]
    assert not outside, f"the census read files outside its fixture root: {outside[:5]}"

    assert sites == [("proofs/test_sites.py:4", "scratch_dir('fixture-one-')"),
                     ("proofs/test_sites.py:6", "scratch_dir('fixture-two-')")], sites
    seen, failed = _enter_each(sites)
    assert failed == [], f"a site the door can enter was named: {failed}"
    assert len(seen) == len(sites), (seen, sites)
    assert not [d for d in seen if Path(d).exists()], "a with-site's scratch outlived its process"

    # THE OFFENDER: a site the door cannot enter reds, named by file and line.
    (root / "proofs" / "test_offender.py").write_text(
        "from cairn.tools.scratch.scratch import scratch_dir\n"
        "with scratch_dir('fixture-a-', 'fixture-b-') as d:\n"
        "    pass\n")
    seen, failed = _enter_each(_with_sites(root))
    assert len(failed) == 1 and failed[0].startswith("proofs/test_offender.py:2: "), failed
    assert len(seen) == 2, seen


def test_a_bare_temp_dir_still_leaks_so_the_tooth_above_measures_something():
    body = ("import tempfile\n"
            f"print(tempfile.{_MK}(prefix='scratch-proof-vacuity-'))\n")
    path, _ = _in_a_dead_process(body)
    leaked = Path(path)
    assert leaked.exists(), (
        "a BARE mkdtemp no longer leaks — either the interpreter or the OS now cleans /tmp, "
        "and test_the_scratch_is_gone_once_the_process_is is therefore measuring nothing")
    leaked.rmdir()                              # this proof does not become the defect it seals


def test_a_sweep_that_cannot_sweep_is_loud_and_not_fatal():
    # Make the directory unremovable from inside: a child the sweep cannot unlink because
    # the parent it must unlink from is not writable. The run must still exit 0.
    body = ("import os\n"
            "from cairn.tools.scratch.scratch import scratch_dir\n"
            "d = scratch_dir('scratch-proof-stuck-')\n"
            "(d / 'child').mkdir()\n"
            "print(d)\n"
            "os.chmod(d, 0o500)\n"
            # chmod does not lock a directory on NTFS; an open handle does, and it stays
            # open through the atexit sweep because the interpreter closes it at teardown.
            "_held = open(d / 'child' / 'held', 'w')\n")
    path, stderr = _in_a_dead_process(body)     # returncode 0 is asserted in the helper
    stuck = Path(path)
    assert "could not remove" in stderr, \
        f"a failed sweep said NOTHING — the leak would be invisible again. stderr: {stderr!r}"
    assert path in stderr, f"the complaint does not name the directory it is about: {stderr!r}"
    stuck.chmod(0o700)                          # leave the box as we found it
    shutil.rmtree(stuck, ignore_errors=True)


def test_bare_temp_reach_names_a_bare_proof_and_not_a_routed_one():
    """b4d39f3610f3: the scan is the tool's public interface, so each component holds its own
    proofs to the door by calling it. A fixture root: one bare proof, one routed through the
    door, a comment, and a bare line outside proofs/ — only the bare proof's two live lines."""
    from cairn.tools.scratch import scratch as _s
    from cairn.tools.scratch.scratch import scratch_dir
    reach = getattr(_s, "bare_temp_reach", None)
    assert reach is not None, "cairn.tools.scratch.scratch publishes no bare_temp_reach"
    root = scratch_dir("bare-temp-reach-fixture-")
    (root / "proofs").mkdir()
    (root / "notproofs").mkdir()
    (root / "proofs" / "test_bare.py").write_text(
        f"import tempfile\nd = tempfile.{_MK}()\ne = tempfile.{_GT}()\n"
        f"# tempfile.{_MK}() in a comment\n")
    (root / "proofs" / "test_routed.py").write_text(
        "from cairn.tools.scratch.scratch import scratch_dir\nd = scratch_dir('x-')\n")
    (root / "notproofs" / "test_bare.py").write_text(f"import tempfile; tempfile.{_MK}()\n")
    got = reach(root)
    assert got == ["proofs/test_bare.py:2: d = tempfile.mkdtemp()",
                   "proofs/test_bare.py:3: e = tempfile.gettempdir()"], got



def test_bare_temp_reach_names_a_windows_relative_path_with_forward_slashes():
    """852b6b5fa4bd clause 1, ON EVERY HOST. On Windows ``relative_to`` answers a
    WindowsPath, whose str joins with a backslash, so a reach named ``proofs\\test_bare.py``
    and the whole-repo scan's posix own-file exemption missed it. On POSIX the two spellings
    are one, so a tooth that only reads the host's own paths cannot tell the fix from its
    absence there: the hollow on Linux read HOLLOW (measured 2026-11-14). So the scan is
    driven over a root whose relative paths are WINDOWS paths, the way 715d's proof fakes
    kernel32: what the scan prints for a Windows relative path is the claim."""
    from pathlib import PureWindowsPath
    from cairn.tools.scratch import scratch as _s
    from cairn.tools.scratch.scratch import scratch_dir

    class _WindowsRelative(type(Path())):
        def relative_to(self, *a, **k):
            return PureWindowsPath(*super().relative_to(*a, **k).parts)

    root = scratch_dir("bare-temp-reach-windows-fixture-")
    (root / "proofs").mkdir()
    (root / "proofs" / "test_bare.py").write_text(f"import tempfile\nd = tempfile.{_MK}()\n")
    saved = _s.Path
    _s.Path = _WindowsRelative
    try:
        got = _s.bare_temp_reach(root)
    finally:
        _s.Path = saved
    assert got == ["proofs/test_bare.py:2: d = tempfile.mkdtemp()"], (
        f"a Windows relative path is named with its host's separator, so a posix-spelled "
        f"exemption cannot match it: {got}")


_STRING_TEMPLATE = [
    '"""A docstring naming tempfile.@MK is prose."""',
    "import subprocess, sys, tempfile",
    "SUBJECT = '''",
    "import tempfile",
    "d = tempfile.@MK()",
    "'''",
    "measured = [",
    "    \"probe = tempfile.@MK(prefix='x')\\n\",",
    "    \"ls\",",
    "]",
    "def go(p):",
    "    p.write_text(SUBJECT)",
    "    subprocess.run([sys.executable, str(p)])",
    "subprocess.run([sys.executable, \"-c\", \"import tempfile; print(tempfile.@GT())\"])",
    "for command in measured:",
    "    assert gate.verdict(command) is None, f\"a bare @MK is judged, not run: {command!r}\"",
    "e = tempfile.@GT()",
]
_STRING_FIXTURE = [ln.replace("@MK", _MK).replace("@GT", _GT) for ln in _STRING_TEMPLATE]


def test_bare_temp_reach_names_a_string_only_where_it_runs():
    """b563bf636e5d: a temp-directory call held in a STRING is a reach only where the string
    runs. 008baf08f4d8 was real: a child script's text, written to a file the proof then ran.
    bin/proofs/test_delete_gate.py:187 was not: a measured shell command the delete gate only
    judges (measured 2026-11-23, its one consumer is gate.verdict, and deletegate runs nothing
    it is given). The fixture holds both shapes beside the other strings that run nowhere (a
    docstring, an assert message) and one bare call; the scan names exactly the string written
    to a file that is run (line 5), the string handed to subprocess (line 14) and the bare call
    (line 17). EXACT equality, so a scan that grows blind to a running string reds here as
    surely as one that still reads data."""
    from cairn.tools.scratch.scratch import bare_temp_reach, scratch_dir
    root = scratch_dir("bare-temp-reach-string-fixture-")
    (root / "proofs").mkdir()
    (root / "proofs" / "test_strings.py").write_text("\n".join(_STRING_FIXTURE) + "\n")
    got = bare_temp_reach(root)
    assert got == ["proofs/test_strings.py:5: d = tempfile.mkdtemp()",
                   "proofs/test_strings.py:14: " + _STRING_FIXTURE[13],
                   "proofs/test_strings.py:17: e = tempfile.gettempdir()"], got


def test_a_sweep_a_windows_handle_holds_is_loud_and_not_fatal():
    """852b6b5fa4bd clause 2, ON EVERY HOST. On NTFS an open handle, not a mode bit, keeps
    a directory: rmtree's error hook gets [WinError 32], the read-only retry raises it again,
    and the sweep must say so naming the directory and must not raise. The Windows world is
    faked at the module's own os and shutil names (os.name 'nt', an rmtree that answers as
    NTFS does under a held handle), so the sweep's nt branch runs on any host."""
    import io
    import os
    import types
    from contextlib import redirect_stderr
    from cairn.tools.scratch import scratch as _s
    from cairn.tools.scratch.scratch import scratch_dir

    d = scratch_dir("scratch-proof-held-")
    held = d / "child"
    held.mkdir()
    win32 = PermissionError(13, "[WinError 32] The process cannot access the file because it "
                                "is being used by another process", str(held))
    calls = []

    def _held_rmdir(p):
        calls.append(str(p))
        raise win32

    def _ntfs_rmtree(path, onexc=None, **kw):
        assert onexc is not None, "the nt branch handed rmtree no error hook"
        onexc(_held_rmdir, str(held), win32)     # the hook's retry hits the same handle

    fake_os = types.SimpleNamespace(**{k: getattr(os, k) for k in dir(os) if not k.startswith("__")})
    fake_os.name = "nt"
    saved_os, saved_shutil = _s.os, _s.shutil
    _s.os, _s.shutil = fake_os, types.SimpleNamespace(rmtree=_ntfs_rmtree)
    err = io.StringIO()
    try:
        with redirect_stderr(err):
            _s._sweep(d)                          # must not raise
    finally:
        _s.os, _s.shutil = saved_os, saved_shutil
    stderr = err.getvalue()
    assert calls == [str(held)], f"the read-only retry never ran against the held entry: {calls}"
    assert "could not remove" in stderr, \
        f"a sweep a handle held said NOTHING, so the leak would be invisible again: {stderr!r}"
    assert str(d) in stderr, f"the complaint does not name the directory it is about: {stderr!r}"

def test_a_worktree_is_made_even_when_the_caller_lives_inside_a_git_hook():
    """THE TOOTH THAT WOULD HAVE CAUGHT IT, and it is written from a measurement rather than
    from foresight: on 2026-09-09 ``test_hollow.py``'s STANDING SEAL was found red — nine
    teeth failed in 0.75s, every one of them a tooth that makes a worktree — and the record's
    caller was ``cairn test --reseal``, which the pre-commit hook fires on every commit.

    Git exports ``GIT_DIR`` and ``GIT_INDEX_FILE`` into every hook it runs. The hook runs the
    reseal door, the door runs each proof as a subprocess, and the subprocess inherits them —
    so ``git worktree add`` was asked to work in the repository the COMMIT meant, not the one
    the argument named. ``git -C <root>`` is no defence: GIT_DIR outranks it.

    WHY A RED SEAL IS WORSE THAN A FAILED RUN, which is the reason this tooth exists at all:
    the reseal door does four things with a red — replaces the standing record, bounds a
    repair to the proof's current bytes, opens a ladder, files a trouble. So a commit that
    staged the right file replaced a GREEN seal with a RED one and demanded repair of a proof
    that was never broken. The machinery built to protect the record wrote the contradiction
    into it (Law 7).

    ASSERTED THROUGH THE ENVIRONMENT, not through ``_git_env`` directly, because the thing
    that must hold is that a worktree HAPPENS under a hook's environment — reading the
    scrubber's return value would pass just as happily if nothing ever called it."""
    import os
    import subprocess as sp
    from cairn.tools.scratch.scratch import scratch_worktree

    head = sp.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                  capture_output=True, text=True).stdout.strip()
    # EXACTLY WHAT GIT EXPORTS, measured rather than assumed — and the first version of this
    # tooth got it wrong in the direction that passes. It set an ABSOLUTE ``GIT_DIR``, which
    # git honours happily, so the tooth went green against the unfixed door. Running a real
    # commit against a scratch repo whose hook dumps ``env | grep ^GIT_`` shows git sets
    # ``GIT_INDEX_FILE=.git/index`` — RELATIVE — and ``GIT_PREFIX=``, and does not set
    # ``GIT_DIR`` at all. The relative path is the whole defect: it resolves against whatever
    # directory the child happens to be in, which is not the one the hook was standing in.
    hooked = dict(os.environ, GIT_INDEX_FILE=".git/index", GIT_PREFIX="")
    body = (f"import os\nos.environ.update({hooked!r})\n"
            "from cairn.tools.scratch.scratch import scratch_worktree\n"
            f"wt = scratch_worktree({head!r}, repo_root={str(REPO)!r})\n"
            "assert (wt / 'cairn' / 'tools' / 'scratch' / 'scratch.py').is_file(), wt\n"
            "print(wt)\n")
    path, stderr = _in_a_dead_process(body)
    assert path, stderr

    # AND THE REGISTRATION WENT WITH IT. A hook environment that produced a worktree the
    # sweep could not deregister would trade a loud failure for a quiet leak.
    listed = sp.run(["git", "-C", str(REPO), "worktree", "list"],
                    capture_output=True, text=True).stdout
    assert path not in listed, (
        f"the worktree made under a hook environment is still registered: {path}")
    return True


def _main() -> int:
    checks = [
        test_the_scratch_is_gone_once_the_process_is,
        test_a_bare_temp_dir_still_leaks_so_the_tooth_above_measures_something,
        test_a_sweep_that_cannot_sweep_is_loud_and_not_fatal,
        test_bare_temp_reach_names_a_bare_proof_and_not_a_routed_one,
        test_bare_temp_reach_names_a_windows_relative_path_with_forward_slashes,
        test_bare_temp_reach_names_a_string_only_where_it_runs,
        test_a_sweep_a_windows_handle_holds_is_loud_and_not_fatal,
        test_a_worktree_is_made_even_when_the_caller_lives_inside_a_git_hook,
        test_a_with_block_holds_the_scratch,
        test_every_with_scratch_dir_site_in_the_repo_enters,
    ]
    # EVERY TOOTH RUNS AND REPORTS ITSELF. A loop that stopped at the first failure printed
    # nothing when the hollow reading took scratch.py away, and the hollow could not tell a
    # red from a proof that never ran (UNRAN, ticket e038544a9b60).
    failed = 0
    for check in checks:
        try:
            check()
        except Exception as e:  # noqa: BLE001 — a tooth's crash is that tooth's red
            failed += 1
            print(f"  FAIL  {check.__name__}: {type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}")
            continue
        print(f"  PASS  {check.__name__}")
    if failed:
        print(f"red — scratch: {failed} of {len(checks)} teeth failed")
        return 1
    print("green — scratch: a proof's throwaway directory cannot outlive the run, "
          "and the scans that hold every proof to the door read what they claim to")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
