"""Proof for ticket f9a4c17044c8: the outline check's reader keeps the usage that explains its time,
and the WATCHME probe reads that time against the live-reader proof's budget.

Measured 2026-12-02 on akiendelllinux: over 606 outline-check reads the median read took 92 s and
the p90 135 s, about 10K thinking tokens each, while 3f544e08a783's live proof budgeted 25 s a read
and overran its 1800 s. claude_reader kept only cost and duration_ms from the CLI's envelope, so the
tokens that explain the time were only in the CLI's transcripts.

No tooth calls the live reader. Teeth 1 and 2 bind OC.CLAUDE to a stub CLI, a python script under a
scratch_dir that prints a fixed envelope, and read what claude_reader returns. The tooth-1 envelope
carries the fields the real CLI printed on 2026-12-02 (claude 2.1.334, akiendelllinux).

  1. claude_reader's meta carries duration_api_ms, num_turns and usage (input, cache read, cache
     creation, output and thinking tokens) when the envelope carries them;
  2. an envelope with no usage, no duration_api_ms and no num_turns still returns its doc and
     meta, the absent fields absent, nothing raised;
  4. the probe takes the p90 of every read whose meta carries duration_api_ms over a store of
     check records, reads PROOF_TIMEOUT_S from a proof file as text, and reds when 18 x that p90
     exceeds it, naming the p90, its n and the budget.

    bin/cairn test cairn/devices/codemother/machines/outline_check/proofs/test_the_reader_meta_keeps_its_usage.py
"""
from __future__ import annotations

import importlib.util
import json
import stat
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[5]))


class _CallTime:
    """The machine under proof, bound at CALL time, never at import: the hollow reading takes
    outline_check.py away, and a module-level import would die before the first tooth printed."""

    def _mod(self):
        import importlib
        return importlib.import_module(
            "cairn.devices.codemother.machines.outline_check.outline_check")

    def __getattr__(self, name):
        return getattr(self._mod(), name)

    def __setattr__(self, name, value):
        setattr(self._mod(), name, value)


OC = _CallTime()
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "f9a4c17044c8": {
        "1": "test_the_reader_meta_carries_the_envelopes_usage",
        "2": "test_an_envelope_without_usage_still_reads",
        "4": "test_the_probe_reds_a_read_p90_that_outgrows_the_budget",
    },
}
# The probe reads these as files: an edit to either re-runs this proof.
SCANS = ["cairn/devices/codemother/machines/outline_check/probes/the_live_reader_proof_fits_its_budget.py",
         "cairn/devices/codemother/machines/outline_check/proofs/test_the_outline_check_finds_the_same_conflict_every_read.py"]

DOC = {"touches": [], "conflicts": []}
FULL = {  # the real envelope's shape, 2026-12-02, with the doc as its structured_output
    "type": "result", "subtype": "success", "is_error": False, "result": json.dumps(DOC),
    "structured_output": DOC, "session_id": "0badc0ff-ee00-4000-8000-000000000001",
    "total_cost_usd": 0.18, "duration_ms": 131004, "duration_api_ms": 130877, "num_turns": 1,
    "usage": {"input_tokens": 9, "cache_creation_input_tokens": 5504,
              "cache_read_input_tokens": 4577, "output_tokens": 16079,
              "output_tokens_details": {"thinking_tokens": 15828},
              "service_tier": "standard", "server_tool_use": {"web_search_requests": 0}},
}
BARE = {"type": "result", "is_error": False, "structured_output": DOC,
        "session_id": "0badc0ff-ee00-4000-8000-000000000002", "total_cost_usd": 0.17,
        "duration_ms": 90000}


def _read_through_stub(envelope: dict):
    """One claude_reader call with OC.CLAUDE bound to a stub CLI printing ``envelope``."""
    d = scratch_dir("outline-check-reader-meta-")
    env_file = d / "envelope.json"
    env_file.write_text(json.dumps(envelope), encoding="utf-8")
    stub = d / "claude"
    stub.write_text(f"#!{sys.executable}\nimport sys\nsys.stdin.read()\n"
                    f"assert '--output-format' in sys.argv and 'json' in sys.argv, sys.argv\n"
                    f"sys.stdout.write(open({str(env_file)!r}, encoding='utf-8').read())\n",
                    encoding="utf-8")
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    was = OC.CLAUDE
    OC.CLAUDE = str(stub)
    try:
        return OC.claude_reader("read this", {"type": "object"})
    finally:
        OC.CLAUDE = was


def test_the_reader_meta_carries_the_envelopes_usage():
    doc, meta = _read_through_stub(FULL)
    assert doc == DOC, doc
    assert meta.get("duration_api_ms") == 130877 and meta.get("num_turns") == 1, meta
    assert meta.get("usage") == {"input_tokens": 9, "cache_read_input_tokens": 4577,
                                 "cache_creation_input_tokens": 5504, "output_tokens": 16079,
                                 "thinking_tokens": 15828}, meta.get("usage")
    assert meta.get("duration_ms") == 131004 and meta.get("cost_usd") == 0.18, meta


def test_an_envelope_without_usage_still_reads():
    doc, meta = _read_through_stub(BARE)
    assert doc == DOC, doc
    for absent in ("duration_api_ms", "num_turns", "usage"):
        assert absent not in meta, (absent, meta)
    assert meta.get("duration_ms") == 90000 and "error" not in meta, meta
    # usage present but carrying none of the kept keys: still no usage key, nothing raised
    doc, meta = _read_through_stub(dict(BARE, usage={"service_tier": "standard"}))
    assert doc == DOC and "usage" not in meta, meta


def _probe():
    spec = importlib.util.spec_from_file_location(
        "_oc_budget_probe", HERE.parent / "probes" / "the_live_reader_proof_fits_its_budget.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_probe_reds_a_read_p90_that_outgrows_the_budget():
    P = _probe()
    assert P.PROBE.carry and P.PROBE.enough and P.READS_PER_RESEAL == 18 and P.MIN_READS == 9
    # the live proof's budget is read from its file, as text
    assert isinstance(P.budget(), int), P.budget()
    cases = [  # (read seconds, budget) -> nearest-rank p90, red?  (p90 of ten is the ninth)
        ([100.0] * 8 + [150.0] * 2, 2700, 150.0, False),  # 18 x 150 = 2700: at the budget holds
        ([100.0] * 8 + [151.0] * 2, 2700, 151.0, True),   # 18 x 151 = 2718: over
        ([25.0] * 10, 1800, 25.0, False),                 # the 25 s the old comment assumed fits
        ([92.0] * 8 + [135.0] * 2, 1800, 135.0, True),    # the measured p90 does not
        ([500.0] * 8, 2700, 500.0, False),                # under MIN_READS: no p90 is judged
    ]
    for secs, limit, q, red in cases:
        with tempfile.TemporaryDirectory() as d:
            store, proof = Path(d) / "outline_checks", Path(d) / "test_budget.py"
            store.mkdir()
            proof.write_text(f'"""a proof"""\nPROOF_TIMEOUT_S = {limit}   # comment\n', encoding="utf-8")
            half = len(secs) // 2
            for i, chunk in enumerate((secs[:half], secs[half:])):
                meta = [{"model": "stub", "duration_ms": int(s * 1000) + 50,
                         "duration_api_ms": int(s * 1000)} for s in chunk]
                (store / f"0badc0ffee0{i}-2026120{i}T000000.json").write_text(json.dumps(
                    {"ran": True, "reads": len(chunk), "meta": meta}), encoding="utf-8")
            # a read from before the field: counted by nothing
            (store / "0badc0ffee09-old.json").write_text(json.dumps(
                {"ran": True, "meta": [{"model": "stub", "duration_ms": 999000}]}), encoding="utf-8")
            s = P.survey(store, proof)
            assert s["n"] == len(secs) and s["budget_s"] == limit, (secs, s)
            assert s["p90_s"] == q, (secs, s)
            assert P.over_budget(s) is red, (secs, limit, s)
            if red:
                f = P._carry({"p90": s})["finding"]
                assert str(s["p90_s"]) in f and f"n={s['n']}" in f and str(limit) in f, f
    # the budget line gone from the proof reds once there are enough reads
    with tempfile.TemporaryDirectory() as d:
        store, proof = Path(d) / "outline_checks", Path(d) / "test_budget.py"
        store.mkdir()
        proof.write_text('"""no budget here"""\n', encoding="utf-8")
        (store / "0badc0ffee01-20261201T000000.json").write_text(json.dumps(
            {"ran": True, "meta": [{"duration_api_ms": 10000}] * 9}), encoding="utf-8")
        s = P.survey(store, proof)
        assert s["budget_s"] is None and P.over_budget(s) is True, s


if __name__ == "__main__":
    fails = 0
    for name in [n for n in dict(globals()) if n.startswith("test_")]:
        try:
            globals()[name](); print("ok", name)
        except Exception as e:
            fails += 1; print("FAIL", name, repr(e)[:400])
    print(fails, "failed"); sys.exit(1 if fails else 0)
