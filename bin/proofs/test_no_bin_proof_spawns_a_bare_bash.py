"""Proof for the bin bare-bash ticket — no bin proof spawns the bare word bash or execs a shebang script.

Measured 2026-11-12 on akiendell: a bare ``["bash", ...]`` argv resolves through CreateProcess to the WSL
launcher (C:\\Windows\\System32\\bash.exe), and a direct exec of ``bin/cairn`` raises WinError 193. Each bin
proof names the host's bash (shutil.which) or builds the argv with bash_script_argv.

    python3 bin/proofs/test_no_bin_proof_spawns_a_bare_bash.py
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# What this proof reads as text, declared so its seal stales when those bytes move
# (ticket 0b0e12ba2521; the reader is cairn/tools/proof_reads).
SCANS = ["bin/proofs/test_a_bash_write_around_the_door_is_named_after_it_runs.py",
         "bin/proofs/test_a_bus_mouth_script_runs_on_every_host.py",
         "bin/proofs/test_a_declared_instance_is_wired_by_the_command.py",
         "bin/proofs/test_a_declared_name_outranks_a_stray_instance_dir.py",
         "bin/proofs/test_a_door_write_journaled_mid_pass_is_not_named.py",
         "bin/proofs/test_a_proof_run_by_any_spelling_is_sealed.py",
         "bin/proofs/test_a_record_path_refusal_names_every_way_out.py",
         "bin/proofs/test_a_var_script_slot_runs_a_proof_only_through_its_loop.py",
         "bin/proofs/test_a_word_with_no_script_goes_onto_the_bus.py",
         "bin/proofs/test_a_worktree_run_leaves_the_live_links_alone.py",
         "bin/proofs/test_artifact_gate.py",
         "bin/proofs/test_askscan.py",
         "bin/proofs/test_bin_probes_report_to_the_watch.py",
         "bin/proofs/test_bin_takes_its_spawn_flags_from_the_helper.py",
         "bin/proofs/test_bins_proofs_reach_temp_only_through_the_scratch_door.py",
         "bin/proofs/test_cairn_command.py",
         "bin/proofs/test_cairn_dispatches_superclaude_py.py",
         "bin/proofs/test_cairn_floor.py",
         "bin/proofs/test_cairn_help_lists_in_the_operators_order.py",
         "bin/proofs/test_cairn_instance_address.py",
         "bin/proofs/test_cairn_py_lays_the_instance_wiring.py",
         "bin/proofs/test_cairn_resolves_from_powershell.py",
         "bin/proofs/test_cairn_runs_from_cmd_with_no_bash.py",
         "bin/proofs/test_cleanup_rechecks_the_standing_findings_first.py",
         "bin/proofs/test_delete_gate.py",
         "bin/proofs/test_help_lists_the_bin_beside_the_code_from_the_launcher.py",
         "bin/proofs/test_logger_for_bash.py",
         "bin/proofs/test_logtrim_trims_without_flock.py",
         "bin/proofs/test_probescan.py",
         "bin/proofs/test_proof_gate.py",
         "bin/proofs/test_retention_window_probe.py",
         "bin/proofs/test_session_open_restores_its_own_claudes_slate.py",
         "bin/proofs/test_slate.py",
         "bin/proofs/test_slate_reaches_trouble_through_its_tool.py",
         "bin/proofs/test_superclaude_floor_fixture_is_uncreatable_on_every_host.py",
         "bin/proofs/test_superclaude_is_never_refused_by_the_floor.py",
         "bin/proofs/test_the_floor_links_a_class_verb_that_landed_late.py",
         "bin/proofs/test_the_instance_address_proof_compares_posix.py",
         "bin/proofs/test_the_launcher_reads_the_bin_beside_the_code.py",
         "bin/proofs/test_the_linux_launcher_execs_the_python_dispatcher.py",
         "bin/proofs/test_turnscan.py"]

PROVES = {
    "0b0e12ba2521": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "69075b0e8212": {
    "1": "test_no_bin_proof_builds_a_bare_bash_argv",
    "2": "test_no_bin_proof_execs_the_cairn_script_directly",
}}


def _trees():
    for p in sorted(HERE.glob("test_*.py")):
        if p.name == Path(__file__).name:
            continue
        yield p, ast.parse(p.read_text(encoding="utf-8"))


def test_no_bin_proof_builds_a_bare_bash_argv():
    bad = [f"{p.name}:{n.lineno}" for p, t in _trees() for n in ast.walk(t)
           if isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.List) and n.args[0].elts
           and isinstance(n.args[0].elts[0], ast.Constant) and n.args[0].elts[0].value == "bash"]
    assert bad == [], f"bare 'bash' argv list(s): {bad}"
    print("no bin proof builds a bare bash argv")


def test_no_bin_proof_execs_the_cairn_script_directly():
    bad = []
    for p, t in _trees():
        for n in ast.walk(t):
            if (isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.List) and n.args[0].elts):
                first = n.args[0].elts[0]
                if (isinstance(first, ast.Call) and isinstance(first.func, ast.Name) and first.func.id == "str"
                        and first.args and isinstance(first.args[0], ast.Name)
                        and first.args[0].id in ("CAIRN", "BIN_CAIRN")):
                    bad.append(f"{p.name}:{n.lineno}")
    assert bad == [], f"direct exec of the cairn shebang script: {bad}"
    print("no bin proof execs bin/cairn directly")


def main() -> int:
    bad = 0
    for t in (test_no_bin_proof_builds_a_bare_bash_argv, test_no_bin_proof_execs_the_cairn_script_directly):
        try:
            t()
            print(f"  PASS  {t.__name__}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            bad += 1
            print(f"  FAIL  {t.__name__}\n        {type(exc).__name__}: {str(exc)[:300]}")
    return 1 if bad else 0


def test_it_declares_every_file_it_reads_as_text():
    """Ticket 0b0e12ba2521 clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal. Read through the one shared reader,
    cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


# The one path outside bin/ a bin proof may read: the host-seam bin's hooks register into. It is not a
# component; it is where bin's gates (artifactgate, deletegate, proofgate) are registered with Claude
# Code, so a proof that a gate is wired reads it. CLAUDE.md's standing approval names hook registrations
# in it. Admitted by name, never a pattern (ticket 0b0e12ba2521, answered as open-4e5513758a35).
BIN_HOOK_SEAM = ".claude/settings.json"


def test_it_reads_only_its_own_component():
    """Ticket 0b0e12ba2521 clause 2: every file this proof declares it reads lies in bin/ or is
    BIN_HOOK_SEAM, the host-seam bin's hooks register into (RULE 1, outline 19.6). With
    test_it_declares_every_file_it_reads_as_text (every read declared), no other read leaves it."""
    outside = [s for s in SCANS if not s.startswith("bin/") and s != BIN_HOOK_SEAM]
    assert outside == [], f"declared reads outside bin/ and BIN_HOOK_SEAM: {outside}"


if __name__ == "__main__":
    _rc = main()
    # The SCANS teeth run here, after the runner above, which calls a fixed list and would never reach them.
    for _tooth in (test_it_declares_every_file_it_reads_as_text, test_it_reads_only_its_own_component):
        try:
            _tooth()
            print(f"  PASS   {_tooth.__name__}")
        except AssertionError as _exc:
            print(f"  RED    {_tooth.__name__}: {_exc}")
            _rc = 1
    raise SystemExit(_rc)
