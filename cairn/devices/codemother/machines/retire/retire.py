"""cairn codemother retire <path>... — delete code, checking its callers in the same act (ticket
750ead1af9c1; outline 1.3.7.1.1, Akien 2026-11-17).

A caller is told from a mention by running proofs, never by reading text: the proofs among the
files that name a target, plus the proofs of each component whose code names it, run once with the
targets in place and once with them moved aside. A proof green before and red after is a caller,
and every target goes back. A proof already red before cannot measure anything and is reported as
such, as is a code namer with no proof to run. Nothing checks afterwards, and nothing is committed.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs

USAGE = ("usage: cairn codemother retire <path>... [--ticket <id>]   (repo-relative paths to delete)\n"
         "       cairn codemother retire --restored <anchor> --ticket <id> <path>... [--needle <word>]...\n"
         "       cairn codemother retire --tooth <proof>::<tooth> --to <proof>... --ticket <id>")
RECORD_DIR = "measurements/retire"
_SKIP_DIRS = {"__pycache__", "validations"}
_RECORDS = {"history.json", "state.json"}
_CODE_SUFFIXES = {".py", ".sh"}


def _rel(repo: Path, p: Path) -> str:
    return p.relative_to(repo).as_posix()


STEM_MIN = 8


def needles(target: str) -> list[str]:
    """What a namer would hold: the repo path, for code under cairn/ or skills/ its dotted module,
    and for a data file its stem.

    A DATA FILE IS READ BY ITS STEM (ticket 8bf70373f63d): a sieve seed is loaded through a glob and
    looked up by name (inspector.py: ``sieve_seeds().get(_RETIRED)``), so its path and module are
    written nowhere. A stem under STEM_MIN characters (config, index) is too common to tell a reader
    from an unrelated file and is left out."""
    out = [target.rstrip("/")]
    t = out[0]
    if t.split("/", 1)[0] in ("cairn", "skills"):
        mod = t[:-3] if t.endswith(".py") else t
        if not mod.endswith("__init__"):
            out.append(mod.replace("/", "."))
    stem = Path(t).stem
    if not _is_code(t) and len(stem) >= STEM_MIN and stem not in out:
        out.append(stem)
    return out


def _is_proof(rel: str) -> bool:
    parts = rel.split("/")
    return len(parts) >= 2 and parts[-2] == "proofs" and parts[-1].startswith("test_") \
        and parts[-1].endswith(".py")


def _is_code(rel: str) -> bool:
    return Path(rel).suffix in _CODE_SUFFIXES or "/bin/" in f"/{rel}"


def namers(repo: Path, targets: list[str], extra=()) -> list[str]:
    """Repo files whose text holds a target's needle. Records of truth (history.json, state.json,
    validations/, verdict-*.json), dot-files, dot-folders, caches and the targets themselves are
    never namers: they name what passed through, they do not call it."""
    repo = Path(repo)
    tset = {t.rstrip("/") for t in targets}
    ns = [n for t in targets for n in needles(t)] + [n for n in extra if n]
    hits: list[str] = []
    for root, dirs, files in os.walk(repo):
        rr = Path(root)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in _SKIP_DIRS
                         and not d.endswith(".egg-info") and _rel(repo, rr / d) not in tset)
        for f in sorted(files):
            if f.startswith(".") or f in _RECORDS or (f.startswith("verdict-") and f.endswith(".json")):
                continue
            p = rr / f
            rel = _rel(repo, p)
            if rel in tset:
                continue
            try:
                text = p.read_text(errors="ignore")
            except OSError:
                continue
            if any(n in text for n in ns):
                hits.append(rel)
    return hits


def _component_dir(repo: Path, rel: str) -> Path | None:
    """The nearest ancestor of ``rel`` holding intention+why.json, or None."""
    d = (repo / rel).parent
    while d != repo and repo in d.parents:
        if (d / "intention+why.json").exists():
            return d
        d = d.parent
    return None


def _component_proofs(repo: Path, rel: str) -> list[str]:
    """Every proofs/test_*.py of the nearest ancestor holding intention+why.json."""
    d = _component_dir(repo, rel)
    pd = d / "proofs" if d is not None else None
    return sorted(_rel(repo, p) for p in pd.glob("test_*.py")) if pd is not None and pd.is_dir() else []


def proofs_for(repo: Path, names: list[str]) -> tuple[list[str], list[str], list[str]]:
    """(proofs to run, code namers with no proof, prose namers not run)."""
    repo = Path(repo)
    proofs: list[str] = []
    unmeasured: list[str] = []
    not_run: list[str] = []
    # THE PROOFS THAT NAME THE TARGET ARE THE MEASURE (ticket 8bf70373f63d; outline 1.3.7.1.1.1): a
    # code namer adds its component's proofs only when none of that component's proofs is itself a
    # namer. Measured 2026-12-08: one stem-named seed reran all 63 build_inspector proofs twice.
    named_in = {_component_dir(repo, r) for r in names if _is_proof(r)}
    for rel in names:
        if _is_proof(rel):
            found = [rel]
        elif _is_code(rel):
            found = _component_proofs(repo, rel)
            if not found:
                unmeasured.append(rel)
            elif _component_dir(repo, rel) in named_in:
                found = []
        else:
            not_run.append(rel)
            continue
        proofs.extend(p for p in found if p not in proofs)
    return proofs, unmeasured, not_run


def tester_runner(repo: Path, proofs: list[str]) -> dict[str, str]:
    """Each proof through the tester's door, one at a time; its exit code is the verdict."""
    out: dict[str, str] = {}
    for p in proofs:
        r = subprocess.run([str(Path(repo) / "bin" / "cairn"), "test", p], cwd=repo,
                           capture_output=True, text=True, **windowless_kwargs())
        out[p] = "green" if r.returncode == 0 else "red"
    return out


def forwarders(commons: Path, targets: list[str]) -> list[str]:
    """Tickets whose forwarding order sends a retired address TO a target. The census proofs read
    those orders as live pointers (cairn.tools.base.watchme_spec.forwarded_paths: `to` must be
    present), so each one is a caller no text search of the repo can see (measured 2026-11-17:
    ten ticket records forwarded to the stays-gone proof this command's first use retired)."""
    tset = {t.rstrip("/") for t in targets}
    out: list[str] = []
    td = Path(commons) / "tickets"
    for f in sorted(td.glob("*.json")) if td.is_dir() else []:
        try:
            doc = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        order = doc.get("forwarding") if isinstance(doc, dict) else None
        if not isinstance(order, dict):
            continue
        for old, entry in order.items():
            if isinstance(entry, dict) and str(entry.get("to", "")).rstrip("/") in tset:
                out.append(f"{f.relative_to(commons).as_posix()} forwards {old}")
    return out


def _is_record(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return "/validations/" in f"/{rel}" or name in _RECORDS or name == "intention+why.json"


def door_remover(repo: Path, rel: str) -> None:
    subprocess.run([str(Path(repo) / "bin" / "cairn"), "artifact", "remove", rel, "--why",
                    "retired by cairn codemother retire: its callers were checked in the act "
                    "(outline 1.3.7.1.1)"], cwd=repo, check=True, capture_output=True, text=True, **windowless_kwargs())


def _blank(targets: list[str], extra: list[str] | None = None) -> dict:
    return {"exit": 2, "retired": [], "restored": [], "namers": [], "proofs_green": [],
            "callers": [], "red_before": [], "unmeasured": [], "not_run": [], "missing": [],
            "needles": [n for t in targets for n in needles(t)] + list(extra or []),
            "before": {}, "after": {}}


def retire(repo, targets: list[str], runner=None, commons=None, remover=None) -> dict:
    repo = Path(repo).resolve()
    commons = Path(commons) if commons is not None else repo.parent / "CairnCommons"
    runner = runner or tester_runner
    targets = [t.rstrip("/") for t in targets]
    rep = _blank(targets)
    rep["missing"] = [t for t in targets if not (repo / t).exists()]
    if not targets or rep["missing"]:
        return rep
    rep["callers"] = forwarders(commons, targets)
    if rep["callers"]:
        rep["restored"] = targets          # nothing was moved: a forwarding order is a caller
        rep["exit"] = 1
        return rep
    rep["namers"] = namers(repo, targets)
    proofs, rep["unmeasured"], rep["not_run"] = proofs_for(repo, rep["namers"])
    before = runner(repo, proofs) if proofs else {}
    rep["before"] = dict(before)
    rep["red_before"] = [p for p in proofs if before.get(p) != "green"]
    live = [p for p in proofs if before.get(p) == "green"]
    with tempfile.TemporaryDirectory(prefix="cairn-retire-") as aside:
        moved = []
        for i, t in enumerate(targets):
            dst = Path(aside) / str(i)
            shutil.move(str(repo / t), str(dst))
            moved.append((t, dst))
        after = runner(repo, live) if live else {}
        rep["after"] = dict(after)
        rep["callers"] = [p for p in live if after.get(p) != "green"]
        if rep["callers"]:
            for t, dst in moved:
                shutil.move(str(dst), str(repo / t))
            rep["restored"] = targets
            rep["exit"] = 1
            return rep
        # a record of truth leaves only through its door, which journals the removal (ticket
        # 30531f6e1c5d): put it back and let the artifact door remove it
        for t, dst in moved:
            if _is_record(t):
                shutil.move(str(dst), str(repo / t))
                (remover or door_remover)(repo, t)
    rep["proofs_green"] = live
    rep["retired"] = targets
    rep["exit"] = 0
    return rep


# ── the record: the report, kept (ticket 7d2c7178ee9f; outline 9.4.2.3.2.3) ────────────────────
# A deletion-only build has no reversion tooth to earn: the only tooth that reds when a deletion is
# reverted is a proof that the thing stays gone, which 1.3.7.1.1 calls history kept as code. So the
# hollow judges such a build on what retire measured in the act, and that needs the report kept.
# Without --ticket nothing is written, as before (750ead1af9c1).

def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          **windowless_kwargs())


def _head(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _default_writer():
    """commons_client.write_all, bound at call time: codemother's commons machine is the house
    commons' one writer (outline 9.4.15), and a scratch commons goes through the artifact door."""
    from cairn.devices.codemother.tools.commons_client import client
    return client.write_all


def record_path(commons: Path, ticket: str) -> Path:
    from datetime import datetime, timezone
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return Path(commons) / RECORD_DIR / f"{ticket}-{stamp}.json"


def record_body(rep: dict, *, ticket: str, anchor: str, head: str, mode: str) -> dict:
    return {"ticket": ticket, "mode": mode, "anchor": anchor, "head": head,
            "targets": rep.get("targets") or rep.get("retired") or rep.get("restored") or [],
            **{k: v for k, v in rep.items() if k != "targets"}}


def write_record(rep: dict, *, ticket: str, commons: Path, anchor: str, head: str, mode: str,
                 writer=None, also: list | None = None) -> Path:
    """Write the report as ``measurements/retire/<ticket>-<UTC stamp>.json``, with ``also`` (more
    writes of the same act) in ONE write_all, so the record and what it changed land together."""
    path = record_path(commons, ticket)
    body = record_body(rep, ticket=ticket, anchor=anchor, head=head, mode=mode)
    rep["record"] = path.relative_to(commons).as_posix()
    writes = [(str(path), "measurement", json.dumps(body, indent=2, sort_keys=True) + "\n")]
    writes += list(also or [])
    (writer if writer is not None else _default_writer())(writes, f"retire record for {ticket} ({mode}): callers "
                                          f"{rep.get('callers') or 'none'}")
    return path


# ── --restored: a deletion already made (D2) ──────────────────────────────────────────────────

def exec_runner(house: Path):
    """Each proof run inside ``wt`` through the house tester's --exec door, one at a time; the exit
    code is the verdict. A worktree never runs its own bin/cairn."""
    def run(wt, proofs):
        out = {}
        for p in proofs:
            r = subprocess.run([str(Path(house) / "bin" / "cairn"), "test", "--exec",
                                f"cd {wt} && env PYTHONPATH=. python3 {p}"], cwd=house,
                               capture_output=True, text=True, **windowless_kwargs())
            out[p] = "green" if r.returncode == 0 else "red"
        return out
    return run


def retire_restored(repo, anchor: str, targets: list[str], *, extra_needles=(), runner=None,
                    commons=None) -> dict:
    """Judge a deletion already made. A scratch worktree at HEAD gets each target's bytes from
    ``anchor`` (before) and HEAD's own (after); the proofs of the files naming a target or a needle
    run in both, and one green before and red after is a caller. Nothing in ``repo`` changes."""
    from cairn.tools.scratch.scratch import scratch_worktree
    repo = Path(repo).resolve()
    commons = Path(commons) if commons is not None else repo.parent / "CairnCommons"
    targets = [t.rstrip("/") for t in targets]
    rep = _blank(targets, list(extra_needles))
    rep["targets"] = list(targets)
    rep["missing"] = [t for t in targets      # a file at the anchor; a directory names its files
                      if _git(repo, "cat-file", "-t", f"{anchor}:{t}").stdout.strip() != "blob"]
    if not targets or rep["missing"]:
        return rep
    # A FORWARD INTO A FILE THAT SURVIVES still resolves (ticket bc36d116e720; outline 9.4.14.1):
    # a within-file deletion leaves its target at HEAD, so only a target gone at HEAD breaks one.
    gone = [t for t in targets if _git(repo, "cat-file", "-t", f"HEAD:{t}").stdout.strip() != "blob"]
    rep["callers"] = forwarders(commons, gone)
    if rep["callers"]:
        rep["exit"] = 1
        return rep
    runner = runner or exec_runner(repo)
    wt = scratch_worktree(_head(repo), repo_root=repo, prefix="cairn-retire-")
    beside = wt.parent / "CairnCommons"
    if commons.is_dir() and not beside.exists():
        beside.symlink_to(commons.resolve(), target_is_directory=True)
    try:
        at_head = {t: (wt / t).exists() for t in targets}
        for t in targets:
            blob = subprocess.run(["git", "-C", str(wt), "show", f"{anchor}:{t}"],
                                  capture_output=True, **windowless_kwargs())
            (wt / t).parent.mkdir(parents=True, exist_ok=True)
            (wt / t).write_bytes(blob.stdout)
        rep["namers"] = namers(wt, targets, extra_needles)
        proofs, rep["unmeasured"], rep["not_run"] = proofs_for(wt, rep["namers"])
        before = runner(wt, proofs) if proofs else {}
        rep["before"] = dict(before)
        rep["red_before"] = [p for p in proofs if before.get(p) != "green"]
        live = [p for p in proofs if before.get(p) == "green"]
        for t in targets:
            if at_head[t]:
                _git(wt, "checkout", "HEAD", "--", t)
            else:
                (wt / t).unlink()
        after = runner(wt, live) if live else {}
        rep["after"] = dict(after)
        rep["callers"] = [p for p in live if after.get(p) != "green"]
        rep["proofs_green"] = [p for p in live if p not in rep["callers"]]
        rep["exit"] = 1 if rep["callers"] else 0
        if not rep["callers"]:
            rep["retired"] = list(targets)
        return rep
    finally:
        if beside.is_symlink():
            beside.unlink()
        _git(repo, "worktree", "remove", "--force", str(wt))
        shutil.rmtree(wt.parent, ignore_errors=True)
        _git(repo, "worktree", "prune")


# ── --tooth: a retired tooth's citing clauses handed to its neighbours' seals (D6) ────────────

def _ticket_plan(commons: Path, tid: str) -> Path | None:
    td = Path(commons) / "tickets"
    hits = [p for p in sorted(td.glob(f"{tid}-*.json"))
            if not p.name.endswith(".state.json")] if td.is_dir() else []
    return hits[0] if len(hits) == 1 else None


def _scoped(to: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    """``--to P`` stands for every citing clause; ``--to TICKET[.CLAUSE]=P`` for one."""
    every, only = [], {}
    for one in to:
        if "=" in one:
            key, p = one.split("=", 1)
            only.setdefault(key, []).append(p)
        else:
            every.append(one)
    return every, only


def retire_tooth(repo, spec: str, to: list[str], *, ticket: str, commons=None, writer=None,
                 today: str | None = None) -> dict:
    """Re-point every (ticket, clause) the proof's PROVES cites ``tooth`` for to neighbour proofs,
    in one record and one write: the record carries ``repoints``, and each citing ticket gains one
    measured row naming the record and each neighbour's validation. Refused, with nothing
    written, while any citing clause is left with no neighbour or a neighbour is not on disk. The
    tooth itself is deleted by the build that asks (the path form stays the only remover)."""
    from datetime import date
    from cairn.tools.proof_coverage.proof_coverage import declared
    from cairn.tools.validation_store.validation_store import validations_path_for
    repo = Path(repo).resolve()
    commons = Path(commons) if commons is not None else repo.parent / "CairnCommons"
    rep = _blank([])
    rep.update({"targets": [spec], "repoints": [], "refused": []})
    proof, _, tooth = spec.partition("::")
    if not tooth or not (repo / proof).is_file():
        rep["missing"] = [spec]
        return rep
    every, only = _scoped(to)
    pairs = [(tid, c) for tid, m in sorted(declared(repo / proof).items())
             for c, t in sorted(m.items()) if t == tooth]
    for tid, c in pairs:
        ns = list(dict.fromkeys(every + only.get(tid, []) + only.get(f"{tid}.{c}", [])))
        if not ns:
            rep["refused"].append(f"{tid} clause {c} cites {spec} and no --to names a neighbour for it")
        for n in ns:
            if not (repo / n).is_file():
                rep["refused"].append(f"{tid} clause {c}: the neighbour {n} is not on disk")
        rep["repoints"].append({"ticket": tid, "clause": c, "tooth": spec, "neighbours": ns})
    plans = {}
    for tid in sorted({tid for tid, _ in pairs}):
        plans[tid] = _ticket_plan(commons, tid)
        if plans[tid] is None:
            rep["refused"].append(f"{tid}: no single ticket plan under {commons}/tickets")
    if rep["refused"]:
        rep["exit"] = 1
        return rep
    path = record_path(commons, ticket)
    rel = path.relative_to(commons).as_posix()
    also = []
    for tid, plan in plans.items():
        doc = json.loads(plan.read_text(encoding="utf-8"))
        rows = doc.get("measured") if isinstance(doc.get("measured"), list) else []
        for r in rep["repoints"]:
            if r["ticket"] != tid:
                continue
            seals = [Path(validations_path_for(str(repo / n))).relative_to(repo).as_posix()
                     for n in r["neighbours"]]
            rows.append({"when": today or date.today().isoformat(),
                         "saw": f"clause {r['clause']}'s tooth {spec} was retired by {ticket}; the "
                                f"clause now stands on {', '.join(r['neighbours'])}",
                         "how": f"cairn codemother retire --tooth, record {rel}; the neighbours' "
                                f"seals: {', '.join(seals)}"})
        doc["measured"] = rows
        also.append((str(plan), "cast", json.dumps(doc, indent=2, ensure_ascii=False) + "\n"))
    rep["exit"] = 0
    head = _head(repo)
    body = record_body(rep, ticket=ticket, anchor=head, head=head, mode="tooth")
    rep["record"] = rel
    (writer if writer is not None else _default_writer())(
        [(str(path), "measurement", json.dumps(body, indent=2, sort_keys=True) + "\n")] + also,
        f"retire record for {ticket}: {spec} re-pointed for {len(pairs)} citing clause(s)")
    return rep


def _report(rep: dict) -> str:
    lines = []
    if rep["exit"] == 2:
        lines.append(USAGE)
        for m in rep["missing"]:
            lines.append(f"  missing  {m}")
        return "\n".join(lines)
    head = "RETIRED" if rep["exit"] == 0 else "RESTORED — a caller turned red with the targets gone"
    lines.append(head)
    for t in rep["retired"] or rep["restored"]:
        lines.append(f"  {'deleted ' if rep['exit'] == 0 else 'restored'}  {t}")
    for c in rep["callers"]:
        lines.append(f"  CALLER   {c}")
    for p in rep["proofs_green"]:
        lines.append(f"  green    {p}")
    for p in rep["red_before"]:
        lines.append(f"  UNMEASURED (red before the deletion)  {p}")
    for p in rep["unmeasured"]:
        lines.append(f"  UNMEASURED (code with no proof)  {p}")
    for p in rep["not_run"]:
        lines.append(f"  names it, not run  {p}")
    if rep["exit"] == 0:
        lines.append("nothing committed: commit the deletion by path")
    return "\n".join(lines)


def _flags(argv: list[str]) -> tuple[dict, list[str]]:
    """``--ticket/--restored/--tooth`` take one value, ``--needle/--to`` repeat; the rest are
    targets. A flag with no value lands as "" so the caller refuses it by name."""
    one, many = ("--ticket", "--restored", "--tooth"), ("--needle", "--to")
    got: dict = {"--needle": [], "--to": []}
    rest: list[str] = []
    it = iter(argv)
    for a in it:
        if a in one:
            got[a] = next(it, "")
        elif a in many:
            got[a].append(next(it, ""))
        else:
            rest.append(a)
    return got, rest


def main(argv: list[str], *, repo=None, commons=None, runner=None, writer=None) -> int:
    f, rest = _flags(argv)
    targets = [a for a in rest if not a.startswith("-")]
    ticket = f.get("--ticket")
    bad = [k for k in ("--ticket", "--restored", "--tooth") if f.get(k) == ""]
    bad += [k for k in ("--needle", "--to") if "" in f[k]]
    if any(a in ("-h", "--help") for a in argv) or bad or \
            (f.get("--tooth") is None and not targets) or \
            ((f.get("--restored") or f.get("--tooth")) and not ticket) or \
            (f.get("--tooth") and not f["--to"]):
        print(USAGE + (f"\n(missing a value: {', '.join(bad)})" if bad else ""), file=sys.stderr)
        return 2
    repo = Path(repo) if repo is not None else Path(__file__).resolve().parents[5]
    commons = Path(commons) if commons is not None else repo.parent / "CairnCommons"
    if f.get("--tooth"):
        rep = retire_tooth(repo, f["--tooth"], f["--to"], ticket=ticket, commons=commons,
                           writer=writer)
        for r in rep.get("refused") or []:
            print(f"refused: {r}", file=sys.stderr)
        for r in (rep.get("repoints") or []) if rep["exit"] == 0 else []:
            print(f"re-pointed: {r['ticket']} clause {r['clause']} -> {', '.join(r['neighbours'])}")
        if rep.get("record"):
            print(f"record: {rep['record']}")
        return rep["exit"]
    if f.get("--restored"):
        rep = retire_restored(repo, f["--restored"], targets, extra_needles=f["--needle"],
                              runner=runner, commons=commons)
        mode, anchor = "restored", f["--restored"]
    else:
        rep = retire(repo, targets, runner=runner, commons=commons)
        mode, anchor = "path", _head(repo) if ticket else ""
    if ticket and rep["exit"] != 2:
        write_record(rep, ticket=ticket, commons=commons, anchor=anchor, head=_head(repo),
                     mode=mode, writer=writer)
    print(_report(rep), file=sys.stderr if rep["exit"] == 2 else sys.stdout)
    if rep.get("record"):
        print(f"record: {rep['record']}")
    return rep["exit"]

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
