"""Proof for ticket 9319e731c0b7: a seal keeps each platform's verdict, so one OS's green cannot
hide another's red.

MEASURED 2026-12-24 (orchestrator relay from akienlivingroom). A reseal on Windows sealed three
ground_loop proofs red over Linux greens of 12-23, and they are equally red from house main on
Windows. They had been red there all along: whichever box sealed last decided the color. The
fingerprints meet: the three Windows-written seals on 78804e3a2 carry the fingerprint recomputed
on Linux from git's LF blobs.

The one record now carries ``evidence.platforms``, one entry per OS
(``{verdict, source_fingerprint, date}``), kept while its fingerprint equals the incoming one, the
same rule the hollow carry follows. A green over a kept red lands red and names the platform in
``evidence.platform_red``.

This proof measures only cairn/tools/validation_store (RULE 1). It runs the store against a
scratch repo that holds one fixture component, never the live validations. A record names its
platform in ``evidence.platform``, so the proof can seal as any OS from any box.

  1. A SEAL STAMPS ITS PLATFORM and keeps an entry for it under evidence.platforms.
  2. A LINUX GREEN OVER A WINDOWS RED AT THE SAME FINGERPRINT LANDS RED, naming windows, and both
     entries stay; a windows green at that fingerprint then lands green.
  3. A LINUX GREEN OVER A WINDOWS RED WHOSE FINGERPRINT MOVED LANDS GREEN and drops the windows
     entry.
  4. THE DOOR PERSISTS THE CALLER'S EVIDENCE VERBATIM (reopened 2026-12-25): the merge is
     ``with_platform_verdicts``, the sealer's call; ``persist_validation`` stamps nothing, and
     the merge never mutates the record it is handed.

    bin/cairn test cairn/tools/validation_store/proofs/test_a_seal_keeps_each_platforms_verdict.py
"""
import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"9319e731c0b7": {"1": "a_seal_stamps_its_platform",
                           "2": "a_green_cannot_clear_another_platforms_red_at_the_same_code",
                           "3": "an_entry_over_moved_code_is_dropped",
                           "4": "the_door_persists_the_callers_evidence_verbatim"}}

COMP = "cairn/tools/fixture_platform_seal"
CODE = f"{COMP}/code.py"
PROOF = f"{COMP}/proofs/test_fx.py"
PASS = 0
FAIL = 0


class _NoTrouble:
    """A trouble device that hears nothing: the live trouble store must never hear about a
    scratch component's verdict changes."""
    def raise_trouble(self, *a, **k):
        return None

    def clear_trouble(self, *a, **k):
        return None


def _tooth(name, fn):
    global PASS, FAIL
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 — a proof reports, never hides
        FAIL += 1
        print(f"  RED   {name}: {type(exc).__name__}: {exc}")
    else:
        PASS += 1
        print(f"  green {name}")


class _World:
    """One scratch repo, the store's root repointed at it for the life of the world."""

    def __enter__(self):
        from cairn.tools.scratch.scratch import scratch_dir
        from cairn.tools.validation_store import validation_store as vs
        self.vs = vs
        self.base = scratch_dir("testing-9319e731c0b7-")
        (self.base / COMP / "proofs").mkdir(parents=True)
        (self.base / COMP / "validations").mkdir()
        (self.base / CODE).write_text("X = 1\n")
        (self.base / PROOF).write_text("from cairn.tools.fixture_platform_seal.code import X\n")
        self._saved = vs._REPO_ROOT
        vs._REPO_ROOT = str(self.base)
        return self

    def __exit__(self, *exc):
        self.vs._REPO_ROOT = self._saved
        shutil.rmtree(self.base, ignore_errors=True)
        return False

    @property
    def proof(self) -> str:
        return str(self.base / PROOF)

    def edit(self, text: str) -> None:
        (self.base / CODE).write_text(text)

    def seal(self, verdict: str, platform: str | None, *, merge: bool = True) -> dict:
        evidence = {"returncode": 0 if verdict == "green" else 1,
                    "seal": {"verdict": "open", "detail": "fixture"},
                    "source_fingerprint": self.vs.source_fingerprint(self.proof, closure=[CODE, PROOF]),
                    "fingerprint_closure": [CODE, PROOF]}
        if platform is not None:
            evidence["platform"] = platform
        record = {
            "claim": "proof test_fx.py passes under python3",
            "caller": "cairn test",
            "date": "2026-12-24T00:00:00",
            "method": "fixture seal for ticket 9319e731c0b7",
            "verdict": verdict,
            "evidence": evidence,
            "falsifier": "the fixture proof exits non-zero",
            "horizon": "valid until the proof file or the code it proves changes",
        }
        # THE SEALER MERGES, THE DOOR PERSISTS VERBATIM (reopened 2026-12-25): the proof makes the
        # sealer's call, with_platform_verdicts, then hands the merged record to the door.
        if merge:
            record = self.vs.with_platform_verdicts(record, self.proof)
        self.vs.persist_validation(record, proof_path=self.proof, trouble_device=_NoTrouble())
        return record

    def standing(self) -> dict:
        return self.vs.read_validations(self.proof)[-1]


def a_seal_stamps_its_platform():
    import platform
    with _World() as w:
        w.seal("green", None)
        rec = w.standing()
        ev = rec.get("evidence") or {}
        here = platform.system().lower()       # the OS family: linux, windows, darwin
        assert ev.get("platform") == here, f"evidence.platform={ev.get('platform')!r}, want {here!r}"
        entry = (ev.get("platforms") or {}).get(here) or {}
        assert entry.get("verdict") == "green", f"evidence.platforms[{here}]={entry}"
        assert entry.get("source_fingerprint") == ev.get("source_fingerprint"), (
            f"the entry's fingerprint {entry.get('source_fingerprint')} is not the seal's")
        w.seal("green", "windows")
        ev = w.standing().get("evidence") or {}
        assert ev.get("platform") == "windows", "a record's own platform was not kept"


def a_green_cannot_clear_another_platforms_red_at_the_same_code():
    with _World() as w:
        w.seal("red", "windows")
        w.seal("green", "linux")
        rec = w.standing()
        ev = rec.get("evidence") or {}
        assert rec.get("verdict") == "red", (
            f"a linux green over a windows red at the same code landed {rec.get('verdict')!r}")
        assert "windows" in (ev.get("platform_red") or []), f"platform_red={ev.get('platform_red')}"
        plats = ev.get("platforms") or {}
        assert plats.get("windows", {}).get("verdict") == "red" and \
            plats.get("linux", {}).get("verdict") == "green", f"platforms={plats}"
        w.seal("green", "windows")
        rec = w.standing()
        assert rec.get("verdict") == "green", (
            f"a windows green at the same code left the seal {rec.get('verdict')!r}")
        assert not (rec.get("evidence") or {}).get("platform_red"), "platform_red outlived the windows green"


def an_entry_over_moved_code_is_dropped():
    with _World() as w:
        w.seal("red", "windows")
        w.edit("X = 2\n")
        w.seal("green", "linux")
        rec = w.standing()
        plats = (rec.get("evidence") or {}).get("platforms") or {}
        assert rec.get("verdict") == "green", f"a red over code that moved still reds: {rec.get('verdict')!r}"
        assert "windows" not in plats, f"an entry over moved code was carried: platforms={plats}"
        assert plats.get("linux", {}).get("verdict") == "green", f"platforms={plats}"


def the_door_persists_the_callers_evidence_verbatim():
    import copy
    with _World() as w:
        w.seal("red", "windows")
        handed = w.seal("green", None, merge=False)
        landed = w.standing()
        assert landed == handed, (
            f"the door changed the record: evidence keys handed {sorted(handed['evidence'])}, "
            f"landed {sorted((landed.get('evidence') or {}))}")
        before = copy.deepcopy(handed)
        merged = w.vs.with_platform_verdicts(handed, w.proof)
        assert handed == before, "with_platform_verdicts mutated the record it was handed"
        assert "platforms" in merged["evidence"], "with_platform_verdicts returned no platforms"


def main() -> int:
    for name in PROVES["9319e731c0b7"].values():
        _tooth(name, globals()[name])
    print(f"\n{PASS}/{PASS + FAIL} teeth green")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
