"""pulse_entry.py — a device's pulse, told to its running shim (ticket 4d4ac5963fdc).

The ground loop launches each device's ``groundloop/pulse.py`` once a beat and asks it
nothing back (heartbeat.spawn_pulses). A device whose shim lives on the bus has nothing to do
in that child but tell the bus: "this device's beat is here". The bus holds the device's shim
(holding it first if it is not held yet) and calls ``on_pulse`` on it — in the bus process,
where the shim's probes and their owned data already are (Law 6).

So this entry is a TELL, never an ask:

- one ``{"op": "pulse", "device", "instance"}`` per declared instance, the folders
  ``cairn/devices/<device>/<n>/`` in class-space;
- through the published bus client (``cairn.tools.bus_client.remote.exchange``, RULE 1), on a
  daemon thread the entry waits on for at most ``WAIT_S`` in all — a bus that is slow or wedged
  costs this child half a second, never a beat; the answer is never read;
- a bus that is not running is started first, the way any first caller starts it: the
  published client's ``ensure_bus`` (ticket d576f0ef97f9), so a bus that stopped itself is woken
  by the next beat, not by the next human. Its lock decides when two pulses start together;
- a bus that cannot be started or reached (no socket, refused, no answer) is recorded as
  ``bus-down`` and nothing raises: a beat must not die on its absence.

It prints one JSON line — ``{"device", "instances", "sent": [...], "bus-down": [...]}`` — the
record a pulse leaves, and exits 0.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

CLASS_DEVICES = Path(__file__).resolve().parents[2] / "devices"
WAIT_S = 0.5           # the whole entry's wait on the bus, every instance together
SEND_TIMEOUT_S = 5.0   # the socket's own bound, so a stranded thread still ends
_DOWN = (FileNotFoundError, ConnectionRefusedError, ConnectionError)


def declared_instances(device_dir: Path) -> list[str]:
    """The instance folders declared in class-space: every numbered subfolder, by number."""
    try:
        names = [p.name for p in Path(device_dir).iterdir() if p.is_dir() and p.name.isdigit()]
    except OSError:
        return []
    return sorted(names, key=int)


def _send(request: dict) -> None:
    """The published client's one exchange; its answer is dropped unread."""
    from cairn.tools.bus_client.remote import ensure_bus, exchange  # deferred: not a beat's cost
    ensure_bus()   # ticket d576f0ef97f9: a down bus starts the way any first caller starts it
    exchange(request, timeout=SEND_TIMEOUT_S)


def pulse(device: str, *, devices_dir: Path = CLASS_DEVICES, send=None,
          wait_s: float = WAIT_S) -> dict:
    """Tell the bus each declared instance of ``device`` has its beat. Never raises."""
    send = _send if send is None else send
    instances = declared_instances(Path(devices_dir) / device)
    outcome: dict[str, str] = {}

    def tell(n: str) -> None:
        try:
            send({"op": "pulse", "device": device, "instance": n})
        except _DOWN:
            outcome[n] = "bus-down"
        except Exception as exc:  # noqa: BLE001 — a pulse never raises into the beat
            outcome[n] = f"{type(exc).__name__}: {exc}"
        else:
            outcome[n] = "sent"

    threads = []
    for n in instances:
        t = threading.Thread(target=tell, args=(n,), daemon=True, name=f"pulse-{device}-{n}")
        t.start()
        threads.append((n, t))
    deadline = time.monotonic() + wait_s
    for _n, t in threads:
        t.join(max(0.0, deadline - time.monotonic()))

    record: dict = {"device": device, "instances": instances, "sent": [], "bus-down": []}
    for n, _t in threads:
        state = outcome.get(n, "sent")   # still on the wire at the deadline: told, not answered
        if state == "sent":
            record["sent"].append(n)
        elif state == "bus-down":
            record["bus-down"].append(n)
        else:
            record.setdefault("errors", {})[n] = state
    return record


def main(device: str) -> int:
    print(json.dumps(pulse(device)), flush=True)
    return 0
