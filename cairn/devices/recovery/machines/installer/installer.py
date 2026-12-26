"""The installer machine: a projection over host-seam intentions.

Walks CairnCommons/intentions-not-beside-code/ for node_class: host-seam
intentions, reads their apply/verify, runs verify-first (idempotent),
offers each applicable one through ask_user, and reports results.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from cairn.tools.base.address import ROOTS
from cairn.tools.base.diagnostic import DiagnosticBase
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs

DEFAULT_INTENTIONS_DIR = ROOTS["commons"] / "intentions-not-beside-code"

ASK_USER = Path(__file__).parent / "ask_user.sh"


def gather_host_seams(intentions_dir: Path) -> list[dict]:
    """Discover host-seam intentions from the corpus."""
    seams = []
    for f in sorted(intentions_dir.iterdir()):
        if f.suffix != ".json" or f.name.startswith("_"):
            continue
        try:
            data = json.loads(f.read_text())
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(data, dict):
            continue
        if data.get("node_class") == "host-seam":
            seams.append(data)
    return seams


def bash_exe() -> str:
    """The bash to spawn. Measured 2026-11-12: on Windows a bare "bash" handed to CreateProcess resolves to
    the System32 bash.exe (the WSL launcher), which strips the backslashes from a Windows path
    (rc 127); shutil.which answers the PATH-first bash (Git's). Elsewhere it is plain "bash"."""
    return shutil.which("bash") or "bash"


def run_verify(seam: dict) -> tuple[bool, str]:
    """Run a seam's verify.command.  Returns (passed, output)."""
    verify = seam.get("verify", {})
    cmd = verify.get("command")
    if not cmd:
        return False, "no verify command declared"
    try:
        result = subprocess.run(
            [bash_exe(), "-c", cmd],
            capture_output=True, text=True, timeout=30, **windowless_kwargs()
        )
        output = result.stdout.strip() or result.stderr.strip()
        return result.returncode == 0, output
    except subprocess.TimeoutExpired:
        return False, "verify timed out (30s)"
    except OSError as exc:
        return False, str(exc)


def present_apply(seam: dict) -> list[tuple[str, str]]:
    """Extract numbered apply steps, skipping note/optional."""
    apply_block = seam.get("apply", {})
    steps = []
    for key in sorted(apply_block):
        if key in ("note", "optional"):
            continue
        steps.append((key, apply_block[key]))
    return steps


def _ask_interactive(question: str) -> bool:
    if not sys.stdin.isatty():
        return False
    print(f"\n{question} [Y/N] ", end="", flush=True)
    answer = input().strip().upper()
    return answer in ("Y", "YES")


HOME_VAR = "CAIRN_HOME_HOST"
SHELL_RC = Path(os.path.expanduser("~/.bashrc"))


def _ask_text(question: str) -> str | None:
    if not sys.stdin.isatty():
        return None
    print(f"\n{question} ", end="", flush=True)
    return input().strip()


def ask_cairn_home(
    *,
    rc: Path | None = None,
    dry_run: bool = False,
    ask_text_fn: object = None,
    hostname: str | None = None,
) -> dict:
    """Outline 7.3.7.4: is this box a cairn home, or which home does it attach to?

    The answer is CAIRN_HOME_HOST, beside CAIRN_ROOT and CAIRN_RUNTIME in the shell rc
    (on Windows a user environment variable, set with setx, so every shell sees it):
    the home box's name, the same value on every box of the install (the home writes
    its own hostname). superclaude reads it to start the web server on the home only.
    """
    windows = os.name == "nt" and rc is None
    rc = rc or SHELL_RC
    line_start = f"export {HOME_VAR}="
    have = os.environ.get(HOME_VAR, "")
    if not have and windows:   # a user env var: every shell sees it (PowerShell, cmd, Git Bash)
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                have = winreg.QueryValueEx(k, HOME_VAR)[0]
        except OSError:
            pass
    if not have and not windows and rc.exists():
        for ln in rc.read_text(errors="replace").splitlines():
            if ln.strip().startswith(line_start):
                have = ln.strip()[len(line_start):].strip("'\"")
    if have:
        return {"id": "cairn-home", "status": "already_applied", "detail": f"{HOME_VAR}={have}",
                "home": have}
    if dry_run:
        return {"id": "cairn-home", "status": "offered",
                "detail": "ask: is this a cairn home, or which home does it attach to?"}
    ask = ask_text_fn if callable(ask_text_fn) else _ask_text
    from cairn.devices.system_rackmount.tools.host.host import host_name  # the system device names the box (6.6.3.7)
    me = hostname or host_name()
    yn = ask(f"Is this box ({me}) a cairn home? [y/n]")
    if yn is None:
        return {"id": "cairn-home", "status": "skipped", "detail": "no terminal to ask on"}
    if yn.strip().lower() in ("y", "yes"):
        home = me
    elif yn.strip().lower() in ("n", "no"):
        home = (ask("Then what's the hostname or IP of the cairn home this box should attach to?")
                or "").strip()
        if not home:
            return {"id": "cairn-home", "status": "skipped", "detail": "no home named"}
    else:
        return {"id": "cairn-home", "status": "skipped", "detail": f"expected y or n, got {yn!r}"}
    if windows:
        r = subprocess.run(["setx", HOME_VAR, home], capture_output=True, text=True, **windowless_kwargs())
        if r.returncode:
            return {"id": "cairn-home", "status": "failed",
                    "detail": f"RED: setx {HOME_VAR} failed: {r.stderr.strip() or r.stdout.strip()}"}
        return {"id": "cairn-home", "status": "applied",
                "detail": f"{HOME_VAR}={home} set for this user (setx); new shells see it",
                "home": home}
    with rc.open("a") as f:
        f.write(f"\n{line_start}{home}   # the cairn home box (cairn install, outline 7.3.7.4)\n")
    return {"id": "cairn-home", "status": "applied", "detail": f"{HOME_VAR}={home} written to {rc}",
            "home": home}


def ask_box_identity(
    *,
    home: str | None = None,
    dry_run: bool = False,
    ask_text_fn: object = None,
    hostname: str | None = None,
    tls_dir: Path | None = None,
    port: int | None = None,
    first_contact_fn: object = None,
) -> dict:
    """Ticket 5183005fa134: the box's own TLS identity, and the fingerprint exchange — the
    one setup step pinned TLS adds, so it rides cairn install beside the cairn-home question.

    Every box: make ``<bus home>/tls/box.key`` + ``box.crt`` once (openssl), named by its
    hostname. An ATTACHING box (``home`` names another box): first contact with the home's
    bus — pin its certificate, leave this box's as an ask there, and print both fingerprints
    for the two operators to compare. The HOME: show each held ask and ask accept or decline.
    """
    from cairn.tools.bus_client import remote, tls

    d = Path(tls_dir) if tls_dir is not None else remote.tls_dir()
    from cairn.devices.system_rackmount.tools.host.host import host_name  # the system device names the box (6.6.3.7)
    me = (hostname or host_name()).split(".")[0]
    home = (home if home is not None else os.environ.get(HOME_VAR, "")).strip()
    attaching = bool(home) and home.split(".")[0].lower() != me.lower()
    if dry_run:
        return {"id": "box-identity", "status": "offered" if not tls.has_identity(d) else
                "already_applied", "detail": f"the box identity at {d}"
                + (f"; first contact with {home}" if attaching else "; the home's held asks")}
    try:
        made = not tls.has_identity(d)
        fp = tls.make_identity(d, me)
    except (OSError, RuntimeError, ValueError) as exc:
        return {"id": "box-identity", "status": "failed", "detail": f"RED: {exc}"}
    said = [f"{'made' if made else 'have'} {me} {fp}"]
    if attaching:
        host = home.split(".")[0]
        if host in tls.known(d):
            return {"id": "box-identity", "status": "already_applied",
                    "detail": f"{said[0]}; {host} pinned {tls.known(d)[host]}"}
        contact = first_contact_fn if callable(first_contact_fn) else tls.first_contact
        try:
            got = contact(d, home, port or tls.lan_port())
        except (OSError, ValueError) as exc:
            return {"id": "box-identity", "status": "failed",
                    "detail": f"RED: {said[0]}; first contact with {home} failed: "
                              f"{type(exc).__name__}: {exc}"}
        print(f"\n  pinned {got['home']}: {got['home_fingerprint']}\n"
              f"  this box {me}:  {got['mine']}\n"
              f"  compare both on {got['home']} (cairn install there accepts this box)")
        return {"id": "box-identity", "status": "applied",
                "detail": f"{said[0]}; pinned {got['home']} {got['home_fingerprint']}; "
                          f"ask held there: {got['reply']}"}
    pending = tls.asks(d)
    if not pending:
        return {"id": "box-identity", "status": "applied" if made else "already_applied",
                "detail": f"{said[0]}; {len(tls.known(d))} pinned, no asks"}
    ask = ask_text_fn if callable(ask_text_fn) else _ask_text
    for name, afp in pending.items():
        yn = ask(f"Box {name} asks to join, fingerprint {afp}. Accept? [y/n]")
        if yn is None:
            said.append(f"{name} left waiting (no terminal)")
        elif yn.strip().lower() in ("y", "yes"):
            tls.accept(d, name)
            said.append(f"accepted {name}")
        elif yn.strip().lower() in ("n", "no"):
            tls.decline(d, name)
            said.append(f"declined {name}")
        else:
            said.append(f"{name} left waiting (expected y or n, got {yn!r})")
    return {"id": "box-identity", "status": "applied", "detail": "; ".join(said)}


MERGE_DRIVER = "cairn-journal"
_REPO = Path(__file__).resolve().parents[5]


def _driver_fault(root: Path) -> str | None:
    """Why this repo's journal merge driver is not good, or None when it is.

    Good = the string `cairn artifact install-merge-driver` writes, still true of this box:
    PYTHONPATH names this checkout, the interpreter exists, and it runs the merge-journal
    verb. A rebuilt venv or a moved checkout leaves a string that names what is gone."""
    got = subprocess.run(["git", "-C", str(root), "config", "--get", f"merge.{MERGE_DRIVER}.driver"],
                         capture_output=True, text=True, **windowless_kwargs())
    drv = got.stdout.strip()
    if not drv:
        return "not configured"
    import shlex
    try:
        words = shlex.split(drv)
    except ValueError as exc:
        return f"unreadable ({exc}): {drv}"
    if len(words) < 2 or not words[0].startswith("PYTHONPATH="):
        return f"not the artifact tool's driver: {drv}"
    if Path(words[0][len("PYTHONPATH="):]).resolve() != _REPO:
        return f"points at another checkout ({words[0]}), not {_REPO}"
    if not Path(words[1]).exists():
        return f"its interpreter {words[1]} does not exist (venv rebuilt or moved)"
    if not {"-m", "cairn.tools.artifact", "merge-journal"} <= set(words):
        return f"does not run cairn.tools.artifact merge-journal: {drv}"
    return None


def ensure_journal_merge_driver(*, roots: dict | None = None, dry_run: bool = False) -> dict:
    """Ticket 7cfbc64b2a67: every repo root on the box merges .artifact-journal.jsonl with the
    cairn-journal driver (ticket b7d2e05a1c93), so two sessions' journals meet re-linked.

    The driver lives in .git/config, which git does not carry, so it is a host change and
    goes through here (outline 6.3.5). The tracked .gitattributes line names it on every
    clone, and without the config git silently uses its text merge, which forks the chain.
    It is laid through the artifact tool's own verb (its public interface, RULE 1). No
    question is asked: a local git config is benign, as box-identity makes keys unasked."""
    if roots is None:
        from cairn.tools.artifact.artifact import roots as artifact_roots
        roots = artifact_roots()
    sid = "journal-merge-driver"
    skipped, bad, good = [], {}, []
    for name, d in roots.items():
        d = Path(d)
        if not (d / ".git").exists():
            skipped.append(f"{name} skipped ({d} is not a git repository)")
            continue
        fault = _driver_fault(d)
        if fault:
            bad[name] = (d, fault)
        else:
            good.append(name)
    tail = "".join(f"; {s}" for s in skipped)
    if not bad:
        return {"id": sid, "status": "already_applied",
                "detail": f"driver good in {', '.join(good) or 'no repo'}{tail}"}
    if dry_run:
        return {"id": sid, "status": "offered",
                "detail": "; ".join(f"{n}: {f}" for n, (_, f) in bad.items()) + tail}
    env = dict(os.environ, PYTHONPATH=str(_REPO))
    for name, (d, fault) in bad.items():
        r = subprocess.run([sys.executable, "-m", "cairn.tools.artifact", "install-merge-driver", str(d)],
                           capture_output=True, text=True, cwd=str(_REPO), env=env, **windowless_kwargs())
        after = _driver_fault(d)
        if r.returncode or after:
            return {"id": sid, "status": "failed",
                    "detail": f"RED: {name} ({d}) was {fault}; install-merge-driver exited "
                              f"{r.returncode}: {(r.stderr or r.stdout).strip()}; now {after or 'good'}"}
    return {"id": sid, "status": "applied",
            "detail": "laid in " + ", ".join(f"{n} (was {f})" for n, (_, f) in bad.items())
                      + (f"; already good in {', '.join(good)}" if good else "") + tail}


_HOOK_SOURCES = {"cairn": Path("cairn/devices/tester/hooks/pre-commit"),
                 "CairnCommons": Path("cairn/tools/artifact/hooks/pre-commit")}
_HOOK_INSTALLERS = {"cairn": ["-m", "cairn.devices.tester.cli", "--reseal-install"],
                    "CairnCommons": ["-m", "cairn.tools.artifact", "install-hook", "CairnCommons"]}


def _hook_fault(name: str, root: Path, code: Path) -> str | None:
    """Why ``root``'s pre-commit is not the one its tracked installer writes, or None when it is.

    Read only: the tester's installer writes its source as LF text, the artifact tool's copies its
    source's bytes, so each is compared against what that installer would lay."""
    got = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute",
                          "--git-common-dir"], capture_output=True, text=True, **windowless_kwargs())
    hook = Path(got.stdout.strip()) / "hooks" / "pre-commit"
    src = code / _HOOK_SOURCES[name]
    want = (src.read_text(encoding="utf-8").encode("utf-8") if name == "cairn" else src.read_bytes())
    if not hook.exists():
        return "absent"
    if hook.read_bytes() != want:
        return f"{hook} is not {src}'s bytes"
    return None


def ensure_hooks(*, roots: dict | None = None, dry_run: bool = False) -> dict:
    """Ticket c140dfc35d09: the cairn checkout carries the tester's pre-commit and CairnCommons the
    artifact tool's, so the artifact check runs at every commit and a crossing commit carries the
    journal lines of the records it commits (the hook stages them; ticket 380b2d99901d).

    A hook lives in .git/hooks, which git does not carry, so it is a host change (outline 6.3.5).
    Each is laid through its own tool's entry point (RULE 1), run from the cairn root's own code
    so a scratch pair stays self-contained; this step never writes hook bytes itself. A hook that
    is somebody else's is refused by its installer (Law 6) and reads RED here. No question is
    asked, as for the merge driver; every platform gets it (outline 6.3.5.1)."""
    if roots is None:
        from cairn.tools.artifact.artifact import roots as artifact_roots
        roots = artifact_roots()
    roots = {k: Path(v) for k, v in roots.items()}
    sid = "pre-commit-hooks"
    code = roots.get("cairn", _REPO)
    skipped, bad, good = [], {}, []
    for name, d in roots.items():
        if name not in _HOOK_SOURCES:
            continue
        if not (d / ".git").exists():
            skipped.append(f"{name} skipped ({d} is not a git repository)")
            continue
        fault = _hook_fault(name, d, code)
        if fault:
            bad[name] = (d, fault)
        else:
            good.append(name)
    tail = "".join(f"; {s}" for s in skipped)
    if not bad:
        return {"id": sid, "status": "already_applied",
                "detail": f"hook good in {', '.join(good) or 'no repo'}{tail}"}
    if dry_run:
        return {"id": sid, "status": "offered",
                "detail": "; ".join(f"{n}: {f}" for n, (_, f) in bad.items()) + tail}
    env = dict(os.environ, PYTHONPATH=str(code),
               CAIRN_ARTIFACT_ROOTS=json.dumps({k: str(v) for k, v in roots.items()}))
    for name, (d, fault) in bad.items():
        r = subprocess.run([sys.executable, *_HOOK_INSTALLERS[name]], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=str(code), env=env,
                           **windowless_kwargs())
        after = _hook_fault(name, d, code)
        if r.returncode or after:
            return {"id": sid, "status": "failed",
                    "detail": f"RED: {name} ({d}) was {fault}; its installer exited {r.returncode}: "
                              f"{(r.stderr or r.stdout).strip()}; now {after or 'good'}"}
    return {"id": sid, "status": "applied",
            "detail": "laid in " + ", ".join(f"{n} (was {f})" for n, (_, f) in bad.items())
                      + (f"; already good in {', '.join(good)}" if good else "") + tail}


def _is_link(p: Path) -> bool:
    """A symlink, or a Windows directory junction (os.path.islink reads False for one)."""
    isj = getattr(os.path, "isjunction", None)
    return os.path.islink(p) or bool(isj and isj(p))


def _make_link(target: Path, at: Path) -> None:
    if os.name == "nt":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(at), str(target)],
                           capture_output=True, text=True, **windowless_kwargs())
        if r.returncode:
            raise OSError(f"mklink /J exited {r.returncode}: {(r.stderr or r.stdout).strip()}")
    else:
        os.symlink(target, at, target_is_directory=True)


def _drop_link(at: Path) -> None:
    if os.path.islink(at):
        os.unlink(at)
    else:
        os.rmdir(at)  # a junction: rmdir removes the link, never the target's contents


def ensure_skill_links(*, skills_src: Path | None = None, skills_root: Path | None = None,
                       link=None, dry_run: bool = False) -> dict:
    """Ticket 53e7979f76e7: ~/.claude/skills/<s> links to <this checkout>/skills/<s> for every
    Cairn skill (a skills/<s>/ holding SKILL.md), so a fresh box can fire /idea, /intent,
    /sorted and /sail. Measured 2026-11-12: akienasus had none of 15, akiendell none of 16.

    The skills root is $CLAUDE_CONFIG_DIR/skills if set, else ~/.claude/skills. A correct link
    is left alone; a link elsewhere is re-pointed; a dangling link into a skills/ dir is
    removed; a same-named real directory is RED and never touched (it is someone's work).
    A symlink on POSIX, a directory junction on Windows (no admin needed). `link(target, at)`
    is injectable so the proof drives it over scratch dirs."""
    sid = "skill-links"
    src = Path(skills_src) if skills_src else _REPO / "skills"
    if skills_root is None:
        base = os.environ.get("CLAUDE_CONFIG_DIR")
        skills_root = (Path(base) if base else Path.home() / ".claude") / "skills"
    root = Path(skills_root)
    link = link or _make_link
    names = sorted(d.name for d in src.iterdir() if d.is_dir() and (d / "SKILL.md").is_file())
    make, repoint, red, good, dangling = [], [], [], [], []
    for n in names:
        at, target = root / n, (src / n).resolve()
        if _is_link(at):
            (good if at.resolve() == target else repoint).append(n)
        elif at.exists():
            red.append(n)
        else:
            make.append(n)
    if root.is_dir():
        for at in sorted(root.iterdir()):
            if at.name in names or not _is_link(at) or at.exists():
                continue
            if Path(os.readlink(at)).parent.name == "skills":
                dangling.append(at.name)
    acts = [(done, would, ns) for done, would, ns in (
        ("made", "would make", make), ("re-pointed", "would re-point", repoint),
        ("removed dangling", "would remove dangling", dangling)) if ns]
    reds = [f"RED: {root / n} is a real directory, not a link; left untouched" for n in red]
    if not acts:
        if reds:
            return {"id": sid, "status": "failed", "detail": "; ".join(reds)}
        return {"id": sid, "status": "already_applied",
                "detail": f"{len(good)} skill link(s) good in {root}"}
    if dry_run:
        return {"id": sid, "status": "failed" if reds else "offered",
                "detail": "; ".join(reds + [f"{w} {', '.join(ns)}" for _, w, ns in acts])}
    root.mkdir(parents=True, exist_ok=True)
    for n in dangling + repoint:
        _drop_link(root / n)
    for n in repoint + make:
        link((src / n).resolve(), root / n)
    wrong = [n for n in repoint + make if (root / n).resolve() != (src / n).resolve()]
    if wrong:
        reds.append(f"RED: {', '.join(wrong)} do not resolve to {src} after linking")
    return {"id": sid, "status": "failed" if reds else "applied",
            "detail": "; ".join(reds + [f"{d} {', '.join(ns)}" for d, _, ns in acts]) + f" (in {root})"}


class _WindowsUserPath(DiagnosticBase):
    """The user Path as the registry holds it: HKCU\\Environment, unexpanded (REG_EXPAND_SZ keeps
    %VARS% as written). Writing broadcasts WM_SETTINGCHANGE so new shells read it without a logoff.
    Never setx: it truncates the value at 1024 characters (ticket ad8e5ed24426)."""

    def read(self) -> str | None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                return winreg.QueryValueEx(k, "Path")[0]
        except FileNotFoundError:
            return None

    def write(self, value: str) -> None:
        import ctypes
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "Path", 0, winreg.REG_EXPAND_SZ, value)
        result = ctypes.c_size_t()
        # HWND_BROADCAST, WM_SETTINGCHANGE, SMTO_ABORTIFHUNG, 5 s: a hung window cannot hold install.
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000,
                                                 ctypes.byref(result))


def _path_key(entry: str) -> str:
    return entry.strip().rstrip("\\").casefold()


def ensure_bin_on_path(*, dry_run: bool = False, bin_dir: str | Path | None = None,
                       user_path: object = None, os_name: str | None = None) -> dict:
    """Ticket ad8e5ed24426: on Windows the checkout's bin is on the user Path once, so typing
    `cairn` in any new shell resolves to bin\\cairn.cmd (outline 5.4.3.8.1).

    Measured 2026-12-25 on akienyoga9i: bin was on no Path, and bare `cairn` did not resolve.
    The user Path is read and written through `user_path` (read() -> str | None, write(str));
    the default is the registry. An entry that already names bin, in any case and with or without
    a trailing backslash, leaves the value untouched; otherwise bin is appended and nothing else
    changes, however long the value is. Off Windows this step does not apply (Linux PATH is
    outside the ticket)."""
    sid = "bin-on-path"
    if (os_name or os.name) != "nt":
        return {"id": sid, "status": "not_applicable", "detail": "the user Path step is Windows only"}
    bin_dir = str(bin_dir or _REPO / "bin")
    store = user_path if user_path is not None else _WindowsUserPath()
    have = store.read() or ""
    if any(_path_key(e) == _path_key(bin_dir) for e in have.split(";") if e.strip()):
        return {"id": sid, "status": "already_applied", "detail": f"{bin_dir} is on the user Path"}
    if dry_run:
        return {"id": sid, "status": "offered", "detail": f"append {bin_dir} to the user Path"}
    store.write(have + bin_dir if not have or have.endswith(";") else have + ";" + bin_dir)
    return {"id": sid, "status": "applied",
            "detail": f"{bin_dir} appended to the user Path ({len(have)} characters kept); new shells see it"}


def _venv_exe(venv: Path, name: str) -> Path:
    """The venv's own `name` on this OS: Scripts/<name>.exe on Windows, bin/<name> elsewhere."""
    if (venv / "Scripts").is_dir():
        return venv / "Scripts" / f"{name}.exe"
    return venv / "bin" / name


def _extra_modules(repo: Path, extra: str) -> list[str]:
    """Import names of pyproject's [project.optional-dependencies].<extra>, specifiers stripped."""
    import re
    import tomllib
    doc = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))
    reqs = doc.get("project", {}).get("optional-dependencies", {}).get(extra, [])
    names = [m.group(0).replace("-", "_") for r in reqs if (m := re.match(r"[A-Za-z0-9_.-]+", r.strip()))]
    return names


def _dev_extra_modules(repo: Path) -> list[str]:
    """Import names of pyproject's [project.optional-dependencies].dev, specifiers stripped."""
    return _extra_modules(repo, "dev")


def _ensure_extra(extra: str, sid: str, *, dry_run: bool, venv: Path | None, repo: Path | None,
                  run) -> dict:
    """The venv imports every name in pyproject's `extra`, or the editable checkout is installed with
    [extra] through the venv's own pip and measured again. Offered, never installed, on a dry run."""
    venv = Path(venv) if venv else ROOTS["instance"] / "venv"
    repo = Path(repo) if repo else _REPO
    try:
        wanted = _extra_modules(repo, extra)
    except (OSError, ValueError) as exc:
        return {"id": sid, "status": "failed",
                "detail": f"RED: cannot read the {extra} extra from {repo / 'pyproject.toml'}: {exc}"}
    py = _venv_exe(venv, "python")

    def missing() -> list[str]:
        return [m for m in wanted if run([str(py), "-c", f"import {m}"], capture_output=True, text=True).returncode]

    lacking = missing()
    if not lacking:
        return {"id": sid, "status": "already_applied", "detail": f"{venv} imports {', '.join(wanted)}"}
    if dry_run:
        return {"id": sid, "status": "offered", "detail": f"{venv} cannot import: {', '.join(lacking)}"}
    pip = _venv_exe(venv, "pip")
    r = run([str(pip), "install", "--editable", f"{repo}[{extra}]"], capture_output=True, text=True)
    after = missing()
    if r.returncode or after:
        return {"id": sid, "status": "failed",
                "detail": f"RED: {venv} could not import {', '.join(lacking)}; pip install --editable "
                          f"'{repo}[{extra}]' exited {r.returncode}: {(r.stderr or r.stdout or '').strip()[-300:]}; "
                          f"still missing: {', '.join(after) or 'none'}"}
    return {"id": sid, "status": "applied", "detail": f"installed {repo}[{extra}]; was missing {', '.join(lacking)}"}


def ensure_dev_extra(*, dry_run: bool = False, venv: Path | None = None, repo: Path | None = None,
                     run=subprocess.run) -> dict:
    """Ticket b3ecebdf9695: every box's ~/.cairn/venv carries pyproject's dev extra.

    A venv that cannot import pytest cannot run `cairn test`, so it proves nothing (measured
    2026-11-12 on akienasus). Each dev-extra name is asked of the venv's own python; a missing one
    is offered on a dry run, and otherwise the editable checkout is installed with [dev] through
    the venv's own pip and measured again. `run` is the one seam to the OS, so a proof can hand
    it a recording stub."""
    return _ensure_extra("dev", "dev_extra", dry_run=dry_run, venv=venv, repo=repo, run=run)


def ensure_web_extra(*, dry_run: bool = False, venv: Path | None = None, repo: Path | None = None,
                     run=subprocess.run) -> dict:
    """Ticket f3b7c7a87980: a venv whose rack declares the web server carries pyproject's web extra.

    Measured 2026-12-24 on akienlivingroom: no install path installed [web], so uvicorn was absent
    and web_server's listener died on import while the pulse respawned it. The rack is read
    through the rack tool's public rack_ids (RULE 1): with no cairn/devices/web_server/ there is
    nothing to carry and the venv is asked nothing. The floor stays bare (337eeca6a); this
    step rides `cairn install`."""
    from cairn.tools.rack.rack import rack_ids
    root = Path(repo) if repo else _REPO
    if "web_server" not in rack_ids(root):
        return {"id": "web_extra", "status": "not_applicable",
                "detail": f"no cairn/devices/web_server/ in {root}"}
    return _ensure_extra("web", "web_extra", dry_run=dry_run, venv=venv, repo=repo, run=run)


def check_spawn_interpreter(*, dry_run: bool = False, run=subprocess.run, python: str | None = None,
                            caller_prefix: str | None = None) -> dict:
    """Ticket 404f193284ac: the interpreter a background child is spawned with shares its caller's prefix.

    background_python() once named the base interpreter and a child died at `import psycopg2`
    (measured 2026-11-12). The spawn interpreter is asked for its sys.prefix and compared with the
    caller's. The installer cannot change which interpreter a caller spawns, so a mismatch is
    offered on a dry run and a named failure otherwise. `run`, `python` and `caller_prefix` are the
    seams a proof injects."""
    from cairn.tools.windowless_spawn.windowless_spawn import background_python
    sid = "spawn_interpreter"
    py = python or background_python()
    mine = caller_prefix or sys.prefix
    r = run([py, "-c", "import sys; print(sys.prefix)"], capture_output=True, text=True)
    if r.returncode:
        return {"id": sid, "status": "failed",
                "detail": f"RED: the spawn interpreter {py} exited {r.returncode}: {(r.stderr or r.stdout or '').strip()[-300:]}"}
    theirs = (r.stdout or "").strip()
    if Path(theirs) == Path(mine):
        return {"id": sid, "status": "already_applied", "detail": f"{py} reports the caller's prefix {mine}"}
    detail = f"the spawn interpreter {py} reports prefix {theirs}; its caller's prefix is {mine}"
    return {"id": sid, "status": "offered" if dry_run else "failed", "detail": detail}


def install(
    *,
    intentions_dir: Path | None = None,
    dry_run: bool = False,
    ask_fn: object = None,
    box_platform: str | None = None,
) -> list[dict]:
    """Run the installer projection. `box_platform` (default sys.platform) is what a seam's `platforms`
    is judged against; a proof passes one so it holds on every box.

    Returns a list of result dicts, each with: id, status, detail.
    Statuses: already_applied, not_applicable, offered, skipped, failed, applied.
    """
    d = intentions_dir or DEFAULT_INTENTIONS_DIR
    if not d.is_dir():
        # Law 7: an absent commons is a named result, not a traceback.
        return [{"id": "intentions-dir", "status": "failed",
                 "detail": f"RED: the intentions directory {d} does not exist — "
                           "clone CairnCommons beside the cairn repo, then re-run"}]
    seams = gather_host_seams(d)
    results: list[dict] = []

    for seam in seams:
        sid = seam.get("id", "<unknown>")

        # Ticket 45a6331971fd: a seam declaring other platforms than this box's cannot apply here, so its
        # verify is not run and it is not offered. It reads not_applicable, never already_applied (it was
        # never applied here), which the gate counts green so a Windows box can read installed.
        platforms = seam.get("platforms")
        here = box_platform or sys.platform
        if platforms and here not in platforms:
            results.append({
                "id": sid,
                "status": "not_applicable",
                "skipped": "platform",
                "detail": f"skipped: this seam applies on {', '.join(platforms)} only; this box is {here}",
            })
            continue

        passed, output = run_verify(seam)
        if passed:
            results.append({
                "id": sid,
                "status": "already_applied",
                "detail": f"verify passed: {output}",
            })
            continue

        if dry_run:
            results.append({
                "id": sid,
                "status": "offered",
                "detail": seam.get("intention", ""),
            })
            continue

        question = f"Apply host-seam '{sid}'?"
        if callable(ask_fn):
            answer = ask_fn(question)
        else:
            answer = _ask_interactive(question)

        if not answer:
            results.append({
                "id": sid,
                "status": "skipped",
                "detail": "operator declined",
            })
            continue

        steps = present_apply(seam)
        if steps:
            print(f"\n--- apply steps for {sid} ---")
            for key, text in steps:
                print(f"  [{key}] {text}")
            print("--- end ---\n")

        passed, output = run_verify(seam)
        if not passed:
            results.append({
                "id": sid,
                "status": "failed",
                "detail": f"RED: verify failed after apply: {output}",
            })
            continue

        results.append({
            "id": sid,
            "status": "applied",
            "detail": f"applied and verified: {output}",
        })

    return results


def _checks(intentions_dir: Path | None = None) -> list:
    """The inspector's CHECKS, with install aimed at --intentions-dir when one is given."""
    import functools

    from cairn.devices.recovery.machines.install_inspector.inspector import CHECKS, resolve
    checks = [functools.partial(install, intentions_dir=intentions_dir)
              if intentions_dir and str(c).endswith(":install") else c for c in CHECKS]
    # Ticket c140dfc35d09: the hooks step rides `cairn install` from here; the inspector's own
    # CHECKS row is outside that ticket's bounds, so it is added only where the list lacks it.
    if not any(str(c).endswith(":ensure_hooks") or c is ensure_hooks for c in checks):
        checks.append(ensure_hooks)
    # Ticket ad8e5ed24426: the user-Path step rides `cairn install` the same way.
    if not any(c is ensure_bin_on_path for c in checks):
        checks.append(ensure_bin_on_path)
    return checks


def _print(results: list[dict]) -> None:
    for r in results:
        print(f"  [{'RED' if r['status'] == 'failed' else r['status'].upper()}] {r['id']}: {r['detail']}")


def fix_reds(checks=None, *, run_checks=None) -> list[dict]:
    """Call each red check once with dry_run=False and no green check; return what they answered.

    `run_checks(checks)` measures (default: the inspector's dry measure) as [(check, results)]."""
    from cairn.devices.recovery.machines.install_inspector import inspector
    measured = (run_checks or inspector.measure)(checks)
    fixed: list[dict] = []
    for check, results in measured:
        if inspector.red_of(results):
            fixed.extend(inspector.results_of(check, dry_run=False))
    return fixed


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(
        prog="cairn install",
        description="Apply host-seam intentions to this machine.",
    )
    p.add_argument(
        "--dry-run", action="store_true",
        help="list applicable seams without applying",
    )
    p.add_argument(
        "--intentions-dir", type=Path,
        help="override the intentions directory",
    )
    p.add_argument(
        "--check", action="store_true",
        help="print the reds and write nothing; exit 1 while any stands",
    )
    args = p.parse_args(argv)

    home = ask_cairn_home(dry_run=args.dry_run)
    ident = ask_box_identity(home=home.get("home"), dry_run=args.dry_run)
    for r in (home, ident):
        print(f"  [{r['status'].upper()}] {r['id']}: {r['detail']}")

    checks = _checks(args.intentions_dir)
    from cairn.devices.recovery.machines.install_inspector.inspector import inspect, installed
    if args.dry_run or args.check:
        reds = inspect(checks)
        _print(reds)
        if not reds:
            print("installed: every check is green")
        return 1 if (args.check and reds) else 0

    _print(fix_reds(checks))
    ok, reds = installed(checks)
    if not ok:
        _print(reds)
        print("\nRED: the box is not installed; the install gate refuses while one lack stands")
        return 1
    print("installed: every check is green")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
