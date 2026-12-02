"""A stand-in for the tester's proof runner, so the hollow's own clauses are proved in isolation.

Ticket bd1e927fdec8; outline 9.4.2.3.2.2. Akien, 2026-12-01: *"the reason we have machines and
tools is encapsulation. We can test them in isolation and then not need to test ajacent
components ... we validate the contract and are done"*, and *"the proxy is a very small
component that just provides contract isolation."*

WHAT IT ISOLATES. ``hollow.measure`` reverts files in a worktree and asks a proof runner which
declared teeth stay green. Its own contract is the plan: the anchor, which files are reverted,
how each is classified, the verdict arithmetic. The runner's contract (a real child process,
its timeout, its seal, the UNRAN teeth a host prints) is a different one, proved once at
``run_proof``'s own proofs. Measured 2026-12-02 by stack sampling under the seal: the real
runner was 86-94% of each plan-clause proof's wall, 90 to 190 s apiece, re-proving the
runner's contract dozens of times over.

THE RULE, and why a hollow build still reds through it (Law 8). The stand-in is told, per fixture
proof, which files each tooth depends on. A tooth is green exactly when every file it names
is identical in the worktree to the fixture repo's working copy: same bytes, same executable
bit, or absent in both. The hollow takes a file back to before the build, so a reverted file
reds the teeth that name it and only those. If measure's own logic stops reverting a file, or
reverts the wrong one, the teeth read differently, and the converted proof's assertion fails
exactly as it did against the real runner. The answer is computed from the worktree's state,
never stored, so the stand-in has no way to hand back a green the revert did not leave.

A tooth that names no file is a construction error and raises: it would be green under every
revert, which is the hollow green this module exists not to produce. A proof the stand-in was
not told about raises too, rather than reporting nothing.

Paths are relative to the worktree root. A name beginning ``../`` reaches the sibling the
hollow links beside the worktree (``../CairnCommons/...``), and is compared against the same
name beside the fixture repo.
"""
from __future__ import annotations

import os
from pathlib import Path

from cairn.tools.base.diagnostic import DiagnosticBase


class StandIn(DiagnosticBase):
    """``StandIn(repo_root, {proof_rel: {tooth: [file_rel, ...]}})``; pass it as ``tester=``."""

    def __init__(self, repo_root, teeth: dict[str, dict[str, list[str]]]):
        super().__init__()
        self.repo_root = Path(repo_root)
        self.teeth = {str(Path(rel).as_posix()): dict(m) for rel, m in teeth.items()}
        for rel, m in self.teeth.items():
            for tooth, files in m.items():
                if not files:
                    raise ValueError(
                        f"stand-in: tooth {tooth} of {rel} names no file, so it would read green "
                        f"under every revert. Name the files the fixture tooth reads.")
        self.calls: list[tuple[Path, dict]] = []

    def _locate(self, path: Path) -> tuple[str, Path]:
        posix = path.as_posix()
        for rel in self.teeth:
            if posix == rel or posix.endswith("/" + rel):
                root = Path(posix[: len(posix) - len(rel)].rstrip("/") or ".")
                return rel, root
        raise KeyError(f"stand-in: no teeth declared for proof {path}; known: {sorted(self.teeth)}")

    @staticmethod
    def _same(a: Path, b: Path) -> bool:
        ea, eb = a.exists(), b.exists()
        if not (ea or eb):
            return True
        if ea != eb:
            return False
        if a.read_bytes() != b.read_bytes():
            return False
        return (os.stat(a).st_mode & 0o111 != 0) == (os.stat(b).st_mode & 0o111 != 0)

    def run_proof(self, proof_path, *, sink: str, caller: str | None = None, timeout: int = 120,
                  isolation: str = "none", **kw) -> dict:
        path = Path(proof_path)
        self.calls.append((path, {"sink": sink, "caller": caller, "timeout": timeout,
                                  "isolation": isolation, **kw}))
        rel, wt = self._locate(path)
        green, red = [], []
        for tooth, files in self.teeth[rel].items():
            ok = all(self._same(wt / f, self.repo_root / f) for f in files)
            (green if ok else red).append(tooth)
        return {"evidence": {"teeth_green": sorted(green), "teeth_red": sorted(red),
                             "not_run_teeth": [], "returncode": 0 if not red else 1,
                             "stderr_tail": "", "conditions": {"timeout": timeout}}}
