"""This box holds the inferenceproxy's machine-facts overlay, and it loads (ticket e294add8df87).

Measured 2026-12-12 (akienasus_cc_0, reading for ticket ecb22ac7686b): on akienlivingroom
C:\\Users\\akien\\.cairn\\devices\\inferenceproxy\\0\\hosts.json was absent, so every route was
refused RouteRefused ("the machine-facts overlay is missing ... write hosts.json there"), e.g.
ticket log 20261209T022320911962-ea67f9d0c1e3-37676-1. Trouble
livingroom-inferenceproxy-has-no-hosts-overlay; fixit e294add8df87.

The overlay is instance-space (three-roots law): endpoints are facts about THIS machine, so the
proof reads the LIVE instance path on whatever box runs it. It is a live-instance proof, marked as
one: it is red on a box whose overlay is missing or hollow, and green once the box holds one.

Teeth a hollow box could not pass:
  1. THE LIVE OVERLAY LOADS AND NAMES AT LEAST ONE HOST WITH AN ENDPOINT: route.load_overlay()
     over route.OVERLAY_PATH raises no RouteRefused, and every host it returns carries a
     non-empty string endpoint.

Run: bin/cairn test cairn/devices/inferenceproxy/proofs/test_this_box_holds_its_hosts_overlay.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROOF_TIMEOUT_S = 60

PROVES = {
    "e294add8df87": {"1": "test_the_live_overlay_loads_and_names_a_host_with_an_endpoint"},
    "617d9557e702": {"1": "test_the_live_overlay_loads_and_names_a_host_with_an_endpoint"},
}


def test_the_live_overlay_loads_and_names_a_host_with_an_endpoint():
    # bound at call time: the hollow reading may take the subject away
    from cairn.devices.inferenceproxy.machines.route import route
    path = route.OVERLAY_PATH
    try:
        hosts = route.load_overlay()
    except route.RouteRefused as exc:
        raise AssertionError(f"this box holds no machine-facts overlay at {path}: {exc}") from exc
    assert isinstance(hosts, dict) and hosts, f"the overlay at {path} names no host: {hosts!r}"
    hollow = {name: h for name, h in hosts.items()
              if not (isinstance(h, dict) and isinstance(h.get("endpoint"), str) and h["endpoint"].strip())}
    assert not hollow, f"hosts in {path} with no endpoint: {sorted(hollow)}"
    print("ok test_the_live_overlay_loads_and_names_a_host_with_an_endpoint")


if __name__ == "__main__":
    test_the_live_overlay_loads_and_names_a_host_with_an_endpoint()
