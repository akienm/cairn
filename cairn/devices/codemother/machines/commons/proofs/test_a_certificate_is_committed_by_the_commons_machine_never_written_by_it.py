"""Proof for ticket 0e9e494fbed3: a certificate TransitionGate.certify wrote is committed by codemother's
commons machine on a commit-only ask, and the machine writes none of it (outline 9.4.15.2).

TransitionGate.certify is the only writer of certificates/*.cert.json (jurisdiction.json; Akien
2026-10-27: "only a gate can write a certificate"), so the machine cannot land one through a
write ask without widening that. It commits instead: a path whose bytes are the journal's last
``sha_after`` for it, journaled with the verb and by the writer the ask names. Measured
2026-12-01: certificates reached the commons' history only through the voyage scripts' sweep
(cairn/devices/cc/scripts/commons_paths.py), with no Commons-Writer trailer.

The world is 73b68bf50b28's: a scratch git commons with a bare origin, the artifact door, the
client's house and ``bus_client.reach`` pointed at it, restored in ``finally``. The stub bus
answers by running the real ``CommonsGate.queueme`` on a joined thread.

    bin/cairn test cairn/devices/codemother/machines/commons/proofs/test_a_certificate_is_committed_by_the_commons_machine_never_written_by_it.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"0e9e494fbed3": {
    "1": "test_a_certified_certificate_is_one_commit_by_the_machine",
    "2": "test_a_path_whose_sha_verb_or_writer_does_not_match_is_refused_whole",
    "3": "test_any_other_writer_of_a_certificate_is_still_refused_at_the_door",
    "4": "test_the_commit_is_path_limited_and_carries_the_trailer",
    "5": "test_a_scratch_certify_asks_nothing",
}}

_VERB = "machines/commons/queueme"
_TRAILER = "Commons-Writer: codemother"
_WRITER = "cairn/tools/base/gate_class.py:TransitionGate.certify"
_TID = "a0c0ffee0001"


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


class _Bus:
    def __init__(self, answer) -> None:
        self.requests: list[dict] = []
        self._answer = answer

    def request(self, **kw):
        self.requests.append(kw)
        return self._answer(kw)


def _never(kw):
    raise AssertionError(f"asked the commons machine: {kw.get('body')}")


class _Red(Exception):
    def __init__(self, msg, findings=None):
        super().__init__(msg)
        self.findings = findings


class _World:
    """A scratch git commons (bare origin, a certificates/ set) with the artifact door, the
    client's house and ``bus_client.reach`` pointed at it until ``close``. The house stays the
    real one until ``house()``, so a world never housed is a scratch commons."""

    def __init__(self, label: str) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-cert-commit-proof-{label}-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false")):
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
        self.bus = _Bus(_never)
        bus_client.reach = lambda holder: self.bus

    def house(self) -> None:
        """The scratch commons is the house; the real machine answers on its own thread."""
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=_Participant(), roots={"commons": str(self.commons)})

        def answer(kw):
            assert kw.get("to") == "codemother" and kw.get("verb") == _VERB, kw
            envelope = {"id": f"ask-{len(self.bus.requests)}", "sender": kw.get("sender"),
                        "verb": kw["verb"], "body": kw.get("body")}
            box: dict = {}

            def run():
                try:
                    box["body"] = gate.queueme(envelope)
                except BaseException as exc:  # noqa: BLE001 — carried back to the asker
                    box["error"] = exc

            t = threading.Thread(target=run, name="commons-machine")
            t.start()
            t.join()
            if "error" in box:
                raise box["error"]
            return {"body": box["body"]}

        self._client.HOUSE = self.commons
        self.bus = _Bus(answer)

    def certify(self, target: str = "PROVEME") -> Path:
        from cairn.tools.base.gate_class import TransitionGate
        from cairn.tools.gate import gate
        green = [gate.proved(identity="lane_a", expected=True, actual=True)]
        return Path(TransitionGate("proof_gate", exception_class=_Red).certify(
            green, ticket=_TID, target=target))

    def commit_all(self, commits):
        return self._client.commit_all(commits, "proof: a commit-only ask")

    def head_count(self) -> int:
        return int(_git(self.commons, "rev-list", "--count", "HEAD").strip())

    def rel(self, p: Path) -> str:
        return p.relative_to(self.commons).as_posix()

    def asked(self) -> list[dict]:
        return [(r.get("body") or {}) for r in self.bus.requests]

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def _journal_rel(w: _World) -> str:
    from cairn.tools.artifact import artifact
    return w.rel(artifact.journal_path(w.commons.resolve()))


def test_a_certified_certificate_is_one_commit_by_the_machine():
    w = _World("one")
    try:
        w.house()
        before = w.head_count()
        cert = w.certify()
        asked = w.asked()
        assert len(asked) == 1, f"{len(asked)} asks for one certify: {asked}"
        assert "writes" not in asked[0], f"the ask carried writes, so the machine wrote: {asked[0]}"
        assert asked[0].get("commits") == [
            {"path": w.rel(cert), "verb": "certify", "writer": _WRITER}], asked[0]
        assert w.head_count() == before + 1, f"{w.head_count() - before} commits"
        assert _git(w.commons, "ls-files", "--", w.rel(cert)).strip() == w.rel(cert), \
            "the certificate is not in the commit"
        assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main"), \
            "the commit did not land on main"
        assert _git(w.commons, "status", "--porcelain", "--", "certificates").strip() == "", \
            "the certificate is left uncommitted"
    finally:
        w.close()


def test_a_path_whose_sha_verb_or_writer_does_not_match_is_refused_whole():
    from cairn.devices.codemother.tools.commons_client.client import CommonsAskRefused
    w = _World("refused")
    try:
        good = w.certify("BUILDME")      # housed only after: a scratch certify, uncommitted
        tampered = w.certify("PROVEME")
        tampered.write_bytes(tampered.read_bytes().replace(b'"proof_gate"', b'"forged_gate"'))
        w.house()
        before = w.head_count()
        cases = {
            "sha": [(good, "certify", _WRITER), (tampered, "certify", _WRITER)],
            "verb": [(good, "cast", _WRITER)],
            "writer": [(good, "certify", "cairn/tools/base/gate_class.py:TransitionGate.run")],
            "unjournaled": [(w.commons / "README", "cast", _WRITER)],
        }
        for name, commits in cases.items():
            try:
                w.commit_all(commits)
            except CommonsAskRefused:
                pass
            else:
                raise AssertionError(f"the {name} mismatch was committed")
            assert w.head_count() == before, f"the {name} mismatch committed something"
        assert _git(w.commons, "ls-files", "--", "certificates").strip() == "", \
            "a certificate entered the index on a refused ask"
        assert len(w.asked()) == len(cases), w.asked()
    finally:
        w.close()


def test_any_other_writer_of_a_certificate_is_still_refused_at_the_door():
    from cairn.tools.artifact import artifact
    rules = [r for r in artifact.jurisdiction()["roots"]["CairnCommons"]["records"]
             if "certificates" in json.dumps(r)]
    assert rules and all(r.get("writer") == _WRITER and r.get("verbs") == ["certify"]
                         for r in rules), f"the certificates rule moved: {rules}"
    w = _World("door")
    try:
        w.house()
        cert = w.commons / "certificates" / f"{_TID}-PROVEME-forged.cert.json"
        try:
            artifact.write(cert, json.dumps({"kind": "certificate"}) + "\n", verb="certify",
                           why="proof: certify from a proof, not the gate")
        except artifact.Refused:
            pass
        else:
            raise AssertionError("the door let a proof write a certificate")
        assert not cert.exists(), "a forged certificate stands"
        assert w.asked() == [], f"a refused write asked the machine: {w.asked()}"
    finally:
        w.close()


def test_the_commit_is_path_limited_and_carries_the_trailer():
    w = _World("limited")
    try:
        w.house()
        stray = w.commons / "scratch-dirt.txt"
        stray.write_text("a peer's dirt\n", encoding="utf-8")
        _git(w.commons, "add", "--", stray.name)
        cert = w.certify()
        files = set(_git(w.commons, "show", "--name-only", "--format=", "HEAD").split())
        assert files == {w.rel(cert), _journal_rel(w)}, f"the commit holds {sorted(files)}"
        body = _git(w.commons, "log", "-1", "--format=%B")
        assert _TRAILER in body and "Asked-by:" in body, f"the commit message: {body!r}"
        assert stray.name in _git(w.commons, "diff", "--cached", "--name-only"), \
            "the peer's staged dirt was swept or dropped"
    finally:
        w.close()


def test_a_scratch_certify_asks_nothing():
    w = _World("scratch")
    try:
        before = w.head_count()
        cert = w.certify()
        assert cert.is_file(), "the scratch certificate was not written"
        assert w.bus.requests == [], f"a scratch certify asked: {w.bus.requests}"
        assert w.head_count() == before, "a scratch certify was committed"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["0e9e494fbed3"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['0e9e494fbed3']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
