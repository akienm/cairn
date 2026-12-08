"""Proof for ticket af444251c762, outcome 4: the commons machine's commit-only ask commits a
record whose working copy is git's CRLF rendering of its journaled bytes, and still refuses a
record whose bytes really moved (outline 9.4.15.2).

Measured 2026-12-08 on akienlivingroom (core.autocrlf=true): every Windows commons checkout
renders records CRLF (22,812 of 22,844 files), and the machine's pull --rebase --autostash
re-renders an uncommitted certificate the same way; _judge_commits hashed the working copy, so
it would read the rendering as a record changed around the door. It now asks the artifact
door's ``stands_at``.

The world is 0e9e494fbed3's: a scratch git commons with a bare origin and core.autocrlf=true in
its own config, the artifact door, the client's house and ``bus_client.reach`` pointed at it,
restored in ``finally``; the stub bus runs the real ``CommonsGate.queueme`` on a joined thread.

    bin/cairn test cairn/devices/codemother/machines/commons/proofs/test_the_commons_machine_commits_a_crlf_rendered_record.py
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"af444251c762": {"4": "test_a_crlf_rendered_record_commits_and_a_moved_one_refuses"}}

_VERB = "machines/commons/queueme"
_WRITER = "cairn/tools/base/gate_class.py:TransitionGate.certify"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


class _Participant:
    def post(self, **kw):
        return {"id": "post"}

    def request(self, **kw):
        raise AssertionError(f"the machine asked something: {kw}")


class _Red(Exception):
    def __init__(self, msg, findings=None):
        super().__init__(msg)
        self.findings = findings


class _World:
    def __init__(self) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-af44-commons-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false"), ("core.autocrlf", "true")):
            _git(self.commons, "config", k, v)
        (self.commons / "certificates").mkdir()
        (self.commons / "README").write_text("a scratch commons\n", encoding="utf-8")
        _git(self.commons, "add", "-A")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")
        from cairn.tools.artifact import artifact
        from cairn.tools import bus_client
        from cairn.devices.codemother.tools.commons_client import client
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO,
                                       "trail": self.base / "trail"})
        self._client, self._bus_client = client, bus_client
        self._house, self._reach = client.HOUSE, bus_client.reach
        self.requests: list[dict] = []
        bus_client.reach = lambda holder: self

    def request(self, **kw):
        """The bus: the real machine answers on its own thread, once housed."""
        self.requests.append(kw)
        assert self._client.HOUSE == self.commons, f"asked before the world was housed: {kw}"
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        assert kw.get("to") == "codemother" and kw.get("verb") == _VERB, kw
        gate = CommonsGate(participant=_Participant(), roots={"commons": str(self.commons)})
        envelope = {"id": f"ask-{len(self.requests)}", "sender": kw.get("sender"),
                    "verb": kw["verb"], "body": kw.get("body")}
        box: dict = {}

        def run():
            try:
                box["body"] = gate.queueme(envelope)
            except BaseException as exc:  # noqa: BLE001 — carried back to the asker
                box["error"] = exc

        th = threading.Thread(target=run, name="commons-machine")
        th.start()
        th.join()
        if "error" in box:
            raise box["error"]
        return {"body": box["body"]}

    def certify(self, target: str) -> Path:
        from cairn.tools.base.gate_class import TransitionGate
        from cairn.tools.gate import gate
        green = [gate.proved(identity="lane_a", expected=True, actual=True)]
        return Path(TransitionGate("proof_gate", exception_class=_Red).certify(
            green, ticket="af444251c762", target=target))

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_crlf_rendered_record_commits_and_a_moved_one_refuses():
    from cairn.tools.artifact import artifact
    from cairn.devices.codemother.tools.commons_client.client import CommonsAskRefused
    faults: list[str] = []
    w = _World()
    try:
        rendered = w.certify("PROVEME")   # unhoused: a scratch certify, uncommitted, asks nothing
        moved = w.certify("BUILDME")
        assert not w.requests, f"a scratch certify asked the machine: {w.requests}"
        for cert in (rendered, moved):
            assert b"\r\n" not in cert.read_bytes(), "certify did not write LF"
            cert.write_bytes(cert.read_bytes().replace(b"\n", b"\r\n"))
        moved.write_bytes(moved.read_bytes().rstrip(b"\r\n") + b" \r\n")
        rel_r = rendered.relative_to(w.commons).as_posix()
        rel_m = moved.relative_to(w.commons).as_posix()
        w._client.HOUSE = w.commons
        before = _git(w.commons, "rev-parse", "HEAD").strip()
        try:
            w._client.commit_all([(str(rendered), "certify", _WRITER)],
                                 "proof: a CRLF-rendered certificate")
        except CommonsAskRefused as exc:
            faults.append(f"the machine refused the CRLF rendering: {exc}")
        if _git(w.commons, "rev-parse", "HEAD").strip() == before:
            faults.append("no commit landed for the rendered record")
        else:
            blob = subprocess.run(["git", "-C", str(w.commons), "show", f"HEAD:{rel_r}"],
                                  capture_output=True, check=True).stdout
            want = artifact.last_sha(artifact.read_journal(w.commons.resolve()), rel_r)
            if hashlib.sha256(blob).hexdigest() != want:
                faults.append("the committed blob is not the journal's sha_after")
        head = _git(w.commons, "rev-parse", "HEAD").strip()
        try:
            w._client.commit_all([(str(moved), "certify", _WRITER)],
                                 "proof: a moved certificate")
            faults.append("the machine committed a record whose bytes moved")
        except CommonsAskRefused as exc:
            if "nothing committed" not in str(exc):
                faults.append(f"refused for another reason: {exc}")
        if _git(w.commons, "rev-parse", "HEAD").strip() != head:
            faults.append("a commit landed for the moved record")
    finally:
        w.close()
    assert not faults, "; ".join(faults)


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
