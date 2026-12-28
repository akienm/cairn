"""system_rackmount/shim.py — where the bus finds the system device's shim (ticket 267cdaed07d4).

The bus builds a device's shim from ``<device>/shim.py`` with ``bus=`` alone (bus_client's
``_load_device_shim``). The class lives in ``rackmount.py`` beside the device it fronts; this
file only names it, so the loader finds exactly one public shim class here.
"""
from cairn.devices.system_rackmount.rackmount import SystemRackmountShim

__all__ = ["SystemRackmountShim"]
