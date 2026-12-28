"""system_rackmount/groundloop/pulse.py — the system device's beat, told to its shim on the bus (ticket 267cdaed07d4)."""
from cairn.tools.base.pulse_entry import main

if __name__ == "__main__":
    raise SystemExit(main("system_rackmount"))
