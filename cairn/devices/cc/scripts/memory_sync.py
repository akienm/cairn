"""Keep CC's private memory repo in step across boxes (outline 12.3.5).

    memory_sync.py pull [CLONE]   # SessionStart: take what other CC instances wrote
    memory_sync.py push [CLONE]   # Stop: commit what this session wrote, push it

memory_link.py installs both hooks with CLONE spelled out.

CC will not remember to commit its memory, so hooks do it. `push` commits only
when something changed and pushes in a detached child, so a turn never waits on
the network. A pull that cannot rebase cleanly is aborted, the local work kept,
and said loudly (Law 7) for CC to resolve by hand; so is a pull whose autostash pop
conflicts, and `push` never commits an unmerged file or a conflict-marker line.
"""
import datetime, os, subprocess, sys
from pathlib import Path

CLONE = Path(os.environ.get("CAIRN_CC_MEMORY_CLONE", Path.home() / "dev" / "src" / "cc-memory"))


def git(*args, check=False):
    return subprocess.run(["git", "-C", str(CLONE), *args], capture_output=True, text=True,
                          check=check, timeout=30)


MARKERS = ("<<<<<<< ", ">>>>>>> ")


def stashes() -> int:
    return len(git("stash", "list").stdout.splitlines())


def unmerged() -> list[str]:
    return git("diff", "--name-only", "--diff-filter=U").stdout.split()


def marked() -> list[str]:
    """Changed files holding a conflict-marker line ('=======' alone is a markdown heading rule)."""
    out = []
    tokens = iter(git("status", "--porcelain", "-z").stdout.split("\0"))
    for line in tokens:
        xy, path = line[:2], line[3:]
        if "R" in xy or "C" in xy:
            next(tokens, None)    # -z writes a rename or copy as "XY new\0old": the old path is its own token
        if not path or "D" in xy or not (CLONE / path).is_file():
            continue
        try:
            text = (CLONE / path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if any(l.startswith(MARKERS) for l in text.splitlines()):
            out.append(path)
    return out


def pull() -> int:
    # git 2.53 exits 0 when the autostash pop conflicts (ticket 813f26771371): the exit code alone
    # cannot see it, so the stash count is compared across the pull and the index is read for UU.
    kept_before = stashes()
    r = git("pull", "-q", "--rebase", "--autostash")
    if not r.returncode:
        conflicted, kept = unmerged(), stashes() - kept_before
        if conflicted or kept > 0:
            print(f"CC MEMORY SYNC: the pull's autostash did not apply cleanly in {CLONE}; "
                  f"unmerged: {', '.join(conflicted) or 'none'}; {max(kept, 0)} autostash entry kept "
                  f"(stash@{{0}}). Nothing pushed; resolve by hand, keeping both sides.", file=sys.stderr)
            return 0      # never block a session from opening
    if r.returncode:
        git("rebase", "--abort")
        print(f"CC MEMORY SYNC: pull failed, local memory kept, resolve by hand in {CLONE}:\n"
              f"{r.stderr.strip()}", file=sys.stderr)
        return 0          # never block a session from opening
    ahead = git("rev-list", "--count", "@{u}..HEAD").stdout.strip()
    if ahead not in ("", "0"):
        p = git("push", "-q")
        if p.returncode:  # a detached push from the last Stop may have just landed
            git("fetch", "-q")
            ahead = git("rev-list", "--count", "@{u}..HEAD").stdout.strip()
        if p.returncode and ahead not in ("", "0"):
            print(f"CC MEMORY SYNC: {ahead} memory commit(s) not pushed from {CLONE}:\n"
                  f"{p.stderr.strip()}", file=sys.stderr)
    return 0


def push() -> int:
    if not git("status", "--porcelain").stdout.strip():
        return 0
    bad = unmerged() or marked()
    if bad:
        print(f"CC MEMORY SYNC: commit skipped, conflict left in {CLONE}: {', '.join(bad)}; "
              f"resolve by hand, keeping both sides", file=sys.stderr)
        return 0          # never block a Stop
    git("add", "-A")
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    # This script runs by absolute path with no PYTHONPATH (memory_link.py names it that way), so the
    # repo root joins sys.path here and the helpers are imported at call time. If cairn is not there the
    # commit names no box and the push is skipped aloud, never failing the Stop hook; the next
    # SessionStart pull pushes what is ahead.
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
    try:
        from cairn.devices.system_rackmount.tools.host.host import host_name  # the system device names the box (6.6.3.7)
        box = f"from {host_name()} "
    except ImportError:
        box = ""
    git("commit", "-q", "-m", f"memory {box}{stamp}")
    try:
        from cairn.tools.windowless_spawn.windowless_spawn import detached_kwargs
    except ImportError as exc:
        print(f"CC MEMORY SYNC: push skipped, the spawn helper is not importable ({exc}); "
              f"the next SessionStart pull pushes it", file=sys.stderr)
        return 0
    subprocess.Popen(["git", "-C", str(CLONE), "push", "-q"], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **detached_kwargs())
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 2:
        CLONE = Path(sys.argv[2])
    if not (CLONE / ".git").exists():
        sys.exit(0)       # this box has no clone yet: memory_link.py makes one
    sys.exit({"pull": pull, "push": push}[sys.argv[1]]())
