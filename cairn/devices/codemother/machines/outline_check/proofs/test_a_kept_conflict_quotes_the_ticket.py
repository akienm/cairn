"""Proof for ticket 5ff03ddabd17: a conflict the outline check keeps quotes the ticket (outline 9.3.5.1.4).

Every tooth runs check() over the scratch world and stub reader of the sibling proof
(test_the_outline_check_opens_a_question_per_conflict.py, ticket 6541ccd1594c). The fixture
ticket's ``how`` reads 'the widget keeps its own log on disk'. No tooth calls the live reader:
how often the live model misquotes is measured by the ticket's WATCHME, not here.

  1. a conflict quoting the ticket verbatim is kept and opens its question, with no re-ask;
  2. a quote eliding with '...', every part in the ticket, is kept with no re-ask; one whose
     part is absent, its re-ask failing, is demoted;
  3. a misquote whose one re-ask returns the ticket's words is kept, carrying the re-asked span;
  4. a misquote whose re-ask cannot quote the ticket lands in ``misquoted``, carrying the
     re-ask's answer, and opens no question;
  5. misquote_share counts kept plus demoted conflicts over records that ran with a
     ``misquoted`` field, and skips a record from before the quote check;
  6. the WATCHME probe reads misquote_share over a store of check records and reds when the
     share is over 0.6, holding at or under it.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "_oc_sibling", HERE / "test_the_outline_check_opens_a_question_per_conflict.py")
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)
OC, World, _read = S.OC, S.World, S._read

PROVES = {
    "5ff03ddabd17": {
        "1": "test_a_verbatim_quote_is_kept_without_a_reask",
        "2": "test_an_elided_quote_is_kept_only_when_every_part_is_in_the_ticket",
        "3": "test_a_misquote_whose_reask_quotes_the_ticket_is_kept_with_the_reasked_span",
        "4": "test_a_misquote_whose_reask_cannot_quote_is_demoted_and_opens_no_question",
        "5": "test_misquote_share_counts_kept_and_demoted_and_skips_older_records",
        "6": "test_the_probe_reds_a_misquoted_share_over_its_ceiling",
    },
}
WHY = "a log on disk is state"


class Reader:
    """Returns ``read`` for the check's reads and ``requote`` for a re-ask (told apart by the
    re-ask prompt's own heading), counting each."""

    def __init__(self, says, requote=None):
        self.read = _read(conflicts=[{"number": "2.1", "ticket_says": says, "why": WHY}])
        self.requote, self.reads, self.reasks = requote, 0, 0

    def __call__(self, text, schema_doc):
        meta = {"model": "stub", "cost_usd": 0.0, "duration_ms": 1}
        if "=== THE CONFLICT NAMED ===" in text:
            self.reasks += 1
            return ({"ticket_says": self.requote} if self.requote is not None else None), meta
        self.reads += 1
        return self.read, meta


def _kept(rec):
    return [(c["number"], c["ticket_says"]) for c in rec["conflicts"]]


def test_a_verbatim_quote_is_kept_without_a_reask():
    with World() as w:
        r = Reader("The widget  keeps its own\nlog on disk")   # case and whitespace fold
        rec = w.check(r)["record"]
        assert _kept(rec) == [("2.1", "The widget  keeps its own\nlog on disk")], rec
        assert rec["misquoted"] == [] and r.reasks == 0, (rec, r.reasks)
        assert len(w.questions()) == 1, w.questions()


def test_an_elided_quote_is_kept_only_when_every_part_is_in_the_ticket():
    with World() as w:
        r = Reader("'the widget ... log on disk'")
        rec = w.check(r)["record"]
        assert _kept(rec) == [("2.1", "'the widget ... log on disk'")], rec
        assert r.reasks == 0 and len(w.questions()) == 1, (r.reasks, w.questions())
    # the mirror: one part absent from the ticket, and a re-ask that cannot quote, is demoted
    with World() as w:
        r = Reader("the widget ... log in the database", requote="")
        rec = w.check(r)["record"]
        assert r.reasks == 1 and rec["conflicts"] == [] and w.questions() == [], (r.reasks, rec)
        assert [m["ticket_says"] for m in rec["misquoted"]] == ["the widget ... log in the database"], rec


def test_a_misquote_whose_reask_quotes_the_ticket_is_kept_with_the_reasked_span():
    with World() as w:
        r = Reader("the widget writes its journal to a file", requote="keeps its own log on disk")
        rec = w.check(r)["record"]
        assert r.reasks == 1, r.reasks
        assert _kept(rec) == [("2.1", "keeps its own log on disk")], rec
        assert rec["misquoted"] == [] and len(w.questions()) == 1, (rec, w.questions())
        assert any(m.get("requote") == "2.1" for m in rec["meta"]), rec["meta"]


def test_a_misquote_whose_reask_cannot_quote_is_demoted_and_opens_no_question():
    for requote in ("", "the widget writes its journal to a file", None):
        with World() as w:
            r = Reader("the widget writes its journal to a file", requote=requote)
            rec = w.check(r)["record"]
            assert r.reasks == 1, (requote, r.reasks)
            assert rec["conflicts"] == [] and rec["questions_opened"] == [], (requote, rec)
            assert w.questions() == [], (requote, w.questions())
            assert [(m["number"], m["ticket_says"], m["requote"]) for m in rec["misquoted"]] == [
                ("2.1", "the widget writes its journal to a file", requote)], (requote, rec["misquoted"])
            assert rec["misquoted"][0]["text"] == S.LINE_21, rec["misquoted"]


def test_misquote_share_counts_kept_and_demoted_and_skips_older_records():
    recs = [{"ran": True, "conflicts": [{}], "misquoted": [{}]},
            {"ran": True, "conflicts": [{}, {}], "misquoted": []},
            {"ran": True, "conflicts": [{}, {}, {}]},              # before the quote check
            {"ran": False, "conflicts": [], "misquoted": [{}]}]
    assert OC.misquote_share(recs) == (1, 4, 0.25), OC.misquote_share(recs)
    assert OC.misquote_share([]) == (0, 0, 0.0)



def _probe():
    spec = importlib.util.spec_from_file_location(
        "_oc_probe", HERE.parent / "probes" / "a_kept_conflict_quotes_the_ticket.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_probe_reds_a_misquoted_share_over_its_ceiling():
    import json, tempfile
    P = _probe()
    assert P.PROBE.carry and P.PROBE.enough and P.CEILING == 0.6
    cases = [  # (kept, demoted) per record -> share, red?
        ([(1, 3)], 0.75, True),
        ([(2, 3)], 0.6, False),                 # at the ceiling holds
        ([(3, 1), (0, 0)], 0.25, False),
        ([(0, 0)], 0.0, False),                 # nothing named: no red on an empty share
    ]
    for recs, share, red in cases:
        with tempfile.TemporaryDirectory() as d:
            for i, (k, m) in enumerate(recs):
                (Path(d) / f"0badc0ffee0{i}-2026120{i}T000000.json").write_text(json.dumps(
                    {"ran": True, "conflicts": [{}] * k, "misquoted": [{"number": "2.1"}] * m}))
            (Path(d) / "0badc0ffee09-old.json").write_text(json.dumps(
                {"ran": True, "conflicts": [{}] * 9}))   # before the quote check: not counted
            s = P.survey(Path(d))
            assert abs(s["share"] - share) < 1e-9 and s["checks"] == len(recs), (recs, s)
            assert P._trigger(None, {"share": s}) is red, (recs, s)


if __name__ == "__main__":
    fails = 0
    for name in [n for n in dict(globals()) if n.startswith("test_")]:
        try:
            globals()[name](); print("ok", name)
        except Exception as e:
            fails += 1; print("FAIL", name, repr(e)[:400])
    print(fails, "failed"); sys.exit(1 if fails else 0)
