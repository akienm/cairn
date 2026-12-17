"""Proof for ticket c1f4737ead44: a dropped hollow reading leaves its voiding on the seal.

Measured 2026-12-17 (069d3a52ad59's build): a hollow reading the carry dropped (ticket
404d3f6f3d9b: a reading expires with the code it measured) vanished without a trace, so a reader
saw "no hollow ever taken" and had to re-derive the drop from git at read time, which broke the
clearance read's "reaches nothing outward" clause. The door now records the drop when it knows it:
``evidence.hollow_voided[t] = {seal_fingerprint, reading_fingerprint, new_fingerprint}``.

This proof measures only cairn/tools/validation_store (RULE 1), through persist_validation and
record_hollow over a scratch repo holding one fixture component; never the live validations.

  1. A reseal over moved code that drops hollow[T] writes hollow_voided[T], naming the dropped
     seal's source_fingerprint (and the reading's stamp, and the new seal's fingerprint).
  2. A later reseal that drops nothing carries hollow_voided[T] forward unchanged.
  3. A record_hollow for T removes hollow_voided[T] and keeps hollow_voided[U].

    bin/cairn test cairn/tools/validation_store/proofs/test_a_dropped_hollow_reading_leaves_its_voiding_on_the_seal.py
"""
import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"c1f4737ead44": {"1": "a_dropped_reading_writes_its_voiding",
                           "2": "a_reseal_that_drops_nothing_carries_the_voiding",
                           "3": "a_new_reading_clears_its_own_voiding_only"}}

T, U = "aaaaaaaaaaaa", "bbbbbbbbbbbb"

COMP = "cairn/tools/fixture_hollow_voided"
CODE = f"{COMP}/code.py"
PROOF = f"{COMP}/proofs/test_fx.py"
PASS = 0
FAIL = 0


class _NoTrouble:
    """A trouble device that hears nothing: the fixture's verdicts never change, and if one did
    the live trouble store must not hear about a scratch component."""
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
        self.base = scratch_dir("testing-c1f4737ead44-")
        (self.base / COMP / "proofs").mkdir(parents=True)
        (self.base / COMP / "validations").mkdir()
        (self.base / CODE).write_text("X = 1\n")
        (self.base / PROOF).write_text("from cairn.tools.fixture_hollow_voided.code import X\n")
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

    def fp_now(self) -> str:
        return self.vs.source_fingerprint(self.proof, closure=[CODE, PROOF])

    def seal(self, fingerprint: str | None = None) -> None:
        """Persist a green seal over the fixture, at ``fingerprint`` (default: the tree's now)."""
        record = {
            "claim": "proof test_fx.py passes under python3",
            "caller": "cairn test",
            "date": "2026-12-17T00:00:00",
            "method": "fixture seal for ticket c1f4737ead44",
            "verdict": "green",
            "evidence": {"returncode": 0, "seal": {"verdict": "open", "detail": "fixture"},
                         "source_fingerprint": fingerprint or self.fp_now(),
                         "fingerprint_closure": [CODE, PROOF]},
            "falsifier": "the fixture proof exits non-zero",
            "horizon": "valid until the proof file or the code it proves changes",
        }
        self.vs.persist_validation(record, proof_path=self.proof, trouble_device=_NoTrouble())

    def read(self, ticket: str) -> bool:
        return self.vs.record_hollow(self.proof, ticket, {CODE: ["t1"]},
                                     anchor={"commit": "0" * 40}, trouble_device=_NoTrouble())

    def standing(self) -> dict:
        return (self.vs.read_validations(self.proof)[-1].get("evidence") or {})


def _voided_world(w):
    """T and U read over the code at A, then the code moves to B and is resealed."""
    w.seal()
    assert w.read(T) and w.read(U), "record_hollow found no standing seal"
    at_a = w.standing()
    w.edit("X = 2\n")
    w.seal()
    return at_a


def a_dropped_reading_writes_its_voiding():
    with _World() as w:
        at_a = _voided_world(w)
        ev = w.standing()
        assert T not in (ev.get("hollow") or {}), f"the reading over moved code was carried: {ev.get('hollow')}"
        voided = ev.get("hollow_voided") or {}
        assert set(voided) == {T, U}, f"want T and U voided, got {sorted(voided)}"
        want = {"seal_fingerprint": at_a["source_fingerprint"],
                "reading_fingerprint": at_a["hollow_fingerprint"][T],
                "new_fingerprint": ev["source_fingerprint"]}
        assert voided[T] == want, f"voiding {voided[T]} != {want}"
        assert want["seal_fingerprint"] != want["new_fingerprint"], "the fixture's code never moved"


def a_reseal_that_drops_nothing_carries_the_voiding():
    with _World() as w:
        _voided_world(w)
        before = w.standing()["hollow_voided"]
        w.seal()                                 # the same code again: nothing to drop
        after = w.standing().get("hollow_voided")
        assert after == before, f"the voiding moved on an unchanged reseal: {before} -> {after}"


def a_new_reading_clears_its_own_voiding_only():
    with _World() as w:
        _voided_world(w)
        assert w.read(T), "record_hollow found no standing seal"
        ev = w.standing()
        assert T in (ev.get("hollow") or {}), f"the new reading did not land: {ev.get('hollow')}"
        voided = ev.get("hollow_voided") or {}
        assert T not in voided, f"T's voiding outlived its new reading: {voided}"
        assert U in voided, f"U's voiding went with T's reading: {voided}"
        w.seal()                                 # and the next reseal keeps that shape
        ev = w.standing()
        assert T in (ev.get("hollow") or {}) and set(ev.get("hollow_voided") or {}) == {U}, ev


def main() -> int:
    for name in PROVES["c1f4737ead44"].values():
        _tooth(name, globals()[name])
    print(f"\n{PASS}/{PASS + FAIL} teeth green")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
