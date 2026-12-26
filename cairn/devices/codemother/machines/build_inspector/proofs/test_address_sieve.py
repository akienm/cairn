"""Proofs for the address sieve — the instance address has one owner, and the gate says so.

Ticket ``one-owner-for-the-instance-address``. The sieve under test
(``address_is_resolved_never_spelled``) is the inspection-time seat of the rule that lives
at ``cairn/tools/base/address_rule.py``; the pulse-time seat is
``cairn/tools/base/probes/hand_spelled_instance_paths.py``. This file proves the SEAT, not
the rule — the rule's own teeth are at ``cairn/tools/base/proofs/test_address_rule.py``,
and duplicating them here would be a second spelling of a proof about second spellings.

DEFECT-FIRST, because the sieve was born green. The corpus was converted in the same
voyage, so on the day this seat shipped it drew nothing from the real tree — which is
exactly the shape of a sieve made of solid sheet metal. Every tooth below plants the
defect first and demands the catch, and the quiet cases are asserted against a tree that
was proved to bite.

Hermetic: a synthetic component tree under scratch. The live corpus is asserted by
INVARIANT only — that the sieve RAN against every component, and that anything it caught
names a file that exists — never by today's count, which this voyage drove to zero and
which the next hand-spelled path is supposed to change.
"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

PROOF_TIMEOUT_S = 300  # tooth 9 walks the live corpus by ONE sieve: 40 s whole proof on 2026-12-17 (ticket 68327f31404b);
#   it was 900 while tooth 9 ran a whole-repo inspect(): 153 s on 2026-10-13 (ticket 8383a32d20c5), 854 s on 2026-12-17
_SWEEP_BOUND_S = 60  # tooth 9's own bound: green sweep ~7 s on 2026-12-26; the whole-repo sweep it replaced took 153-854 s

PROVES = {"68327f31404b": {"1": "9 — THE LIVE CORPUS, BY INVARIANT AND NEVER BY COUNT. Today it is zero; the point of",
                          "2": "9 — THE LIVE CORPUS, BY INVARIANT AND NEVER BY COUNT. Today it is zero; the point of"}}

class _Teeth:
    """Announce-style teeth for a monolithic proof (ticket 77f15efd5a96): the proof is one
    main() of sections, so each section headline is a tooth — tooth(name) closes the
    previous section as ok and opens the next, done() closes the last, failed(e) marks the
    open one FAIL. teeth_printed reads the lines; a run that names no green tooth seals red."""

    def __init__(self) -> None:
        self.open: str | None = None

    def __call__(self, name: str) -> None:
        if self.open:
            print(f"  ok    {self.open}")
        self.open = name

    def done(self) -> None:
        if self.open:
            print(f"  ok    {self.open}")
        self.open = None

    def failed(self, exc: BaseException) -> None:
        print(f"  FAIL  {self.open or 'setup'}")
        print(f"        {type(exc).__name__}: {exc}")
        self.open = None


tooth = _Teeth()


_REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent
sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.codemother.machines.build_inspector.inspector import (  # noqa: E402
    SIEVES, device_census, inspect)
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

_SIEVE = "address_is_resolved_never_spelled"

# Assembled from pieces so that THIS FILE does not itself contain the spellings it plants.
# It sits under proofs/, so the rule would exempt it either way — but the exemption is a
# safety net, and leaning on it here would hide the day somebody moves this tooth.
_SPELL_A = 'Path.home() / ' + '".cairn"' + ' / "devices" / "thing" / "0"'
_SPELL_B = 'Path(' + '"~/.cairn/devices/thing/0"' + ').expanduser()'
_LEGIT = 'Path.home() / "dev" / "src" / "aider"'


def _component(root: Path, rel: str) -> Path:
    """The smallest thing the census will call a component: a dir with a charter and a .py."""
    import json as _json
    d = root / rel
    (d / "proofs").mkdir(parents=True)
    rung = Path(rel).parts[0].rstrip("s") if Path(rel).parts[0] in ("tools", "machines", "devices") else "tool"
    charter = {"component": Path(rel).name, "runtime_role": rung,
               "gated_by": ["CC"],
               "how_it_learns": "fixture component — does not learn",
               "public_interface": [],
               "claim_provenance": {"role": "cc-read", "what": "cc-read", "why": "cc-read"}}
    (d / "intention+why.json").write_text(_json.dumps(charter))
    (d / "proofs" / "test_x.py").write_text("assert True\n")
    (d / "code.py").write_text("def helper():\n    return 1\n")
    from cairn.devices.codemother.machines.build_inspector.inspector import _source_fingerprint
    fp = _source_fingerprint(d)
    (d / "validations").mkdir(exist_ok=True)
    (d / "validations" / "test_x.json").write_text(_json.dumps([{
        "claim": "fixture", "caller": "test", "date": "2026-01-01T00:00:00",
        "method": "fixture", "verdict": "green",
        # teeth_green: a green seal names at least one tooth (77f15efd5a96) — the sieve
        # green_seal_names_a_tooth reds a nameless green, and this fixture must draw nothing.
        "evidence": {"source_fingerprint": fp, "teeth_green": ["test_the_fixture"]},
        "falsifier": "test", "horizon": "test",
    }]))
    return d


def _sieved(root: Path, component: str) -> list[dict]:
    return [f for f in inspect(root=root, component=component)["findings"]
            if f["method"] == _SIEVE]


def main() -> None:
    tmp = scratch_dir("address-sieve-proof-")
    root = tmp / "cairn"

    clean = _component(root, "tools/clean")
    spelled = _component(root, "tools/spelled")
    mentions = _component(root, "tools/mentions")
    legit = _component(root, "tools/legit")
    proofy = _component(root, "tools/proofy")
    holder = _component(root, "devices/holder")
    nested = _component(root, "devices/holder/machines/nested")

    # 1 — THE CATCH. A component that builds the instance address by hand reds, and the
    #     finding names the site and the shape. Without this tooth every other assertion
    #     here is compatible with a sieve that never fires.
    tooth('1 — THE CATCH. A component that builds the instance address by hand reds, and the')
    (spelled / "berth.py").write_text(f"from pathlib import Path\n\nWHERE = {_SPELL_A}\n")
    f = _sieved(root, "spelled")
    assert len(f) == 1, f"the planted spelling must be caught exactly once: {f}"
    assert "berth.py:3" in f[0]["about"], f[0]
    assert f[0]["values"]["shape"], f[0]

    # 2 — the OTHER shape, so the seat is not proved on one dialect. Both are the corpus's.
    tooth("2 — the OTHER shape, so the seat is not proved on one dialect. Both are the corpus's")
    (spelled / "berth.py").write_text(f"from pathlib import Path\n\nWHERE = {_SPELL_B}\n")
    f = _sieved(root, "spelled")
    assert len(f) == 1 and "berth.py:3" in f[0]["about"], f

    # 3 — A MENTION IS NOT A CATCH, and this is the whole reason the rule stopped being a
    #     text scan. The regex the probe used to own caught prose — including a sentence in
    #     its OWN docstring — and the fix was to exclude that file by name, which does not
    #     generalise to the next file that talks about the address.
    tooth('3 — A MENTION IS NOT A CATCH, and this is the whole reason the rule stopped being a')
    (mentions / "talk.py").write_text(
        f'"""A module that discusses {_SPELL_A} without building it."""\n\n'
        f"NOTE = 'somebody might write {_SPELL_B} here, and that would be a defect'\n")
    assert _sieved(root, "mentions") == [], \
        "a mention in prose is not a spelling — that distinction is the rule's whole shape"

    # 4 — a home-rooted path that is NOT instance space is left alone. venv.py's AIDER_SRC
    #     is the live case, and a sieve that redded it would be asking the corpus to route
    #     ~/dev through an instance-space resolver.
    tooth("4 — a home-rooted path that is NOT instance space is left alone. venv.py's AIDER_SRC")
    (legit / "src.py").write_text(f"from pathlib import Path\n\nAIDER = {_LEGIT}\n")
    assert _sieved(root, "legit") == [], "Path.home() is not the defect; .cairn is"

    # 5 — THE EXEMPTION RIDES THROUGH THE SEAT. A proof asserting the rule has to construct
    #     what the rule forbids; counting it would make every proving component permanently
    #     dirty by its own teeth.
    tooth('5 — THE EXEMPTION RIDES THROUGH THE SEAT. A proof asserting the rule has to construct')
    (proofy / "proofs" / "test_thing.py").write_text(
        f"from pathlib import Path\n\nFIXTURE = {_SPELL_A}\n")
    assert _sieved(root, "proofy") == [], "a proofs/ file is the rule's second exemption"

    # 6 — ATTRIBUTION IS BY DEEPEST OWNER. A device holds its machines in its own tree, so a
    #     containment-based scan would red the holder for its machine's line AND red the
    #     same site twice under two names. The finding belongs to the component that owns
    #     the file, and only to it.
    tooth('6 — ATTRIBUTION IS BY DEEPEST OWNER. A device holds its machines in its own tree, so a')
    (nested / "berth.py").write_text(f"from pathlib import Path\n\nWHERE = {_SPELL_A}\n")
    fh, fn = _sieved(root, "holder"), _sieved(root, "nested")
    assert fh == [], f"the holder must not wear its machine's finding: {fh}"
    assert len(fn) == 1 and "berth.py:3" in fn[0]["about"], fn

    # 7 — a clean component stays clean while the tree above is dirty. Another component's
    #     hand-spelled path must never red an innocent row.
    tooth("7 — a clean component stays clean while the tree above is dirty. Another component's")
    assert _sieved(root, "clean") == [], "a neighbour's defect is not this component's"
    assert inspect(root=root, component="clean")["clean"], \
        "the clean fixture must draw nothing from ANY sieve — else tooth 7 proves nothing"

    # 8 — THE SEAT IS IN THE NEST. A sieve that exists and is not registered judges nothing,
    #     which is the armed-by-hand failure in its build-gate costume.
    tooth('8 — THE SEAT IS IN THE NEST. A sieve that exists and is not registered judges nothing,')
    assert _SIEVE in SIEVES, "the sieve must be registered or it never runs"
    r = inspect(root=root, component="clean")
    assert _SIEVE in r["sieves_run"], r["sieves_run"]

    # 9 — THE LIVE CORPUS, BY INVARIANT AND NEVER BY COUNT. Today it is zero; the point of
    #     the seat is that it stops being zero the moment somebody spells one. So what is
    #     asserted is that the sieve RAN against every real component, and that anything it
    #     caught names a file that exists on disk.
    #     ONE SIEVE, NOT THE NEST (ticket 68327f31404b): a whole-repo inspect() shakes every
    #     sieve and cost 854 s wall / 861 s cpu on 2026-12-17 (153 s on 2026-10-13), past this
    #     proof's 900 s budget, so the tooth timed out and sealed nothing. The sieve under test
    #     is shaken over every live census row exactly as _inspect's fire() calls it,
    #     SIEVES[name](row, root / row["dir"]), and costs ~6 s; tooth 8 keeps proving the seat
    #     is in the nest the whole-repo sweep runs.
    #     THE COST IS ASSERTED, NOT LEFT TO THE TESTER'S CLOCK (ticket 68327f31404b): a
    #     sweep past PROOF_TIMEOUT_S is a tester TIMEOUT, which writes nothing, red or green.
    #     So the sweep runs under its own bound, _SWEEP_BOUND_S, and overrunning it is this
    #     tooth's assertion: measured 2026-12-26, census 1.7 s + sieve ~5 s (n=3) against 60 s.
    tooth('9 — THE LIVE CORPUS, BY INVARIANT AND NEVER BY COUNT. Today it is zero; the point of')
    live_root = _REPO_ROOT / "cairn"
    swept: dict = {}

    def sweep() -> None:
        try:
            rows = device_census(root=live_root)["measured"]["components"]
            assert rows, "the live census measured no component — a sweep over nothing passes everything"
            found = []
            for row in rows:
                comp_dir = live_root / row["dir"]
                assert comp_dir.is_dir(), f"the census row names no directory: {row['dir']}"
                caught = SIEVES[_SIEVE](row, comp_dir)
                assert isinstance(caught, list), \
                    f"the sieve did not run against {row['dir']} — absent means not-shaken, and a " \
                    "component silently exempt from a gate is the vacuous green"
                found += caught
            swept["findings"] = found
        except BaseException as e:  # carried to the tooth, so its own words are the red
            swept["error"] = e

    started = time.monotonic()
    worker = threading.Thread(target=sweep, daemon=True)
    worker.start()
    worker.join(_SWEEP_BOUND_S)
    assert not worker.is_alive(), \
        f"the live sweep ran past its {_SWEEP_BOUND_S} s bound " \
        f"({time.monotonic() - started:.0f} s and still running) — the cost the tooth exists to hold"
    if "error" in swept:
        raise swept["error"]
    live_findings = swept["findings"]
    for f in live_findings:
        if f["method"] != _SIEVE:
            continue
        if "refusal" in f["values"]:
            # THE SIEVE'S SECOND SHAPE: a component it could not shake (zero files under the
            # root — a charter cast ahead of its code, born red by Law 9). The finding names
            # the root, not a site, and the root must be real and really empty of code.
            tooth("THE SIEVE'S SECOND SHAPE: a component it could not shake (zero files under the")
            root_dir = Path(f["values"]["root"])
            assert root_dir.is_dir() and not list(root_dir.rglob("*.py")), \
                f"a refusal must name a real root the rule read zero files under: {f}"
            continue
        site = Path(f["values"]["site"].rsplit(":", 1)[0])
        assert (site if site.is_absolute() else _REPO_ROOT / site).exists(), \
            f"the sieve named a file the world does not hold: {f}"

    tooth.done()
    print("address sieve proofs: all teeth green")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:
        tooth.failed(e)
        raise
