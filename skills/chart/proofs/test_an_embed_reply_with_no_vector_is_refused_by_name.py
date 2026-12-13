"""Proof for ticket ecb22ac7686b — an embed reply with no vector is refused by name, never a TypeError.

Measured 2026-12-09 (orient packets orient-20261209T181528/181751-4111c8f3f0c0 on akiendelllinux):
skills/chart/live.py _embed read reply["body"]["answer"]["vector"] unguarded, so an inference
reply that carried no body raised TypeError ('NoneType' object is not subscriptable) out of
`live counsel`, and the chart berthed "tree stratum unavailable" with a crash where the bus's
own answer should have been named. Trouble chart-embed-crashes-on-a-reply-with-no-body.

The bus seam (live._BUS) and the walk/drain are fixtures, so no device, host or tree is on any
tooth's path. One tooth per numbered falsifier clause:

  1. NO BODY IS A NAMED REFUSAL. A reply whose body is None → `live counsel` returns 1, prints
     one EMBED REFUSED line on stderr naming that the reply carried no vector, and raises
     nothing (red against the unguarded read, which raised TypeError).
  2. A BOUNCE OR AN ANSWER WITHOUT A VECTOR IS REFUSED THE SAME WAY, ON EVERY EMBED VERB. A
     bounce reply → `live counsel` returns 1 naming the bounce; a reply whose answer carries
     no vector → `live moreabout` returns 1 with the EMBED REFUSED line.
  3. A GOOD REPLY STILL SERVES. A reply carrying a vector → _embed returns it unchanged and
     `live counsel` returns 0 with the walk served.

    bin/cairn test skills/chart/proofs/test_an_embed_reply_with_no_vector_is_refused_by_name.py
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"ecb22ac7686b": {"1": "a_reply_with_no_body_is_a_named_refusal",
                           "2": "a_bounce_or_a_vectorless_answer_is_refused_on_every_embed_verb",
                           "3": "a_reply_with_a_vector_still_serves"}}

VECTOR = [0.0, 0.25, 1.0]


class _Bus:
    """The one exchange live.py holds, answering every request with a fixed reply."""

    def __init__(self, reply):
        self.reply = reply
        self.asked = []

    def request(self, **kw):
        self.asked.append(kw)
        return self.reply


def _live(reply):
    """skills.chart.live with its bus answering `reply` and the walk/drain as fixtures —
    bound at call time, so a hollow reading of live.py still reaches every tooth."""
    from skills.chart import live

    live._BUS = _Bus(reply)
    live._drain_before_serving = lambda: []
    live.counsel = lambda vector, nexus, **kw: {"floor": 0.5, "walk": [], "vector": vector}
    live.expand = lambda vector, nexus, **kw: {"expansions": []}
    live.signal = lambda *a, **kw: {"recorded": True}
    return live


def _run(fn, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = fn(argv)
        except Exception as exc:  # the defect this proof reds: a crash in place of a refusal
            return ("raised", "%s: %s" % (type(exc).__name__, exc)), out.getvalue(), err.getvalue()
    return rc, out.getvalue(), err.getvalue()


def _refused(rc, err, why):
    assert rc == 1, ("%s: the verb refuses and exits 1, never crashes" % why, rc, err)
    lines = [ln for ln in err.splitlines() if ln.startswith("EMBED REFUSED")]
    assert len(lines) == 1, ("%s: exactly one EMBED REFUSED line on stderr" % why, err)
    return lines[0]


def a_reply_with_no_body_is_a_named_refusal() -> None:
    live = _live({"verb": "resolve", "body": None})
    rc, out, err = _run(live._counsel, ["a fixture request"])
    line = _refused(rc, err, "no body")
    assert "vector" in line and "body" in line, ("the refusal names what was missing", line)
    assert not out.strip(), ("nothing is served from a refused embed", out)


def a_bounce_or_a_vectorless_answer_is_refused_on_every_embed_verb() -> None:
    live = _live({"body": {"is_bounce": True, "reason": "no receiver 'inference'"}})
    rc, _, err = _run(live._counsel, ["a fixture request"])
    line = _refused(rc, err, "bounce")
    assert "no receiver 'inference'" in line, ("the bounce's own reason is named", line)
    live = _live({"body": {"answer": {"text": "not an embedding"}}})
    rc, _, err = _run(live._moreabout, ["a fixture ask"])
    _refused(rc, err, "answer without a vector, moreabout")


def a_reply_with_a_vector_still_serves() -> None:
    live = _live({"body": {"answer": {"vector": VECTOR}}})
    assert live._embed("x") == VECTOR, "a good reply's vector comes back unchanged"
    rc, out, err = _run(live._counsel, ["a fixture request"])
    assert rc == 0, ("a served counsel exits 0", rc, err)
    assert json.loads(out)["request"] == "a fixture request", out


TEETH = (a_reply_with_no_body_is_a_named_refusal,
         a_bounce_or_a_vectorless_answer_is_refused_on_every_embed_verb,
         a_reply_with_a_vector_still_serves)


def main() -> int:
    from skills.chart import live
    saved = {k: getattr(live, k) for k in ("_BUS", "_drain_before_serving", "counsel", "expand", "signal")}
    failed = 0
    try:
        for tooth in TEETH:
            try:
                tooth()
                print("  green %s" % tooth.__name__)
            except Exception as e:  # noqa: BLE001 — a tooth's every failure is a red, named
                failed += 1
                print("  RED   %s — %s: %s" % (tooth.__name__, type(e).__name__, e))
    finally:
        for k, v in saved.items():
            setattr(live, k, v)
    print("%d passed, %d failed out of %d" % (len(TEETH) - failed, failed, len(TEETH)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
