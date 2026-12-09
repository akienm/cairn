"""The lab's landing: a recompile reaches the house commons through its one writer.

Ticket 09b1565a2045. ``copy_to_lab`` writes the lab in place, and in the house commons that left
regenerated copies as uncommitted dirt: the next ``git pull`` aborted on local changes (measured on
akienyoga9i and akienasus). The house commons has one writer, codemother's commons machine (outline
9.4.15), so the gate may not commit the lab itself either. ``recompile`` compiles into a scratch dir,
diffs that against the lab, and hands the difference to ``commons_client.write_all`` as ONE ask:

- a copy that is new, changed, or already dirty in the lab's git tree is a write;
- a lab file the compile no longer holds (names prefixed ``_`` or ``.`` excepted, as in
  ``copy_to_lab``) is a removal, content None (the machine lands it in the same commit, ticket
  f395dba8d24b).

Under the house the machine writes, commits and pushes; anywhere else ``write_all`` writes in place
through the artifact door, which is what the gate always did for a scratch tree. A refused or
unanswered ask is never raised: one line goes to the gate's log naming the refusal and every lab
path it left unlanded (Law 7), the house lab is left as it was, and the caller goes on.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from cairn.tools.base import address

WHY = "intentions-congruency-lab recompiled"
VERB = "lab"


def _log_path() -> Path:
    return Path(os.environ.get("CAIRN_LOG_DIR") or address.resolve("instance/" + address.LOGS)) / "recompile-gate.log"


def _log(line: str) -> None:
    p = _log_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {line}\n")
    except OSError:
        pass


def _dirty(lab: Path) -> set[str]:
    """Names under ``lab`` that its git tree shows modified or untracked; empty outside git or without it."""
    if not lab.is_dir():
        return set()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        out = subprocess.run(["git", "-C", str(lab), "ls-files", "-z", "--modified", "--others",
                              "--exclude-standard", "."], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", env=env)
    except OSError:          # no git on PATH: nothing can be dirty in a tree git cannot read
        return set()
    if out.returncode != 0:
        return set()
    return {n for n in out.stdout.split("\0") if n and "/" not in n}


def plan(commons_root: str | None = None, code_root: str | None = None,
         out_dir: str | None = None) -> tuple[Path, list[tuple[Path, str, str | None]]]:
    """``(lab, [(path, verb, content or None)])``: what the lab needs to equal a fresh compile."""
    from cairn.tools.intentions_model_compiler.compiler import _default_roots, copy_to_lab, lab_path
    d_commons, d_code = _default_roots()
    commons_root = commons_root or d_commons
    code_root = code_root or d_code
    lab = Path(out_dir or lab_path(commons_root)).resolve()
    with tempfile.TemporaryDirectory(prefix="cairn-lab-compile-") as tmp:
        got = copy_to_lab(commons_root=commons_root, code_root=code_root, out_dir=tmp)
        fresh = {n: (Path(tmp) / n).read_bytes() for n in got["copied"]}
    dirty = _dirty(lab)
    writes: list[tuple[Path, str, str | None]] = []
    for name, blob in sorted(fresh.items()):
        p = lab / name
        if name in dirty or not p.is_file() or p.read_bytes() != blob:
            writes.append((p, VERB, blob.decode("utf-8")))
    if lab.is_dir():
        for name in sorted(os.listdir(lab)):
            if name.startswith(("_", ".")) or name in fresh:
                continue
            if (lab / name).is_file():
                writes.append((lab / name, VERB, None))
    return lab, writes


def recompile(commons_root: str | None = None, code_root: str | None = None,
              out_dir: str | None = None, *, bus=None, house=None) -> dict:
    """Bring the lab to a fresh compile in one ask of the commons machine (or in place off the house).

    Returns ``{"lab", "written", "removed", "asked", "landed", "sha", "refused"}``; never raises for
    a refused ask, which is logged instead."""
    lab, writes = plan(commons_root, code_root, out_dir)
    said = {"lab": str(lab),
            "written": [p.name for p, _, c in writes if c is not None],
            "removed": [p.name for p, _, c in writes if c is None],
            "asked": bool(writes), "landed": not writes, "sha": None, "refused": None}
    if not writes:
        return said
    from cairn.devices.codemother.tools.commons_client import client
    try:
        said["sha"] = client.write_all(writes, WHY, bus=bus, house=house)
        said["landed"] = True
    except Exception as exc:  # a refusal, a bounce, no bus: logged, never raised (the gate never blocks)
        said["refused"] = f"{type(exc).__name__}: {exc}"
        _log(f"recompile-gate FAILED to land the lab at {lab}: {said['refused']} | "
             f"unlanded writes: {', '.join(said['written']) or '-'} | "
             f"unlanded removals: {', '.join(said['removed']) or '-'}")
    return said
