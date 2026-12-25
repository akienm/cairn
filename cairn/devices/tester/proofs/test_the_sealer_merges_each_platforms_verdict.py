"""Proof for ticket 9319e731c0b7, outcome 5: the sealer merges each platform's verdict before the door.

The merge lives in the store as ``with_platform_verdicts`` and the door persists verbatim
(reopened 2026-12-25, orchestrator for Akien). So the merge happens only if the sealer calls it,
and the store's own proof cannot see whether the tester does (RULE 1). This proof measures the
tester's three new-verdict seal sites, each over a scratch component with a WINDOWS RED standing
at the same code:

  * ``TesterDevice.run_proof`` (sink='validations'), a real run of a trivially green proof;
  * ``reseal.carry_ladder``, a red over an open ladder;
  * ``reseal.reseal``'s rung-2 close, a faked green over an open ladder.

Each landed record must keep the windows entry under ``evidence.platforms``. Where the incoming
verdict is green it must land RED, naming windows in ``evidence.platform_red``. Without the call,
the door lands the record as handed in: no platforms, and a green stays green.

    bin/cairn test cairn/devices/tester/proofs/test_the_sealer_merges_each_platforms_verdict.py
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

GREEN, RED = "green", "red"


def _bind() -> None:
    """Bind the subject's names at call time, never at import (ticket 9319e731c0b7, FIXME 2).
    reseal.py imports ``with_platform_verdicts``, a name this build added, at module level, so
    an import here crashed the proof under a hollow revert before any tooth ran. Bound inside
    the tooth, a reverted subject reds the tooth instead."""
    global GREEN, RED, TesterDevice, carry_ladder, proof_sha256, reseal, trouble_identity
    global scratch_dir, persist_validation, read_validations, source_fingerprint
    from cairn.devices.tester.device import GREEN, RED, TesterDevice
    from cairn.devices.tester.reseal import carry_ladder, proof_sha256, reseal, trouble_identity
    from cairn.tools.scratch.scratch import scratch_dir
    from cairn.tools.validation_store.validation_store import (
        persist_validation, read_validations, source_fingerprint,
    )

PROVES = {"9319e731c0b7": {"5": "every_seal_site_merges_each_platforms_verdict"}}


def _component(prefix: str) -> Path:
    root = scratch_dir(prefix) / "widget"
    (root / "proofs").mkdir(parents=True)
    (root / "code.py").write_text("VALUE = 2\n", encoding="utf-8")
    proof = root / "proofs" / "test_widget.py"
    proof.write_text("assert 2 == 2\n", encoding="utf-8")
    return proof


def _record(proof: Path, verdict: str, *, fingerprint: str | None = None, evidence=None) -> dict:
    ev = {"source_fingerprint": fingerprint or source_fingerprint(str(proof)),
          "returncode": 0 if verdict == GREEN else 1}
    ev.update(evidence or {})
    return {
        "claim": f"{proof.name} passes",
        "caller": "test_the_sealer_merges_each_platforms_verdict fixture",
        "date": datetime.now().isoformat(timespec="seconds"),
        "method": "fixture seal for ticket 9319e731c0b7",
        "verdict": verdict,
        "evidence": ev,
        "falsifier": "the proof exits non-zero",
        "horizon": "valid until the proof file or the code it proves changes",
    }


def _stand_windows_red(proof: Path, fingerprint: str, extra=None) -> None:
    """A windows red standing at ``fingerprint``, handed straight to the (verbatim) door."""
    ev = {"platform": "windows",
          "platforms": {"windows": {"verdict": RED, "source_fingerprint": fingerprint,
                                    "date": "2026-12-25T00:00:00"}}}
    ev.update(extra or {})
    persist_validation(_record(proof, RED, fingerprint=fingerprint, evidence=ev),
                       proof_path=str(proof))


def _landed(proof: Path) -> dict:
    return read_validations(str(proof))[-1]


def _assert_kept(site: str, rec: dict, *, came_green: bool) -> None:
    plats = (rec.get("evidence") or {}).get("platforms") or {}
    assert plats.get("windows", {}).get("verdict") == RED, (
        f"{site}: the standing windows red was not kept: platforms={plats}")
    if came_green:
        assert rec.get("verdict") == RED, (
            f"{site}: a green over a windows red at the same code landed {rec.get('verdict')!r}")
        assert "windows" in ((rec.get("evidence") or {}).get("platform_red") or []), (
            f"{site}: platform_red={rec['evidence'].get('platform_red')}")


class _FakeTester:
    def __init__(self, verdict: str):
        self.verdict = verdict

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        return _record(Path(proof_path), self.verdict)


class _FakeRaiser:
    def raise_trouble(self, *a, **k):
        return None

    def clear_trouble(self, *a, **k):
        return None


def _run_proof_site() -> None:
    proof = _component("testing-9319-runproof-")
    t = TesterDevice()
    sweep = {"skipped": "a scratch stand-in; nothing to sweep"}
    first = t.run_proof(proof, sink="validations", scratch_sweep=sweep)
    fp = first["evidence"]["source_fingerprint"]
    _stand_windows_red(proof, fp, {k: v for k, v in first["evidence"].items()
                                   if k in ("fingerprint_closure",)})
    t.run_proof(proof, sink="validations", scratch_sweep=sweep)
    _assert_kept("run_proof", _landed(proof), came_green=True)


def _ladder(proof: Path) -> dict:
    now = datetime.now().isoformat(timespec="seconds")
    return {"proof_sha256": proof_sha256(proof), "opened": now, "last_red": now, "passes": 1,
            "rung": 2, "trouble": trouble_identity(proof), "ruling": None}


def _carry_ladder_site() -> None:
    proof = _component("testing-9319-carry-")
    fp = source_fingerprint(str(proof))
    ladder = _ladder(proof)
    _stand_windows_red(proof, fp, {"reseal_ladder": ladder})
    carry_ladder(_record(proof, RED), proof, ladder)
    _assert_kept("carry_ladder", _landed(proof), came_green=False)


def _reseal_close_site() -> None:
    proof = _component("testing-9319-reseal-")
    fp = source_fingerprint(str(proof))
    _stand_windows_red(proof, fp, {"reseal_ladder": _ladder(proof)})
    reseal(proof, tester=_FakeTester(GREEN), raiser=_FakeRaiser())
    _assert_kept("reseal rung-2 close", _landed(proof), came_green=True)


def every_seal_site_merges_each_platforms_verdict() -> None:
    _bind()
    reds = []
    for site in (_run_proof_site, _carry_ladder_site, _reseal_close_site):
        try:
            site()
        except Exception as exc:  # noqa: BLE001 — every site reports, none hides another
            reds.append(f"{site.__name__}: {type(exc).__name__}: {exc}")
    assert not reds, "\n".join(reds)


def main() -> int:
    try:
        every_seal_site_merges_each_platforms_verdict()
    except Exception as exc:  # noqa: BLE001
        print(f"  RED   every_seal_site_merges_each_platforms_verdict: {exc}")
        print("\n0/1 teeth green")
        return 1
    print("  green every_seal_site_merges_each_platforms_verdict")
    print("\n1/1 teeth green")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
