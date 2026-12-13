"""presence — is someone at this box? Read from what Windows itself measures.

Two readings, both from the OS and neither from a clock or from what Chrome is doing (Akien,
2026-12-08):
  - ``SHQueryUserNotificationState`` (shell32): QUNS_BUSY or QUNS_RUNNING_D3D_FULL_SCREEN while a
    full-screen app runs, a browser video or a player. A person watching gives no input, so this
    is the reading that sees them.
  - ``GetLastInputInfo`` (user32) against ``GetTickCount64`` (kernel32): seconds since the last
    keyboard or mouse input in this session.

Present = full screen, or input within the threshold. Off Windows nothing is read: the answer
says so (``read: False``, every verdict None) rather than guessing (CP1); Linux presence is out of
this ticket's bounds.

Users: the system device (its ``presence`` probe, sampled on the heartbeat) and Recovery, which
must be able to read the host when the system device is down (outline 6.6.3.8, 17.26.2). The
charter beside this file names those two as ``users``; build_inspector reds any other device that
imports it (ticket 71375fdabc76). There is no ``cairn presence`` verb: askers subscribe to the
system device and are poked when presence changes (6.6.3.2). Ticket 16315a377835.
"""
from __future__ import annotations

import ctypes

from cairn.devices.system_rackmount.tools.host.host import os_id

# SHQueryUserNotificationState answers (shellapi.h QUERY_USER_NOTIFICATION_STATE).
QUNS_NOT_PRESENT = 1
QUNS_BUSY = 2
QUNS_RUNNING_D3D_FULL_SCREEN = 3
QUNS_PRESENTATION_MODE = 4
QUNS_ACCEPTS_NOTIFICATIONS = 5
QUNS_QUIET_TIME = 6
QUNS_APP = 7
FULL_SCREEN_STATES = (QUNS_BUSY, QUNS_RUNNING_D3D_FULL_SCREEN)

DEFAULT_IDLE_THRESHOLD_S = 300


class _LastInputInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def _notification_state() -> int:
    """The shell's QUERY_USER_NOTIFICATION_STATE, an int 1-7. Raises OSError on a failed call."""
    state = ctypes.c_int(0)
    hr = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
    if hr != 0:
        raise OSError(f"SHQueryUserNotificationState returned HRESULT {hr:#x}")
    return state.value


def _idle_seconds() -> float:
    """Seconds since the last keyboard or mouse input in this session. dwTime is the 32-bit tick
    count at that input, so the difference is taken modulo 2**32 (the tick wraps every 49.7 days)."""
    info = _LastInputInfo()
    info.cbSize = ctypes.sizeof(_LastInputInfo)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        raise OSError("GetLastInputInfo failed")
    kernel32 = ctypes.windll.kernel32
    kernel32.GetTickCount64.restype = ctypes.c_ulonglong
    now = kernel32.GetTickCount64() & 0xFFFFFFFF
    return ((now - info.dwTime) & 0xFFFFFFFF) / 1000.0


def sample() -> dict:
    """The raw reading: ``{read, full_screen, idle_s}``. Off Windows ``read`` is False and the
    rest None. A Windows call that fails is unread too, with the error named (Law 7), never a
    made-up value."""
    if os_id() != "windows":
        return {"read": False, "full_screen": None, "idle_s": None,
                "why": f"presence is read only on Windows; this host is {os_id()}"}
    try:
        state = _notification_state()
        idle = _idle_seconds()
    except (OSError, AttributeError) as exc:
        return {"read": False, "full_screen": None, "idle_s": None,
                "why": f"{type(exc).__name__}: {exc}"}
    return {"read": True, "full_screen": state in FULL_SCREEN_STATES, "idle_s": idle,
            "notification_state": state}


def verdict(raw: dict, idle_threshold_s: float = DEFAULT_IDLE_THRESHOLD_S) -> dict:
    """The one rule, over a raw ``sample()``: present while full screen or input came within the
    threshold. An unread sample answers None for every verdict."""
    if not raw or not raw.get("read"):
        return {"read": False, "full_screen": None, "input_within_threshold": None,
                "present": None}
    full = bool(raw["full_screen"])
    recent = raw["idle_s"] is not None and raw["idle_s"] <= idle_threshold_s
    return {"read": True, "full_screen": full, "input_within_threshold": recent,
            "present": full or recent}


def read(idle_threshold_s: float = DEFAULT_IDLE_THRESHOLD_S) -> dict:
    """Is someone at this box right now? ``{read, full_screen, input_within_threshold, present}``."""
    return verdict(sample(), idle_threshold_s)
