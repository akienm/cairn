"""Proof for ticket 6899f6e0681e: a hollow re-take on the same bytes never replaces a reading that bit.

MEASURED 2026-12-27 on eda7110dc670. livingroom's Windows hollow (b9a6d3f3b) read joined.py's revert
redding both teeth of test_the_joined_outline_is_written_lf_on_every_box.py. asus re-took the hollow
on Linux, where text mode writes LF either way so no tooth can bite, and --seal (9ef1e48a1) replaced
the Windows reading with {"notified": "n-9fb6222c92f3"} under the SAME hollow_fingerprint. Clearance
then crossed PROVED (533fdf92e), reading the notice as covered. The only measurement that the tooth
bites was overwritten by a weaker one on the same bytes, because ``record_hollow`` rebuilt the
ticket's reading whole from the new run.

Now ``record_hollow`` reads the standing reading first: on the same fingerprint a file whose standing
value is a non-empty tooth list keeps it when the new value is not one, hollow_kept names what was
kept, and hollow_platform names the platform (OS family, from the system device's os_id(),
outline 6.6.3.7) the reading was taken on. Both ride beside the anchor, as hollow_fingerprint
does, because the anchor is handed back exactly as the caller gave it.

This proof measures only cairn/tools/validation_store (RULE 1). It runs the store against a scratch
repo holding one fixture component, never the live validations, and stands in for the platform by
swapping the store's binding of the system device's os_id().

  1. A BITE STANDS: biting then notified (and, separately, biting then []) on the same fingerprint
     leaves the teeth, names them in hollow_kept with the first platform, says KEPT on stderr, and the
     kept bite outlives a reseal of the same code.
  2. MOVED CODE REPLACES: the code changes between the two readings, and the second replaces.
  3. A BITE REPLACES, EVERY READING STAMPS hollow_platform, AND THE ANCHOR COMES BACK AS GIVEN.

    bin/cairn test cairn/tools/validation_store/proofs/test_a_hollow_retake_never_replaces_a_reading_that_bit.py
"""
import contextlib
import io
import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"6899f6e0681e": {"1": "a_bite_on_the_same_bytes_stands",
                           "2": "a_reading_over_moved_code_replaces",
                           "3": "a_bite_replaces_and_every_anchor_names_its_platform"}}

COMP = "cairn/tools/fixture_hollow_retake"
CODE = f"{COMP}/code.py"
PROOF = f"{COMP}/proofs/test_fx.py"
T = "aaaaaaaaaaaa"
PASS = 0
FAIL = 0


class _NoTrouble:
    """A trouble device that hears nothing: the live trouble store must not hear of a scratch component."""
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
    """One scratch repo, the store's root repointed at it, its os_id binding swappable."""

    def __enter__(self):
        from cairn.tools.scratch.scratch import scratch_dir
        from cairn.tools.validation_store import validation_store as vs
        self.vs = vs
        self.base = scratch_dir("testing-6899f6e0681e-")
        (self.base / COMP / "proofs").mkdir(parents=True)
        (self.base / COMP / "validations").mkdir()
        (self.base / CODE).write_text("X = 1\n")
        (self.base / PROOF).write_text("from cairn.tools.fixture_hollow_retake.code import X\n")
        # getattr, not vs.os_id: a store with no binding must red on what it does, not on this setup.
        self._saved_root, self._saved_os_id = vs._REPO_ROOT, getattr(vs, "os_id", None)
        vs._REPO_ROOT = str(self.base)
        return self

    def __exit__(self, *exc):
        self.vs._REPO_ROOT = self._saved_root
        if self._saved_os_id is None:
            self.vs.__dict__.pop("os_id", None)
        else:
            self.vs.os_id = self._saved_os_id
        shutil.rmtree(self.base, ignore_errors=True)
        return False

    @property
    def proof(self) -> str:
        return str(self.base / PROOF)

    def on(self, system: str) -> None:
        """The platform the next call runs on, as the system device's os_id() would name it."""
        self.vs.os_id = lambda: system.lower()

    def seal(self) -> None:
        record = {
            "claim": "proof test_fx.py passes under python3",
            "caller": "cairn test",
            "date": "2026-12-27T00:00:00",
            "method": "fixture seal for ticket 6899f6e0681e",
            "verdict": "green",
            "evidence": {"returncode": 0, "seal": {"verdict": "open", "detail": "fixture"},
                         "source_fingerprint": self.vs.source_fingerprint(self.proof, closure=[CODE, PROOF]),
                         "fingerprint_closure": [CODE, PROOF]},
            "falsifier": "the fixture proof exits non-zero",
            "horizon": "valid until the proof file or the code it proves changes",
        }
        self.vs.persist_validation(record, proof_path=self.proof, trouble_device=_NoTrouble())

    def read(self, value, system: str) -> str:
        """record_hollow of {CODE: value} on ``system``; returns what it said on stderr."""
        self.on(system)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            assert self.vs.record_hollow(self.proof, T, {CODE: value}, anchor={"commit": "0" * 40},
                                         trouble_device=_NoTrouble()), "record_hollow found no standing seal"
        return err.getvalue()

    def standing(self) -> dict:
        return self.vs.read_validations(self.proof)[-1].get("evidence") or {}


def a_bite_on_the_same_bytes_stands():
    for weaker in ({"notified": "n-x"}, []):
        with _World() as w:
            w.seal()
            w.read(["t1", "t2"], "Windows")
            said = w.read(weaker, "Linux")
            ev = w.standing()
            got = (ev.get("hollow") or {}).get(T, {}).get(CODE)
            assert got == ["t1", "t2"], f"the bite was replaced by {weaker!r}: hollow[{T}][{CODE}]={got!r}"
            kept = (ev.get("hollow_kept") or {}).get(T) or {}
            assert kept.get(CODE) == {"teeth": ["t1", "t2"], "platform": "windows", "this_run": weaker}, (
                f"hollow_kept does not name the kept bite: {kept!r}")
            assert "KEPT" in said and CODE in said, f"no KEPT line naming {CODE} on stderr: {said!r}"
            w.seal()                             # the hook's reseal, over the unchanged code
            ev = w.standing()
            got = (ev.get("hollow") or {}).get(T, {}).get(CODE)
            assert got == ["t1", "t2"], f"a reseal of the same code dropped the kept bite: {got!r}"
            assert ((ev.get("hollow_kept") or {}).get(T) or {}).get(CODE), (
                f"a reseal of the same code dropped hollow_kept: {ev.get('hollow_kept')!r}")


def a_reading_over_moved_code_replaces():
    with _World() as w:
        w.seal()
        w.read(["t1"], "Windows")
        (w.base / CODE).write_text("X = 2\n")
        w.read({"notified": "n-x"}, "Linux")
        ev = w.standing()
        got = (ev.get("hollow") or {}).get(T, {}).get(CODE)
        assert got == {"notified": "n-x"}, f"a reading over moved code did not replace: {got!r}"
        assert not (ev.get("hollow_kept") or {}).get(T), f"kept over moved code: {ev.get('hollow_kept')!r}"


def a_bite_replaces_and_every_anchor_names_its_platform():
    with _World() as w:
        w.seal()
        w.read(["t1"], "Windows")
        first = (w.standing().get("hollow_platform") or {}).get(T)
        assert first == "windows", f"the first reading's platform is not windows: {first!r}"
        w.read(["t2"], "Linux")
        ev = w.standing()
        got = (ev.get("hollow") or {}).get(T, {}).get(CODE)
        assert got == ["t2"], f"a biting re-take did not replace: {got!r}"
        plat = (ev.get("hollow_platform") or {}).get(T)
        assert plat == "linux", f"the re-take's platform is not linux: {plat!r}"
        assert not (ev.get("hollow_kept") or {}).get(T), f"a biting re-take kept something: {ev.get('hollow_kept')!r}"
        anchor = (ev.get("hollow_anchor") or {}).get(T)
        assert anchor == {"commit": "0" * 40}, f"the caller's anchor was not handed back exactly: {anchor!r}"


if __name__ == "__main__":
    print("6899f6e0681e: a hollow re-take on the same bytes never replaces a reading that bit")
    _tooth("a_bite_on_the_same_bytes_stands", a_bite_on_the_same_bytes_stands)
    _tooth("a_reading_over_moved_code_replaces", a_reading_over_moved_code_replaces)
    _tooth("a_bite_replaces_and_every_anchor_names_its_platform",
           a_bite_replaces_and_every_anchor_names_its_platform)
    print(f"\n{PASS} green, {FAIL} red")
    sys.exit(1 if FAIL else 0)
