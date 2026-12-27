"""Proof (ticket eda7110dc670): the joined outline is written LF on every box.

Measured 2026-12-26 on akienlivingroom at main 18c501bfa: joined.write() wrote the joined outline
with a text-mode write_text, which on Windows turns each LF into CRLF (2624 CRLF in the file, 0 in
outline_bytes, first difference at byte 20), so test_the_joined_outline_shows_every_open_question
read RED there. write() now writes LF on every OS.

The teeth, one per outcome:

  1. joined.write(<scratch>) writes exactly what join() returns as utf-8 bytes, holding no CRLF
     (join() is handed a fixed text, since the live one reads a questions corpus that can move);
  2. `cairn codemother outline <scratch>` writes a file holding no CRLF that opens with outline_bytes.

On Linux, text mode never translates, so these teeth pin the contract there and bite a regression
only on Windows: the hollow that sees a regressed write() is taken on a Windows box.

    PYTHONPATH=. bin/cairn test --seal <this file>
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
REQ = REPO / "cairn" / "devices" / "cairn" / "requirements"
SHORTCUT = REPO / "cairn" / "devices" / "codemother" / "bin" / "outline"

PROVES = {"eda7110dc670": {
    "1": "test_write_puts_join_down_as_lf_bytes",
    "2": "test_the_shortcut_file_holds_no_crlf_and_opens_with_outline_bytes",
}}


def _joined():
    """The module under proof, bound at CALL time: the hollow reading takes it away."""
    import importlib
    return importlib.import_module("cairn.devices.codemother.machines.outline_check.joined")


def _oc():
    import importlib
    return importlib.import_module("cairn.devices.codemother.machines.outline_check.outline_check")


FIXED_JOIN = "# 0 HOW TO READ THIS\n- 0.1 a line — with a non-ASCII dash\n\n## Open questions\n- Q#1 one\n"


def test_write_puts_join_down_as_lf_bytes():
    # join() reads the live questions corpus, so two calls can differ; write() is handed one fixed
    # text instead, which makes the comparison exact and still bites a text-mode write on Windows.
    J = _joined()
    live_join = J.join
    J.join = lambda *a, **k: FIXED_JOIN
    try:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "joined.md"
            wrote = J.write(out)
            assert Path(wrote) == out, f"write() wrote {wrote}, not the path it was given"
            body = out.read_bytes()
    finally:
        J.join = live_join
    crlf = body.count(b"\r\n")
    assert crlf == 0, f"the joined file holds {crlf} CRLF line ending(s)"
    assert body == FIXED_JOIN.encode("utf-8"), f"the joined file is not join() as utf-8 bytes: {body!r}"


def test_the_shortcut_file_holds_no_crlf_and_opens_with_outline_bytes():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "joined.md"
        r = subprocess.run([sys.executable, str(SHORTCUT), str(out)], capture_output=True,
                           text=True, cwd=REPO, timeout=120)
        assert r.returncode == 0, r.stderr
        body = out.read_bytes()
        crlf = body.count(b"\r\n")
        assert crlf == 0, f"the shortcut's joined file holds {crlf} CRLF line ending(s)"
        assert body.startswith(_oc().outline_bytes(REQ)), "the joined file does not open with outline_bytes"


def _main() -> int:
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — a proof reports every red (Law 7)
            failed += 1
            print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} green")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
