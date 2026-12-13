"""cairn artifact — the door's command line. Every verb is one function in artifact.py;
this file only parses and prints, so a proof measures the module and the CLI stays thin.

  cairn artifact write <path> --verb <verb> --why '...' [--stdin | --from <file>]
  cairn artifact remove <path> --why '...'
  cairn artifact genesis <root> --why '...'      journal every standing record once
  cairn artifact check <root>                    the pre-commit question; exit 2 on refusal
  cairn artifact verify <root>                   verify the index: each line self-hashes, one per path
  cairn artifact migrate <root> --why '...'      file a chained journal into the day trail, keep the newest per path
  cairn artifact caller                          who am I, as the door would journal it
  cairn artifact hand-edit <path> --why '...'    park a change made around the door
  cairn artifact parked                          the parked edits waiting for Akien
  cairn artifact approve <id> "his words"        refused unless the caller is akien
  cairn artifact refuse <id> "words"
  cairn artifact install-hook <root>             install the blocking pre-commit check
  cairn artifact check-title <msgfile>           the commit-msg question; exit 2 on refusal
  cairn artifact install-title-hook <root>       install the blocking commit-msg check
  cairn artifact merge-journal <base> <ours> <theirs>   git's merge driver for the journal
  cairn artifact install-merge-driver <root>     point the root's git at that driver
  cairn artifact quiet [-C <dir>] -- <cmd...>     run a git rewrite holding the door lock
  cairn artifact reland <root> --why '...'        re-land the journal lines the door parked; exit 1 if any stay
"""

from __future__ import annotations

import argparse
import os
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from cairn.tools.artifact import artifact as A
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs  # noqa: E402

_HOOK_SRC = Path(__file__).resolve().parent / "hooks" / "pre-commit"
_TITLE_HOOK_SRC = Path(__file__).resolve().parent / "hooks" / "commit-msg"


def _out(doc) -> None:
    print(json.dumps(doc, indent=2, ensure_ascii=False))


def _content(args) -> bytes:
    if args.stdin:
        return sys.stdin.buffer.read()
    if args.from_file:
        return Path(args.from_file).read_bytes()
    raise A.Refused("write needs --stdin or --from <file>")


def _write(args) -> dict:
    """A write from the command line. A path under the house commons is one ask of codemother's
    commons machine, which writes it through this door and commits it, so a hand amendment never
    needs a hand commit (ticket 4b68a7a3ab02; measured 2026-12-12: 39e5668a1 and a92dd004f carried
    no Commons-Writer). Any other path is written here, through the door, as before."""
    content = _content(args)
    from cairn.devices.codemother.tools.commons_client import client as commons_client
    house = Path(commons_client.HOUSE if commons_client.HOUSE is not None
                 else commons_client.house()).resolve()
    p = Path(args.path).expanduser().resolve()
    if house in p.parents:
        try:
            sha = commons_client.write(p, args.record_verb, content.decode("utf-8"), args.why)
        except commons_client.CommonsAskRefused as exc:
            raise A.Refused(str(exc)) from exc
        return {"path": str(p), "verb": args.record_verb, "commit": sha,
                "landed_by": "codemother's commons machine"}
    return A.write(args.path, content, verb=args.record_verb, why=args.why, count=args.count)


def _install_hook(name: str) -> dict:
    root = A.roots()[name]
    hooks = root / ".git" / "hooks"
    if not hooks.is_dir():
        raise A.Refused(f"{root} has no .git/hooks — is it a repository?")
    dst = hooks / "pre-commit"
    if dst.exists() and A._sha(dst.read_bytes()) != A._sha(_HOOK_SRC.read_bytes()):
        text = dst.read_text(encoding="utf-8", errors="replace")
        if "artifact check" not in text:
            raise A.Refused(f"{dst} exists and is not the artifact hook — it must be composed by "
                            f"hand (the tester's hook carries the artifact check as its first "
                            f"step; see cairn/devices/tester/hooks/pre-commit)")
    shutil.copyfile(_HOOK_SRC, dst)
    dst.chmod(0o755)
    return {"installed": str(dst), "sha": A._sha(dst.read_bytes())[:12]}


def _install_title_hook(name: str) -> dict:
    """commit-msg is installed beside whatever pre-commit a root carries (the cairn repo's is
    the tester's), so it composes with neither; one that is not this hook is refused."""
    root = A.roots()[name]
    hooks = root / ".git" / "hooks"
    if not hooks.is_dir():
        raise A.Refused(f"{root} has no .git/hooks — is it a repository?")
    dst = hooks / "commit-msg"
    if dst.exists() and "artifact check-title" not in dst.read_text(encoding="utf-8", errors="replace"):
        raise A.Refused(f"{dst} exists and is not the title hook — it must be composed by hand")
    shutil.copyfile(_TITLE_HOOK_SRC, dst)
    dst.chmod(0o755)
    return {"installed": str(dst), "sha": A._sha(dst.read_bytes())[:12]}


MERGE_DRIVER = "cairn-journal"


def _merge_journal(ours: str, theirs: str) -> dict:
    """git's merge driver: the result is written over OURS (%A), as git requires."""
    p = Path(ours)
    merged = A.merge_journals(p.read_bytes(), Path(theirs).read_bytes())
    p.write_bytes(merged)
    return {"entries": len(merged.splitlines())}


def _install_merge_driver(root) -> dict:
    """The driver lives in the root's .git/config (a host-seam: git cannot carry it); the
    ``merge=cairn-journal`` line that names it is in the root's tracked .gitattributes. Without
    the config, git falls back to its text merge, so an uninstalled box is no worse than before."""
    root = Path(root)
    if not (root / ".git").exists():
        raise A.Refused(f"{root} is not a repository")
    code = Path(__file__).resolve().parents[3]
    cmd = (f"PYTHONPATH={shlex.quote(str(code))} {shlex.quote(sys.executable)} "
           f"-m cairn.tools.artifact merge-journal %O %A %B")
    for key, val in ((f"merge.{MERGE_DRIVER}.name", "the artifact journal index, newest per path (cairn artifact)"),
                     (f"merge.{MERGE_DRIVER}.driver", cmd)):
        subprocess.run(["git", "-C", str(root), "config", key, val], check=True, **windowless_kwargs())
    return {"root": str(root), "driver": cmd}


def _quiet(where: str, cmd: list[str]) -> int:
    """Run ``cmd`` holding the door lock of the work tree at ``where``: a git rewrite (stash,
    checkout, pull --rebase --autostash) cannot interleave with a door write (ticket 0f8aefbba1d0)."""
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        print("artifact quiet: REFUSED — name the command to run: cairn artifact quiet -- <cmd...>",
              file=sys.stderr)
        return 2
    with A.door_lock(Path(where)):
        # no windowless_kwargs here, on purpose: this runs the operator's own command and its output is meant for the
        # terminal they typed it in; a no-window child drops it
        # (measured 2026-11-23 on akiendell: a no-console-window child's stdout and stderr vanished even under a piped parent; ticket 1d9839da8c58)
        return subprocess.run(cmd).returncode


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="cairn artifact", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)

    w = sub.add_parser("write"); w.add_argument("path"); w.add_argument("--verb", dest="record_verb", required=True)
    w.add_argument("--why", required=True); w.add_argument("--count", type=int, default=1)
    w.add_argument("--stdin", action="store_true"); w.add_argument("--from", dest="from_file")
    r = sub.add_parser("remove"); r.add_argument("path"); r.add_argument("--why", required=True)
    g = sub.add_parser("genesis"); g.add_argument("root"); g.add_argument("--why", required=True)
    sub.add_parser("check").add_argument("root", help="a root name, or the path of a root's toplevel")
    sub.add_parser("verify").add_argument("root")
    mg = sub.add_parser("migrate", help="chained journal -> day trail + newest-per-path index (ticket b15da5656579)")
    mg.add_argument("root"); mg.add_argument("--why", required=True)
    sub.add_parser("caller")
    sub.add_parser("locate").add_argument("path")
    h = sub.add_parser("hand-edit"); h.add_argument("path"); h.add_argument("--why", required=True)
    sub.add_parser("parked")
    a = sub.add_parser("approve"); a.add_argument("id"); a.add_argument("words")
    f = sub.add_parser("refuse"); f.add_argument("id"); f.add_argument("words")
    sub.add_parser("install-hook").add_argument("root")
    sub.add_parser("check-title").add_argument("msgfile")
    sub.add_parser("install-title-hook").add_argument("root")
    m = sub.add_parser("merge-journal"); m.add_argument("base"); m.add_argument("ours"); m.add_argument("theirs")
    sub.add_parser("install-merge-driver").add_argument("root")
    q = sub.add_parser("quiet", help="run a git rewrite holding the door lock (ticket 0f8aefbba1d0)")
    q.add_argument("-C", dest="where", default=".")
    q.add_argument("cmd", nargs=argparse.REMAINDER)
    rl = sub.add_parser("reland", help="re-land the journal lines the door parked (ticket b80c6d5637fe)")
    rl.add_argument("root", help="a root name, or the path of a root's toplevel"); rl.add_argument("--why", required=True)
    args = ap.parse_args(argv)
    if args.verb == "quiet":
        return _quiet(args.where, args.cmd)

    try:
        if args.verb == "write":
            _out(_write(args))
        elif args.verb == "remove":
            _out(A.remove(args.path, why=args.why))
        elif args.verb == "genesis":
            _out(A.genesis(args.root, why=args.why))
        elif args.verb == "check":
            name = args.root if args.root in A.roots() else A.root_name_of(args.root)
            # Inside a hook git names its index (ticket 23c822fe8095): a shared one is refused
            # BEFORE check_staged stages the journal into it; a hand check sets none.
            index_file = os.environ.get("GIT_INDEX_FILE")
            shared = A.check_shared_index(A.roots()[name], index_file)
            for f_ in shared:
                print(f"artifact check: {f_}", file=sys.stderr)
            if shared:
                print(f"\nREFUSED — this commit would take the whole shared index, another "
                      f"session's staged work included. Name your paths: {A.PATH_COMMIT}",
                      file=sys.stderr)
                return 2
            faults = A.check_staged(name)
            for f_ in faults:
                print(f"artifact check: {f_}", file=sys.stderr)
            if faults:
                print(f"\nREFUSED — {len(faults)} record(s) staged around the artifact door "
                      f"(ticket 30531f6e1c5d). A record of truth changes only through the door; "
                      f"a hand edit is parked for Akien, never committed as truth.",
                      file=sys.stderr)
                return 2
            A.refresh_shared_index(A.roots()[name], index_file)
            print("artifact check: every staged record is journaled; the index verifies")
        elif args.verb == "verify":
            faults = A.verify_journal(A.roots()[args.root])
            for f_ in faults:
                print(f"artifact verify: {f_}", file=sys.stderr)
            if faults:
                return 2
            print(f"artifact verify: {len(A.read_journal(A.roots()[args.root]))} paths, every line self-hashes")
        elif args.verb == "migrate":
            _out(A.migrate(args.root if args.root in A.roots() else A.root_name_of(args.root), why=args.why))
        elif args.verb == "caller":
            _out(A.caller())
        elif args.verb == "locate":
            hit = A.locate(args.path)
            _out(None if hit is None else {"root": hit[0], "rel": hit[2].as_posix()})
        elif args.verb == "hand-edit":
            _out(A.park_hand_edit(args.path, why=args.why))
        elif args.verb == "parked":
            _out([{k: v for k, v in p.items() if k not in ("proposed", "standing")}
                  for p in A.parked()])
        elif args.verb == "approve":
            _out(A.approve(args.id, args.words))
        elif args.verb == "refuse":
            _out(A.refuse(args.id, args.words))
        elif args.verb == "install-hook":
            _out(_install_hook(args.root))
        elif args.verb == "check-title":
            lines = Path(args.msgfile).read_text(encoding="utf-8", errors="replace").splitlines()
            faults = A.check_title(next((x for x in lines if x.strip() and not x.startswith("#")), ""))
            for f_ in faults:
                print(f"artifact check-title: {f_}", file=sys.stderr)
            if faults:
                print("\nREFUSED — a records commit is titled by the state its ticket landed "
                      "(ticket cdac80129536); git log is read as the history of crossings.",
                      file=sys.stderr)
                return 2
        elif args.verb == "install-title-hook":
            _out(_install_title_hook(args.root))
        elif args.verb == "merge-journal":
            _out(_merge_journal(args.ours, args.theirs))
        elif args.verb == "reland":
            res = A.reland(args.root if args.root in A.roots() else A.root_name_of(args.root), why=args.why)
            _out(res)
            if res["kept"]:
                print(f"artifact reland: {len(res['kept'])} parked line(s) stay parked: the bytes they "
                      f"describe are not the bytes that stand (ticket b80c6d5637fe)", file=sys.stderr)
                return 1
        elif args.verb == "install-merge-driver":
            _out(_install_merge_driver(A.roots()[args.root] if args.root in A.roots() else args.root))
    except A.Refused as exc:
        print(f"artifact {args.verb}: REFUSED — {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
