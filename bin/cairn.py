"""cairn.py — the Python launcher: `cairn <device>[.<instance>] [verb] [args...]` (outline 5.4.3.8).

"The launcher is Python, run by Cairn's own interpreter, so Windows needs no bash."  bin/cairn.cmd
runs this file with the venv's python; nothing here names bash. It is the same dispatch bin/cairn
(bash) performs, in the same order, and it refuses in the same words with the same exit codes:

    help                      -> the verb table, read from disk (cairn.tools.base.shim)
    <device> help             -> one device's cold list, or its live answer over a running bus
    <word>   (not a device)   -> the cairn device's bin beside its code, then bin/cmd/<word>
    <device>[.<n>] [verb]     -> the instance's bin, else the class bin, else the bus (script else bus)
    <device> <machine>.. <w>  -> the innermost machine's bin/<w>, else the device's bus (5.4.3.2)

Running a target: a Python script runs under this interpreter; a shell script is the shell's, so
it runs under a bash only if one is on PATH and is otherwise refused by name (exit 126) — the
dispatcher itself never needs one. Not carried over from bin/cairn, because each is bash itself:
the floor's lay-down and instance wiring (bootstrap.sh). Windows has no venv or db floor by
decision, so only the wiring of a declared-but-unwired instance is left to bin/cairn.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
# bin/ holds this file, so as sys.path[0] it would shadow the `cairn` package with itself.
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def _hook(args: list[str]) -> int:
    """`cairn hook <script> [args]` or `cairn hook -m <module> [args]` (ticket d14c4d56cbea): run
    a Claude Code hook under THIS interpreter, the one the thin shell chose from CAIRN_VENV, with
    stdin, stdout, stderr and the exit code passed through. A hook that cannot start exits 2,
    the one exit Claude Code blocks on. Decided before any cairn import, and the hook runs IN this
    process (runpy) rather than a second interpreter: every tool call pays this path, and a
    second interpreter start measured ~85ms on Windows (2026-12-08). The hook's own sys.exit is
    its exit code; an uncaught exception is a traceback and exit 1, as `python <script>` gives."""
    import runpy

    if args[:1] == ["-m"]:
        if len(args) < 2:
            print("cairn: hook: -m names no module; the hook did not run", file=sys.stderr)
            return 2
        sys.argv = [args[1], *args[2:]]
        sys.path.insert(0, os.getcwd())  # as `python -m` puts the working directory first
        runpy.run_module(args[1], run_name="__main__", alter_sys=True)
        return 0
    if not args or not Path(args[0]).is_file():
        print(f"cairn: hook: no script at {args[0] if args else '(none named)'}; the hook did not run",
              file=sys.stderr)
        return 2
    sys.argv = list(args)
    sys.path.insert(0, str(Path(args[0]).resolve().parent))  # as `python <script>` puts its dir first
    runpy.run_path(args[0], run_name="__main__")
    return 0


if __name__ == "__main__" and sys.argv[1:2] == ["hook"]:
    sys.exit(_hook(sys.argv[2:]))


# THE LAUNCHER'S OWN FAILURE HAS ITS OWN EXIT CODE (ticket ddc9957704d2; outline 5.4.3.8.3). A command
# that runs and fails returns its own code (a verb's 1 stays 1); only the launcher failing to run at
# all (an import that throws, a bug before dispatch) exits LAUNCHER_FAILURE_EXIT, which is how the
# platform shell in front tells "the launcher is broken" from "the command said no" and falls over
# to Rescue. Nothing else uses this code. It is defined before the cairn imports below because those
# imports are the launcher's first chance to fail (ticket 6a076e551eca: a package that would not
# import exited Python's 1, not 70, since the failure came before _guarded existed).
LAUNCHER_FAILURE_EXIT = 70


def _launcher_failed() -> None:
    """Say the launcher itself failed, loudly and with the traceback, and exit the reserved code."""
    import traceback
    traceback.print_exc()
    print(f"cairn: the launcher itself failed (exit {LAUNCHER_FAILURE_EXIT})", file=sys.stderr)
    sys.exit(LAUNCHER_FAILURE_EXIT)


try:
    from cairn.tools.base.address import DEVICES, ROOTS  # noqa: E402  the address is resolved, never spelled
    from cairn.tools.base.script_argv import runs_as_verb, windows_script_argv  # noqa: E402  the one rule for what is a verb
    from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs  # noqa: E402  no console window, stdio kept

    INSTANCE_ROOT = Path(os.environ.get("CAIRN_INSTANCE_ROOT") or ROOTS["instance"] / DEVICES)
    LEGACY_CMD_DIR = Path(os.environ.get("CAIRN_CMD_DIR") or HERE / "cmd")
    CLASS_ROOT = Path(os.environ.get("CAIRN_CLASS_ROOT") or REPO / "cairn" / "devices")
except Exception:  # noqa: BLE001 — imported as a module, the importer sees the real error
    if __name__ != "__main__":
        raise
    _launcher_failed()
_IS_WIN = os.name == "nt"
INTERACTIVE_VERBS = {"superclaude"}


def _say(msg: str) -> None:
    print(msg, file=sys.stderr)


def _usage() -> None:
    _say("cairn: usage: cairn <device> [verb] [args...]")
    _say("")
    _say("devices:")
    found = [d.parent.parent.name for d in sorted(INSTANCE_ROOT.glob("*/0/bin")) if d.is_dir()]
    for name in found:
        _say(f"  {name}")
    if not found:
        _say("  (none wired yet)")
    # The legacy verbs that remain in bin/cmd/, listed as the bash dispatcher listed them: `cairn
    # test` lives there, and an unknown word is where an operator learns its address (8ee484a41327).
    legacy = sorted(f.name for f in LEGACY_CMD_DIR.iterdir() if _is_script(f)) if LEGACY_CMD_DIR.is_dir() else []
    if legacy:
        _say("")
        _say("legacy verbs (transitional — moving into devices):")
        for name in legacy:
            _say(f"  {name}")


def _subdirs(top: Path) -> list[Path]:
    return [d for d in top.iterdir() if d.is_dir()] if top.is_dir() else []


def _help(mode: str, dev: str = "", n: int = 0) -> int:
    from cairn.tools.base.shim import ROOT_VERB_SEMANTICS, bin_shortcuts, cold_list

    def shortcuts(d: str) -> None:
        rows = bin_shortcuts(d, str(INSTANCE_ROOT), 0, class_root=str(CLASS_ROOT))
        for s in rows:
            print(f"  {s['name']}" + (f" — {s['about']}" if s["about"] else ""))
        if not rows:
            print("  (none)")

    if mode == "all":
        print("[all]")
        for verb, meaning in ROOT_VERB_SEMANTICS.items():
            print(f"  {verb} — {meaning}")
        rest = sorted({d.name for d in _subdirs(INSTANCE_ROOT) if (d / "0" / "bin").is_dir()}
                      | {d.name for d in _subdirs(CLASS_ROOT) if (d / "bin").is_dir()})
        for d in ["operator", "cairn"] + [x for x in rest if x not in ("operator", "cairn")]:
            print(f"\n[{d}]")
            shortcuts(d)
        return 0
    if not (INSTANCE_ROOT / dev / str(n)).is_dir():
        _say(f"cairn {dev}.{n} help: no such device instance at {INSTANCE_ROOT / dev / str(n)}")
        return 127
    print(f"[{dev}]")
    try:  # the device's own shim, over a bus that is already up — help never starts one
        from cairn.tools.bus_client.remote import exchange
        reply = exchange({"op": "verbs", "device": dev, "verbs": ["help"]}, timeout=10)
        if reply.get("ok") and reply.get("exit") == 0:
            print(reply.get("text", ""))
            return 0
        reason = ("it answered stale — it runs older code than this class root, and help never "
                  "replaces a bus (the next ordinary command does)" if reply.get("stale")
                  else reply.get("error") or reply.get("text") or f"it answered {reply!r}")
    except (OSError, ValueError, RuntimeError, LookupError, ImportError) as exc:
        reason = f"{type(exc).__name__}: {exc}"
    print(cold_list(dev, str(INSTANCE_ROOT), n)["text"])
    print(f"(the live answer — views and panes — needs the bus: {reason})")
    return 0


def _is_script(path: Path) -> bool:
    """A file the dispatcher may run: script_argv.runs_as_verb, the rule help lists by (ticket
    7fe59fea247e) — on Windows a #! first line or a .bat/.cmd/.ps1 (outline 5.4.3.4)."""
    return runs_as_verb(path)


def _argv_for(target: Path) -> list[str] | None:
    """The command that runs a script: its shebang's interpreter, mapped to what this host has."""
    try:
        with open(target, "rb") as fh:
            first = fh.readline(200).decode("utf-8", "replace").strip()
    except OSError:
        first = ""
    if not first.startswith("#!"):
        return [str(target)] if not _IS_WIN else windows_script_argv(target)
    words = first[2:].split()
    interp = Path(words[-1] if words and words[0].endswith("/env") and len(words) > 1 else words[0]).name if words else ""
    if interp.startswith("python"):
        return [sys.executable, str(target)]
    if _IS_WIN:
        shell = shutil.which(interp)
        return [shell, str(target)] if shell else None
    # the kernel runs the shebang, so a missing interpreter surfaces as env's 127: name it here instead
    via_env = bool(words) and words[0].endswith("/env") and len(words) > 1
    if via_env and not shutil.which(words[-1]):
        return None
    if not via_env and words and not Path(words[0]).is_file():
        return None
    return [str(target)]


def _run(target: Path, args: list[str]) -> int:
    argv = _argv_for(target)
    if argv is None:
        _say(f"cairn: {target.name} is a shell script and no shell is on PATH to run it")
        return 126
    # An interactive verb owns this console: the helper's windowless flag would give it a hidden one (ticket 0b7a3f1d53f0).
    if target.name in INTERACTIVE_VERBS:
        return subprocess.call(argv + list(args))  # visible-console: an interactive verb inherits the console it was typed in
    return subprocess.call(argv + list(args), **windowless_kwargs(given=()))


def _bus(bus_name: str, args: list[str]) -> int:
    mouth = os.environ.get("CAIRN_BUS_MOUTH")
    if mouth:
        argv = _argv_for(Path(mouth))
        if argv is None:
            _say(f"cairn: the bus mouth {Path(mouth).name} is a script and this host has no interpreter for it")
            return 126
        try:
            return subprocess.call(argv + [bus_name, *args], **windowless_kwargs(given=()))
        except OSError as exc:
            _say(f"cairn: the bus mouth {Path(mouth).name} cannot run here: {exc}")
            return 126
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [str(REPO), os.environ.get("PYTHONPATH", "")])))
    return subprocess.call([sys.executable, "-m", "cairn.tools.bus_client", bus_name, *args], cwd=str(REPO), env=env,
                           **windowless_kwargs(given=()))


def _answers_as(device: str) -> str:
    """The folder whose charter declares answers_as: <device> (ticket f942a413f26d), else the word."""
    if (CLASS_ROOT / device).is_dir():
        return device
    pat = re.compile(r'^  "answers_as": "' + re.escape(device) + r'",?$', re.M)
    for charter in sorted(CLASS_ROOT.glob("*/intention+why.json")):
        try:
            if pat.search(charter.read_text(encoding="utf-8", errors="replace")):
                return charter.parent.name
        except OSError:
            continue
    return device


def _is_house(repo: Path | None = None) -> bool:
    """True unless this checkout is a linked git worktree (its .git is a file). Only the house
    repoints a live link that still resolves; a worktree's run leaves it (ticket e36513d126cf)."""
    return not ((repo or REPO) / ".git").is_file()


def _inside_another_checkout(inst_bin: Path) -> Path | None:
    """The top of the git checkout `inst_bin` resolves into, when that is not this one (ticket
    810d4aabdfe5). MEASURED 2026-12-25: ~/.cairn/devices/cc/0/bin is a link into the house's class
    bin, so a run from a worktree that carried a new class verb laid its link INSIDE the house
    checkout, and a later house commit swept it in (26cba557b). An instance bin is instance-space;
    one that resolves into a checkout is that checkout's to wire, never another's."""
    try:
        real = inst_bin.resolve()
        mine = REPO.resolve()
    except OSError:
        return None
    for top in (real, *real.parents):
        if (top / ".git").exists():
            return None if top == mine else top
    return None


def _wire_link(script: Path, inst_bin: Path, verb: str | None = None, replaces: Path | None = None) -> None:
    """One class verb into one instance bin: bootstrap.sh's per-file rule (ticket 80a220a86873).
    Absent: link it (copy where Windows will not link). A stale link: repoint it. A real file
    that is not the class verb: leave it and say so, unless it is a copy of `replaces`, the file this
    verb used to be (ticket 0b7a3f1d53f0). A live link is repointed only from the house, unless it
    dangles or names `replaces` (ticket e36513d126cf). Nothing is ever pruned."""
    at = inst_bin / (verb or script.name)
    other = _inside_another_checkout(inst_bin)
    if other is not None:
        if not (at.exists() or at.is_symlink()):
            _say(f"cairn wire: skipped {at.name}: instance bin {inst_bin} resolves inside the checkout "
                 f"{other}, not this one ({REPO}); that checkout wires it")
        return
    try:
        if at.is_symlink():
            if at.resolve() != script.resolve() and (
                    _is_house() or not at.exists()
                    or (replaces is not None and at.resolve().name == replaces.name)):
                at.unlink()
                os.symlink(script, at)
        elif at.exists():
            if at.is_file() and at.read_bytes() != script.read_bytes():
                if replaces is not None and replaces.is_file() and at.read_bytes() == replaces.read_bytes():
                    at.unlink()
                    shutil.copy2(script, at)
                else:
                    _say(f"cairn wire: hand-placed file stands where class verb {at.name} would link: {at}")
        else:
            inst_bin.mkdir(parents=True, exist_ok=True)
            try:
                os.symlink(script, at)
            except OSError:
                shutil.copy2(script, at)
    except OSError as exc:
        _say(f"cairn wire: could not lay {at}: {exc}")


def _superclaude_stale() -> bool:
    """True when instance 0's superclaude is not the Python launcher (absent or dangling counts). A
    live link to another checkout's launcher is stale only to the house (ticket e36513d126cf)."""
    py = CLASS_ROOT / "cc" / "superclaude.py"
    at = INSTANCE_ROOT / "superclaude" / "0" / "bin" / "superclaude"
    if not py.is_file():
        return False
    try:
        if at.is_symlink():
            if not at.exists() or at.resolve().name != py.name:
                return True
            return _is_house() and at.resolve() != py.resolve()
        if not at.exists():
            return True
        bash = CLASS_ROOT / "cc" / "superclaude"
        return at.is_file() and bash.is_file() and at.read_bytes() == bash.read_bytes()
    except OSError:
        return True


def _wiring_gap() -> bool:
    """bin/cairn's _floor_wiring_gap: True when some class verb has no entry (file or link) in its
    instance 0 bin, or superclaude is not the Python launcher. A hand-placed file counts as present,
    so it never re-fires the walk."""
    if _superclaude_stale():
        return True
    for bindir in CLASS_ROOT.glob("*/0/bin"):
        for script in bindir.iterdir():
            if _is_script(script):
                at = INSTANCE_ROOT / bindir.parent.parent.name / "0" / "bin" / script.name
                if not (at.exists() or at.is_symlink()) and _inside_another_checkout(at.parent) is None:
                    return True
    return False


def _wire_instances() -> None:
    """The floor's instance wiring (bootstrap.sh cairn_wire_instances, which bin/cairn ran before
    dispatching): superclaude, then every device's class bin into instance 0, and cairn/0 itself."""
    sc = CLASS_ROOT / "cc" / "superclaude.py"
    if sc.is_file():
        _wire_link(sc, INSTANCE_ROOT / "superclaude" / "0" / "bin", verb="superclaude",
                   replaces=CLASS_ROOT / "cc" / "superclaude")
    for bindir in sorted(CLASS_ROOT.glob("*/0/bin")):
        if bindir.is_dir():
            for script in sorted(bindir.iterdir()):
                if script.is_file():
                    _wire_link(script, INSTANCE_ROOT / bindir.parent.parent.name / "0" / "bin")
    try:
        (INSTANCE_ROOT / "cairn" / "0").mkdir(parents=True, exist_ok=True)
    except OSError:
        pass


def _wire_addressed_instance(device: str, instance: str, first: str) -> None:
    """The command wires the declared instance it addresses (ticket f0ffa0db0952, ported from bin/cairn
    when it execs this file, ticket 8b94ca4536c9). An instance is declared by its folder in class-space
    (outline 5.7.3.4); when that instance has no bin, or its bin lacks the word the class bin offers,
    wire that one instance before dispatch. An undeclared instance meets none of this."""
    if not (CLASS_ROOT / device / instance).is_dir():
        return
    class_bin = CLASS_ROOT / device / "0" / "bin"
    if not class_bin.is_dir():
        class_bin = CLASS_ROOT / device / "bin"
    if not class_bin.is_dir():
        return
    inst_bin = INSTANCE_ROOT / device / instance / "bin"
    want = first if first and not first.startswith("-") else device
    offered = class_bin / want
    if inst_bin.is_dir() and not (offered.is_file() and not (inst_bin / want).exists()):
        return
    for script in sorted(class_bin.iterdir()):
        if script.is_file():
            _wire_link(script, inst_bin)


def _names_a_machine(level: Path, word: str) -> bool:
    """Is ``word`` a machine at ``level`` (outline 5.4.3.2)? Only a plain name can be: a word holding a path
    separator, or ``.``/``..``, is an argument, never a step (ticket 58e8885efb2f). Joined under ``machines/``, an
    absolute path replaces the whole prefix, so ``cairn test /some/dir`` stepped into /some/dir and sent its
    words to a bus named 'test' (measured 2026-12-08: tester/proofs/test_cli.py red, 2 teeth), and a
    ``bin/<word>`` under any directory a caller named would have run."""
    return (not word.startswith("-") and word not in (".", "..") and Path(word).name == word
            and (level / "machines" / word.lower()).is_dir())


def main(argv: list[str]) -> int:
    if not argv:
        _usage()
        return 127
    if argv[0].lower() == "help":
        return _help("all")
    if len(argv) >= 2 and argv[1].lower() == "help":
        hd, hn = argv[0].lower(), "0"
        if "." in hd:
            hd, hn = hd.split(".", 1)
        if not hn.isdigit():
            _say(f"cairn {argv[0].lower()}: instance must be a number, got: {hn or '<empty>'}")
            return 127
        return _help("device", hd, int(hn))

    if not (INSTANCE_ROOT / "cairn" / "0").is_dir() or _wiring_gap():
        _wire_instances()

    typed = argv[0].lower()
    rest = list(argv[1:])
    device, instance = typed, "0"
    if "." in device:
        device, instance = device.split(".", 1)
    if not instance.isdigit():
        _say(f"cairn {typed}: instance must be a number, got: {instance or '<empty>'}")
        return 127

    bus_name = device
    device = _answers_as(device)

    cairn_bin = CLASS_ROOT / "cairn" / "bin" / device
    if typed == device and device != "cairn" and _is_script(cairn_bin) and not cairn_bin.is_dir():
        if (INSTANCE_ROOT / device).is_dir() or (CLASS_ROOT / device).is_dir():
            _say(f"cairn: {device} hides the {device} device (cairn/devices/cairn/bin/{device} runs)")
        return _run(cairn_bin, rest)

    device_bin = INSTANCE_ROOT / device / instance / "bin"
    first = rest[0].lower() if rest else ""
    _wire_addressed_instance(device, instance, first)
    # THE MACHINE WALK (outline 5.4.3.2, ticket 1e62c1529f4c): "is the next word a machine here? Step into it
    # and take the next word." Each word naming a folder under this level's machines/ steps in, for every
    # instance (a machine is class code, 2.3.4.2). A word the instance bin holds keeps its precedence, as below.
    # Stepped in, a script in that level's bin/ runs with the words after it; any other word is a bus verb to
    # that level, and a machine's bus is its device instance (5.5.3.10, 2.3.2.1), so the words go to the
    # device's bus mouth unchanged, machine words first.
    level, words = CLASS_ROOT / device, list(rest)
    # A SCRIPT IN THIS LEVEL'S bin/ OUTRANKS A MACHINE OF ITS NAME (1e62c1529f4c FIXME 1): codemother holds
    # bin/retire beside machines/retire/, and stepping in first sent `retire --tooth ...` to the bus.
    if not (first and _is_script(device_bin / first)):
        while (words and _names_a_machine(level, words[0])
               and not _is_script(level / "bin" / words[0].lower())):
            level, words = level / "machines" / words[0].lower(), words[1:]
    if level != CLASS_ROOT / device:
        word = level / "bin" / words[0].lower() if words and not words[0].startswith("-") else None
        if word is not None and _is_script(word):
            return _run(word, words[1:])
        return _bus(bus_name, rest)

    class_word = CLASS_ROOT / device / "bin" / first
    if (instance == "0" and rest and not rest[0].startswith("-") and not _is_script(device_bin / first)
            and _is_script(class_word) and not class_word.is_dir()):
        return _run(class_word, rest[1:])

    if device_bin.is_dir():
        if not rest:
            verb = device
        elif _is_script(device_bin / first):
            verb, rest = first, rest[1:]
        elif rest[0].startswith("-") or instance != "0":
            verb = device
        else:
            return _bus(bus_name, rest)
        target = device_bin / verb
        if not _is_script(target):
            _say(f"cairn {device}: no such verb: {verb}")
            _say(f"verbs for {device}:")
            names = sorted(f.name for f in device_bin.iterdir() if _is_script(f))
            for name in names:
                _say(f"  {name}")
            if not names:
                _say("  (none)")
            return 127
        return _run(target, rest)

    if (INSTANCE_ROOT / device).is_dir():
        insts = sorted(d.parent.name for d in (INSTANCE_ROOT / device).glob("*/bin") if d.is_dir())
        if insts:
            _say(f"cairn {typed}: no such instance: {instance}")
            _say(f"instances for {device}:")
            for name in insts:
                _say(f"  {name}")
            return 127

    if typed == device and _is_script(LEGACY_CMD_DIR / device):
        return _run(LEGACY_CMD_DIR / device, rest)

    _say(f"cairn: no such device or command: {typed}")
    _usage()
    return 127


def _guarded(argv: list[str]) -> int:
    """main(), with a failure of the launcher's own (a bug before dispatch) exiting the reserved code."""
    try:
        return main(argv)
    except Exception:  # noqa: BLE001 — the launcher itself failed; say so loudly, with the traceback
        _launcher_failed()
        return LAUNCHER_FAILURE_EXIT  # unreachable: _launcher_failed exits


if __name__ == "__main__":
    sys.exit(_guarded(sys.argv[1:]))
