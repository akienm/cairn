"""A scratch house: a scratch commons that codemother's real commons machine answers.

A proof in another device that needs a house-commons write to land as the machine lands it (one
ask, one commit, the ``Commons-Writer: codemother`` trailer) used to build that answerer itself by
importing ``cairn.devices.codemother.machines.commons.gate``. That is a reach into codemother's code
from outside her (RULE 1), and ``encapsulation_holds`` reds it at the importer's crossing: 12
proofs in 8 components did (measured 2026-12-04, ticket dade8be3433f's gate-root blast). This module
is that answerer, published by codemother beside her client, so each of those proofs imports a
published tool instead:

    from cairn.devices.codemother.tools.commons_client import client, house
    bus = house.answerer(scratch_commons)       # the real machine over the scratch commons
    client.HOUSE = scratch_commons
    bus_client.reach = lambda holder: bus       # or pass bus= to client.write_all
    ...
    bus.requests                                # every ask, as the client sent it

``answerer(commons).request(**kw)`` is the call ``client._ask`` makes on a bus. Each ask runs the
real ``CommonsGate.queueme`` over ``commons`` on its own thread, as the machine runs on its own
process, and the asker waits for it; whatever the machine raises is raised to the asker. An ask
addressed to any holder or verb but the commons machine's is refused before the machine sees it,
so a client that dials the wrong door reds instead of landing.

It is a testing answerer, never a route to the house: the machine's roots are the commons the
caller names, and nothing here reads or writes the real CairnCommons.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

from cairn.tools.base.diagnostic import DiagnosticBase

HOLDER = "codemother"
VERB = "machines/commons/queueme"


class MisaddressedAsk(RuntimeError):
    """An ask the scratch house answers only for the commons machine reached another door."""


class _Quiet(DiagnosticBase):
    """The machine's participant in a scratch house: its replies are dropped, and an ask of its
    own to any gate is refused, because a scratch house has no other gate to answer it."""

    def post(self, **kw):
        return {"id": "post"}

    def request(self, **kw):
        raise MisaddressedAsk(f"the commons machine asked a gate something in a scratch house: {kw}")


class Answerer(DiagnosticBase):
    """A bus whose one door is codemother's real commons machine over a scratch commons."""

    def __init__(self, commons: str | os.PathLike) -> None:
        super().__init__()
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        self.commons = Path(commons)
        self.requests: list[dict] = []
        self._gate = CommonsGate(participant=_Quiet(), roots={"commons": str(self.commons)})

    def request(self, **kw) -> dict:
        """Answer one ask as the machine would: ``{"body": <queueme's reply>}``."""
        self.requests.append(kw)
        if kw.get("to") != HOLDER or kw.get("verb") != VERB:
            raise MisaddressedAsk(f"a scratch house answers only {HOLDER} {VERB}, "
                                  f"not {kw.get('to')} {kw.get('verb')}")
        envelope = {"id": f"ask-{len(self.requests)}", "sender": kw.get("sender"),
                    "verb": kw["verb"], "body": kw.get("body")}
        box: dict = {}

        def run() -> None:
            try:
                box["body"] = self._gate.queueme(envelope)
            except BaseException as exc:  # noqa: BLE001 — carried back to the asker
                box["error"] = exc

        t = threading.Thread(target=run, name="commons-machine")
        t.start()
        t.join()
        if "error" in box:
            raise box["error"]
        return {"body": box["body"]}


def answerer(commons: str | os.PathLike) -> Answerer:
    """The real commons machine answering asks over the scratch commons at ``commons``."""
    return Answerer(commons)
