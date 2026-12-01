"""gate_class — the block-general gate abstraction.

One class, instantiable per-gate with config. Every gate in the system:
1. Has a name (identity — a proof record or notification says WHO)
2. Verdicts a proof record: expected == actual for every entry, no oracle
3. Returns (note, record) on green; raises its exception on red

The inspect step is domain-specific — each gate brings its own. The class
owns the verdict and the raise, and those two are the gate pattern: the
part that was replicated five times in transitions.py and is now stated
once.

build_inspector is the FIRST TENANT, not the owner (the relation ruling
2026-08-07-the-nest-is-block-general applies here the same way). A tenant
derives its proof record however its domain demands, then verdicts it
HERE.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import shutil
import sys
import time
from pathlib import Path

from cairn.tools.base.diagnostic import DiagnosticBase
from cairn.tools.gate import gate

# Where the live commons stands, beside this repo — the patch point a proof rebinds to point
# the guard at its own world (ticket 7c41e2b09d5a D4). Read at call time.
_LIVE_COMMONS = Path(__file__).resolve().parents[3].parent / "CairnCommons"
_TRANSITIONS = Path(__file__).resolve().parent / "transitions.py"


class CertifyRefused(Exception):
    """certify was asked to write a live certificate from outside the crossing.

    Akien, 2026-10-27: *"only a gate can write a certificate. how we get there is less
    important to me than that you bump your nose if you try"*. The door pins the writer to
    TransitionGate.certify; this pins certify's caller to transitions.emit, so a hand (an LLM
    calling certify itself) cannot mint a live certificate of findings no crossing measured
    (ticket 7c41e2b09d5a)."""


def _under_emit() -> bool:
    """True when transitions.emit is on the call stack."""
    f = sys._getframe(1)
    while f is not None:
        code = f.f_code
        if code.co_qualname == "emit" and Path(code.co_filename).resolve() == _TRANSITIONS:
            return True
        f = f.f_back
    return False


CERT_WRITER = "cairn/tools/base/gate_class.py:TransitionGate.certify"


class TransitionGate(DiagnosticBase):
    """A named, instantiated gate at the block-general level.

    Config: name (identity), exception_class (what to raise on red).
    Contract: run(record) -> (note, record) on green, raise on red.
    """

    def __init__(self, name: str, *, exception_class: type,
                 notifies: str = "harbor_master"):
        self.name = name
        self.exception_class = exception_class
        self.notifies = notifies
        self._tree: Path | None = None

    def run(self, record: list[dict], *,
            note: str | None = None,
            red_fn=None) -> tuple[str, list[dict]]:
        """The verdict, rendered: (note, record) or raise.

        record: list of gate.proved() entries — the proof the gate inspected.
        note: clean note for the journal. Default renders from the record.
        red_fn: callable(record, bad) -> str for the refusal message. Default
                renders from the mismatches.
        """
        bad = [e for e in record if not gate.passed(e)]
        self._collect_feedback(record, bad)
        if bad:
            msg = red_fn(record, bad) if red_fn else self._default_red(bad, record)
            raise self.exception_class(msg, self._extract_findings(bad))
        return (note or self._default_note(record), record)

    def certify(self, record: list[dict], *, ticket: str, target: str) -> Path:
        """Verdict the record, then write a certificate of it — the only writer there is.

        Only a gate can write a certificate (Akien, 2026-10-27: *"only a gate can write a
        certificate. how we get there is less important to me than that you bump your nose
        if you try"*). The door's jurisdiction names this method as the certificates'
        writer, so a write from anywhere else is refused there, not here (5dc4d8a0b4d2).
        Against the live commons, certify itself refuses unless transitions.emit is on the
        stack, so the findings a live certificate holds are always the ones a crossing's
        seats measured (CertifyRefused, ticket 7c41e2b09d5a)."""
        from cairn.tools.artifact import artifact as door
        commons = Path(door.roots()["CairnCommons"]).resolve()
        if commons == Path(_LIVE_COMMONS).resolve() and not _under_emit():
            caller = sys._getframe(1).f_code
            raise CertifyRefused(
                "certify writes a live certificate only inside transitions.emit; called from "
                "%s:%s" % (caller.co_filename, caller.co_qualname))
        self.run(record)
        certified_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        root = door.roots()["CairnCommons"]
        repo = Path(__file__).resolve().parents[3]
        gate_code = []
        for cls in type(self).__mro__:
            if cls is object:
                continue
            src = Path(inspect.getsourcefile(cls)).resolve()
            try:
                rel = src.relative_to(repo).as_posix()
            except ValueError:
                rel = str(src)
            gate_code.append({"path": rel, "sha256": hashlib.sha256(src.read_bytes()).hexdigest()})
        body = {"kind": "certificate", "gate": self.name, "ticket": ticket, "target": target,
                "certified_at": certified_at, "gate_code": gate_code, "findings": record,
                "findings_sha256": hashlib.sha256(_canon(record)).hexdigest()}
        body["body_sha256"] = hashlib.sha256(_canon(body)).hexdigest()
        stamp = certified_at.replace(":", "").replace("-", "")
        path = root / "certificates" / ("%s-%s-%s-%s.cert.json" % (
            ticket, target, stamp, os.urandom(2).hex()))
        why = "%s certifies %s -> %s" % (self.name, ticket, target)
        door.write(str(path), json.dumps(body, indent=2, ensure_ascii=False) + "\n",
                   verb="certify", why=why)
        # certify stays the certificate's only writer; codemother's commons machine only commits
        # what it wrote (ticket 0e9e494fbed3, outline 9.4.15.2). A scratch commons asks nothing.
        from cairn.devices.codemother.tools.commons_client import client as commons_client
        commons_client.commit_all([(path, "certify", CERT_WRITER)], why)
        return path

    @property
    def _feedback_dir(self) -> Path | None:
        return self._tree / "feedback" if self._tree else None

    def _collect_feedback(self, record: list[dict],
                          bad: list[dict]) -> None:
        """Write a structured feedback record after every gate firing."""
        if self._feedback_dir is None:
            return
        self._feedback_dir.mkdir(parents=True, exist_ok=True)
        stamp = "%.6f" % time.time()
        fb = {
            "gate": self.name,
            "timestamp": stamp,
            "verdict": "red" if bad else "green",
            "checks_total": len(record),
            "checks_passed": len(record) - len(bad),
            "checks_failed": len(bad),
            "record": record,
        }
        if bad:
            fb["mismatches"] = [
                {"identity": e["identity"],
                 "expected": e["expected"],
                 "actual": e["actual"]}
                for e in bad
            ]
        path = self._feedback_dir / ("%s-%s-%s.json" % (
            stamp, self.name, os.urandom(4).hex()))
        path.write_text(json.dumps(fb, indent=2, ensure_ascii=False),
                        encoding="utf-8")

    def _default_note(self, record: list[dict]) -> str:
        identities = ", ".join(e["identity"] for e in record)
        return "clean — the %s proved %d check(s): %s" % (
            self.name, len(record), identities)

    def _default_red(self, bad: list[dict], record: list[dict]) -> str:
        lines = []
        for e in bad:
            lines.append("  [%s] expected %r, actual %r" % (
                e["identity"], e["expected"], e["actual"]))
            findings = (e.get("values") or {}).get("findings")
            if findings:
                for f in findings:
                    lines.append("    - %s" % f.get("about", str(f)))
        return (
            "%s refused — %d of %d checks did not match — a gate opens only "
            "when every expected equals its actual. Nothing was journaled.\n%s"
            % (self.name, len(bad), len(record), "\n".join(lines)))

    def construct(self, seeds_dir: str | Path, instance_root: str | Path) -> Path:
        """Write seed files into instance-space, creating the gate tree.

        Returns the tree path. On first construction the tree is byte-identical
        to the seeds; on subsequent calls existing files are left alone (the
        instance-space copy is the living state, seeds are the starting state).
        """
        seeds_dir = Path(seeds_dir)
        tree = Path(instance_root) / "tools" / "gate" / self.name
        tree.mkdir(parents=True, exist_ok=True)
        for seed in sorted(seeds_dir.glob("*.json")):
            dest = tree / seed.name
            if not dest.exists():
                shutil.copy2(seed, dest)
        self._tree = tree
        return tree

    def adjust(self, sieve_name: str, dial: str, value) -> dict:
        """Adjust a sieve dial in the instance-space tree. Returns the prior state.

        Validates: tree must be constructed, sieve must exist in it,
        dial must be a non-empty string, value must be JSON-serializable.
        """
        if self._tree is None:
            raise ValueError(
                "%s has no instance-space tree — call construct() first" % self.name)
        if not isinstance(dial, str) or not dial.strip():
            raise ValueError("dial must be a non-empty string, got %r" % (dial,))
        try:
            json.dumps(value)
        except (TypeError, ValueError) as e:
            raise ValueError("value must be JSON-serializable: %s" % e) from e

        sieve_path = self._tree / ("%s.json" % sieve_name)
        if not sieve_path.is_file():
            raise ValueError(
                "sieve %r not in the living tree at %s" % (sieve_name, self._tree))

        data = json.loads(sieve_path.read_text(encoding="utf-8"))
        prior = data.get("dials", {}).get(dial)
        if "dials" not in data:
            data["dials"] = {}
        data["dials"][dial] = value
        sieve_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        return {"sieve": sieve_name, "dial": dial, "prior": prior, "new": value}

    @staticmethod
    def _extract_findings(bad: list[dict]) -> list[dict]:
        """Findings read back out of the record's mismatches."""
        out: list[dict] = []
        for entry in bad:
            found = (entry.get("values") or {}).get("findings")
            out.extend(found or [{
                "about": "lane %s refused and named no finding" % entry["identity"],
                "expected": entry["expected"],
                "actual": entry["actual"],
                "compare": "exact",
                "method": entry["identity"],
                "component": entry["identity"],
            }])
        return out


def _canon(x) -> bytes:
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


_CERT_KEYS = ("kind", "gate", "ticket", "target", "certified_at", "gate_code", "findings",
              "findings_sha256", "body_sha256")


def verify_certificate(path) -> list[str]:
    """Every fault in one certificate, none swallowed; empty means it stands.

    Recomputes both hashes, re-judges every finding, and asks the door whether the file is a
    record whose journal says TransitionGate.certify wrote these exact bytes. A certificate
    copied in around the door or edited after certify fails here (5dc4d8a0b4d2). gate_code
    is carried as evidence and not compared against today's files: the gate may change after
    it certified, and that does not unmake what it certified then."""
    from cairn.tools.artifact import artifact as door
    p = Path(path).resolve()
    try:
        blob = p.read_bytes()
        body = json.loads(blob.decode("utf-8"))
    except (OSError, ValueError) as exc:
        return ["%s: does not parse as a certificate (%s: %s)" % (p, type(exc).__name__, exc)]
    if not isinstance(body, dict):
        return ["%s: a certificate is a JSON object, not a %s" % (p, type(body).__name__)]
    faults = ["%s: missing key %r" % (p.name, k) for k in _CERT_KEYS if k not in body]
    if "body_sha256" in body:
        want = hashlib.sha256(_canon({k: v for k, v in body.items()
                                      if k != "body_sha256"})).hexdigest()
        if body["body_sha256"] != want:
            faults.append("%s: body_sha256 %r does not match its body (%s)" % (
                p.name, body["body_sha256"], want))
    if "findings" in body:
        want = hashlib.sha256(_canon(body["findings"])).hexdigest()
        if body.get("findings_sha256") != want:
            faults.append("%s: findings_sha256 %r does not match its findings (%s)" % (
                p.name, body.get("findings_sha256"), want))
        try:
            bad = [e.get("identity") for e in body["findings"] if not gate.passed(e)]
        except (TypeError, KeyError, AttributeError) as exc:
            bad = ["unreadable finding (%s)" % exc]
        if bad:
            faults.append("%s: certifies finding(s) that did not pass: %s" % (p.name, bad))
    hit = door.locate(p)
    if hit is None:
        faults.append("%s: not a certificate record — the door's jurisdiction does not name "
                      "this path" % p)
        return faults
    _, root, rel = hit
    last = next((e for e in reversed(door.read_journal(root))
                 if e.get("path") == rel.as_posix()), None)
    if last is None:
        faults.append("%s: never journaled — written around the door" % rel)
    elif last.get("verb") != "certify":
        faults.append("%s: the journal's last entry is verb %r, not certify" % (
            rel, last.get("verb")))
    elif last.get("sha_after") != hashlib.sha256(blob).hexdigest():
        faults.append("%s: its bytes are not the ones certify wrote (journal sha_after %s) — "
                      "changed around the door" % (rel, str(last.get("sha_after"))[:12]))
    return faults
