#!/usr/bin/env python3
"""Proof for ticket af444251c762, outcome 3: a certificate git re-checked out CRLF still
verifies; a certificate whose bytes really moved is still refused.

Measured 2026-12-08 on akienlivingroom (core.autocrlf=true): clearance refused cda2dec497f1 at
PROVEME, "its bytes are not the ones certify wrote ... changed around the door", while the
certificate's committed blob hashed exactly to the journal's sha_after. verify_certificate now
asks the artifact door's ``stands_at`` instead of hashing the working copy.

The world is a scratch commons (``artifact.set_diagnostic_roots``) with core.autocrlf=true in
its own git config; TransitionGate.certify writes the certificate LF through the door.

  (3) a certificate certified LF and committed, then checked out CRLF, verifies, as does an
      uncommitted one rewritten CRLF; the CRLF copy with one byte added is refused 'changed
      around the door'.

    bin/cairn test cairn/tools/base/proofs/test_a_crlf_checkout_of_a_certificate_still_verifies.py
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"af444251c762": {"3": "test_a_crlf_certificate_verifies_and_a_moved_one_refuses"}}

_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          text=True, env=_ENV).stdout


class _Red(Exception):
    def __init__(self, msg, findings=None):
        super().__init__(msg)
        self.findings = findings


def _certify(target: str) -> Path:
    from cairn.tools.base.gate_class import TransitionGate
    from cairn.tools.gate import gate
    green = [gate.proved(identity="lane_a", expected=True, actual=True)]
    return Path(TransitionGate("proof_gate", exception_class=_Red).certify(
        green, ticket="af444251c762", target=target))


def test_a_crlf_certificate_verifies_and_a_moved_one_refuses():
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base.gate_class import verify_certificate
    from cairn.tools.scratch.scratch import scratch_dir
    faults: list[str] = []
    with scratch_dir("cairn-af44-cert-") as t:
        tmp = Path(t)
        commons = tmp / "CairnCommons"
        (commons / "certificates").mkdir(parents=True)
        _git(commons, "init", "-q", "-b", "main")
        for k, v in (("user.email", "proof@example.invalid"), ("user.name", "proof"),
                     ("commit.gpgsign", "false"), ("core.autocrlf", "true")):
            _git(commons, "config", k, v)
        A.set_diagnostic_roots({"CairnCommons": commons, "cairn": _REPO, "parked": tmp / "parked"})
        try:
            cert = _certify("PROVEME")
            rel = cert.relative_to(commons).as_posix()
            assert b"\r\n" not in cert.read_bytes(), "certify did not write LF"
            assert verify_certificate(cert) == [], f"a fresh certificate: {verify_certificate(cert)}"
            _git(commons, "add", "-A")
            _git(commons, "commit", "-qm", "the certificate")
            cert.unlink()
            _git(commons, "checkout", "--", rel)
            crlf = cert.read_bytes()
            assert b"\r\n" in crlf, "the world did not render the certificate CRLF"
            got = verify_certificate(cert)
            if got:
                faults.append(f"the committed certificate re-checked out CRLF: {got}")
            loose = _certify("BUILDME")
            loose.write_bytes(loose.read_bytes().replace(b"\n", b"\r\n"))
            got = verify_certificate(loose)
            if got:
                faults.append(f"an uncommitted certificate rewritten CRLF: {got}")
            # one byte added where the JSON body cannot see it: only the door's answer reds it
            cert.write_bytes(crlf.rstrip(b"\r\n") + b" \r\n")
            got = verify_certificate(cert)
            if not any("changed around the door" in f for f in got):
                faults.append(f"a CRLF certificate with one byte added was not refused: {got}")
        finally:
            A.set_diagnostic_roots(None)
    assert not faults, "; ".join(faults)


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
