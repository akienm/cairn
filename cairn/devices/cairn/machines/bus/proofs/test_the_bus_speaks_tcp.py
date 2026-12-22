"""Proof: the bus speaks TCP — on a box with no AF_UNIX, and box to box over pinned TLS
(ticket 5183005fa134, falsifier clauses a, b and c).

Windows is not here, so its two differences are made here: AF_UNIX is deleted from ``socket``
in a fresh courier before the client loads (the path akiendell takes), and ``fcntl`` is hidden
from the server with a stand-in ``msvcrt`` that records the lock it is asked for. Teeth, all
printed, none stopping at the first red:

  (a1) with no AF_UNIX a fresh courier's ``RemoteBus().list()`` answers from a bus it lazily
       started; the bus serves loopback TCP (``<home>/bus.port``), and no ``bus.sock`` exists;
       a request with the wrong key is refused.
  (a2) the server module imports with no ``fcntl``, and its claim takes msvcrt's byte lock —
       once, and not twice.
  (a3) the Windows spawn: this venv's python, ``--tcp``, DETACHED_PROCESS|CREATE_NO_WINDOW|
       CREATE_NEW_PROCESS_GROUP.
  (b)  the LAN door: plain TCP gets no answer; a pinned box is answered and is never stale
       (its root is another checkout's); an unpinned box is refused; a box with no
       certificate may only ask, and its ask is held, not pinned; shutdown is refused.
  (c)  the Unix-socket p50 round trip stays within 10% of the pre-build tree's, both measured
       in this run: ``PRE_BUILD_COMMIT``'s cairn/ and bin/ and the code under test's, side by
       side in one scratch folder, benched in turn for seven rounds, ABBA; TCP loopback is measured
       and printed beside it.
  (d)  the two trees hold the same set of file paths under cairn/ and bin/ (ticket
       1bfbc0832d8c). code_stamp stats every file it walks on every request, so a tree that
       grew reads as a slower bus. Measured 2026-11-12 on akienasus: tree-pre 855 .py, tree-now
       983 .py, p50 7799 vs 8436 us. With server.py alone reverted the now tree read 8598 us,
       so the gap was the walk, not the bus. ``_trees`` copies each path only one tree holds
       into the other, so the trees differ only in bytes at the paths both commits hold.
  (e)  the bound still bites: a third tree, the now tree with a sleep planted at the top of
       ``_Handler.handle``, reads above 1.10 against pre rounds benched beside it. The sleep is
       a QUIET-ANCHORED CONSTANT, ``PLANT_S`` (ticket 00b9507d055b): a plant sized from the
       run's own spread proves nothing under load, where the spread grew it to 47 ms
       (measured 2026-12-22). History: a fixed 2 ms plant sat on the bound against an 18-20 ms
       round trip (2026-12-03), so 64630aa04ad6 sized it from the run; 00b9 fixes it again, at
       the size that spread rule gave on a quiet box.
  (f)  the bound reads the rounds it once flipped on, equal trees both, as within 1.10
       (ticket 00b9507d055b): the bound is min(now rounds) / min(pre rounds).

Run:  python3 cairn/devices/cairn/machines/bus/proofs/test_the_bus_speaks_tcp.py
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import statistics
import subprocess
import sys
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

# Measured 2026-12-03 on akiendelllinux: 159 s wall with the plant benched in its own phase
# (ticket 64630aa04ad6), past the 120 s default. Seven rounds per phase (ticket 00b9507d055b)
# raise it: the limit is the measured wall under load plus half.
PROOF_TIMEOUT_S = 640   # 2026-12-22: 303 s quiet, 423 s under two busy cores; 423 * 1.5

PROVES = {
    "5183005fa134": {
        "a": "with no AF_UNIX a fresh RemoteBus().list() answers from a bus it lazily started over TCP 127.0.0.1",
        "b": "the LAN port answers only a pinned box and refuses plain TCP",
        "c": "the Unix-socket p50 stays within 10% of its pre-build baseline; TCP loopback is measured",
    },
    "1bfbc0832d8c": {
        "1": "the two latency trees hold the same set of file paths under cairn/ and bin/",
        "2": "over equal trees the now tree's Unix-socket p50 is within 10% of the pre tree's",
        "3": "a planted 2 ms sleep at the top of _Handler.handle reds the 10% bound",
    },
    # The key text is the red ticket's; the plant is now sized from the run's measurement (tooth e).
    "64630aa04ad6": {
        "1": "a planted 2 ms sleep at the top of _Handler.handle reds the 10% bound",
    },
    # Measured 2026-12-10: the trees' files belong to group cairn, which the proof's sandbox
    # cannot set, and rsync -a's group copy failed the whole tooth (code 23).
    "0ef1c37afd86": {
        "1": "the latency trees copy whole when the repo's files belong to a group the sandbox cannot set",
    },
    # Ruled TOOTH 2026-12-20 (00b9507d055b): the bound reads each round's now/pre pair.
    "00b9507d055b": {
        "1": "the latency bound reads the rounds measured on 2026-12-20 at 16:14 and 22:41, equal trees both, as within 1.10",
    },
}

# The baseline is MEASURED IN THE RUN, never recorded (ticket 5183005fa134, D8). A recorded
# 6893 us (2026-11-04, this tree at 9b327b6a) read RED twice that evening at 9983 / 10180 us
# while the code was not slower: a paired bench in one scratch folder put the build at +1.4%
# (5844 vs 5924 us). Each exchange is mostly code_stamp's walk over ~1650 files, so its p50
# is the filesystem's stat cost and the box's load (tmpfs 5.3 ms, ext4 6.5 ms per walk),
# and a number carried across that drift measures the drift. The pre-build tree is the
# commit before the build (8d54f46e's parent's tree, the one the 6893 was read from).
PRE_BUILD_COMMIT = "9b327b6a"
# SEVEN ROUNDS, ABBA, READ BY THE MINIMUM (ticket 00b9507d055b, ruled TOOTH 2026-12-20, option 3
# of the orchestrator's 2026-12-22 ruling). Measured 2026-12-22 on akiendelllinux, 20 rounds per
# set, resampled 4000 times per cell: quiet, every reading at every k passed (one mode, 11.6-13.0
# ms). Under two busy cores each bus lifetime sits whole in one of two modes, ~13.5 or ~20.3 ms,
# drawn afresh per bench, and pinning the bus and client to uncontended cores left both modes
# standing. Of median-of-medians, paired median, min and p25 at k = 3, 5, 7, AB or ABBA, the
# one cell reading false-red <= 1/20 over equal trees AND red >= 19/20 over the 4218 us plant
# was min, ABBA, k=7: 0.020 / 0.954. Data: the orchestrator's 00b9 thread, 2026-12-22.
_ROUNDS = 7

FAILURES: list[str] = []
_MODULE = "cairn.devices.cairn.machines.bus"
_UNIT = f"cairn-bus-proof-tcp-{os.getpid()}"
_FREE_PORT_TRIES = 20


def ok(name: str, cond: bool, detail: str = "") -> None:
    print(f"  {'ok  ' if cond else 'RED '} {name}")
    if detail:
        print(f"         -> {detail}")
    if not cond:
        FAILURES.append(f"{name}: {detail}")


def _env(home: Path, **extra) -> dict:
    env = dict(os.environ)
    env.update({"CAIRN_BUS_HOME": str(home), "CAIRN_BUS_UNIT": _UNIT,
                "PYTHONPATH": str(_REPO) + os.pathsep + env.get("PYTHONPATH", ""),
                "PYTHONDONTWRITEBYTECODE": "1"})
    env.update({k: str(v) for k, v in extra.items()})
    return env


def _py(home: Path, code: str, timeout: float = 90, **extra) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", code], env=_env(home, **extra), cwd=str(_REPO),
                          capture_output=True, text=True, timeout=timeout)


# On a box that has no AF_UNIX already (Windows, measured by akiendell 2026-11-08: a bare
# `del` raised there), the deletion is the box's own state, so it is skipped, not repeated.
_NO_UNIX = "import socket\nif hasattr(socket, 'AF_UNIX'):\n    del socket.AF_UNIX\n"


def _bus_pids(home: Path) -> list[int]:
    if not shutil.which("pgrep"):
        return []
    r = subprocess.run(["pgrep", "-f", f"{_MODULE} serve --home {home}"],
                       capture_output=True, text=True)
    return sorted(int(p) for p in r.stdout.split() if p.strip() and int(p) != os.getpid())


def _stop(home: Path, no_unix: bool = False) -> None:
    _py(home, (_NO_UNIX if no_unix else "") +
        "from cairn.tools.bus_client.remote import exchange\n"
        "try:\n    exchange({'op': 'shutdown'}, timeout=30)\nexcept Exception:\n    pass\n",
        timeout=60)
    if shutil.which("systemctl"):  # a box with no systemd started no unit to stop
        subprocess.run(["systemctl", "--user", "stop", f"{_UNIT}.service"], capture_output=True)
        subprocess.run(["systemctl", "--user", "reset-failed", f"{_UNIT}.service"],
                       capture_output=True)
    for pid in _bus_pids(home):
        try:
            os.kill(pid, 15)
        except OSError:
            pass


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for(path: Path, s: float = 20) -> bool:
    deadline = time.monotonic() + s
    while time.monotonic() < deadline:
        if path.exists():
            return True
        time.sleep(0.05)
    return False


# --- (a) ---------------------------------------------------------------------------------

def tooth_a1_no_af_unix_lazy_starts_over_tcp(home: Path) -> None:
    name = PROVES["5183005fa134"]["a"]
    r = _py(home, _NO_UNIX +
            "import json\nfrom cairn.tools.bus_client.remote import RemoteBus\n"
            "print(json.dumps(RemoteBus(scratch=True).list()))\n")
    port_rec = home / "bus.port"
    rec = json.loads(port_rec.read_text()) if port_rec.exists() else {}
    ok(name, r.returncode == 0 and rec.get("port") and not (home / "bus.sock").exists(),
       f"rc={r.returncode} bus.port={rec and {k: rec[k] for k in ('port', 'pid', 'lan')}} "
       f"bus.sock={(home / 'bus.sock').exists()} out={r.stdout.strip()[-200:]} "
       f"err={r.stderr.strip()[-400:]}")
    if rec.get("port"):
        with socket.create_connection(("127.0.0.1", int(rec["port"])), timeout=10) as c:
            c.sendall(b'{"op": "stats", "key": "not-the-key"}\n')
            reply = json.loads(c.makefile("r").readline() or "{}")
        ok("a request with the wrong loopback key is refused",
           reply.get("ok") is False and "key" in str(reply.get("error")), f"reply={reply}")


def tooth_a2_server_claims_without_fcntl(home: Path) -> None:
    code = (
        "import sys, types, json\n"
        "sys.modules['fcntl'] = None\n"
        "calls = []\n"
        "held = set()\n"
        "def locking(fd, mode, n):\n"
        "    calls.append((mode, n))\n"
        "    if 'one' in held:\n"
        "        raise OSError(36, 'Resource deadlock avoided')\n"
        "    held.add('one')\n"
        "sys.modules['msvcrt'] = types.SimpleNamespace(locking=locking, LK_NBLCK=2)\n"
        "from pathlib import Path\n"
        "from cairn.devices.cairn.machines.bus import server\n"
        f"h = Path({str(home / 'claim')!r})\n"
        "first = server.claim(h)\n"
        "second = server.claim(h)\n"
        "print(json.dumps({'fcntl': server.fcntl, 'first': first is not None,\n"
        "                  'second': second is not None, 'calls': calls}))\n")
    r = _py(home, code)
    try:
        got = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        got = {"rc": r.returncode, "err": r.stderr.strip()[-400:]}
    ok("the server claims its lock through msvcrt when there is no fcntl",
       got.get("fcntl") is None and got.get("first") is True and got.get("second") is False
       and got.get("calls") == [[2, 1], [2, 1]], f"{got}")


def tooth_a3_windows_spawn_flags(home: Path) -> None:
    from unittest import mock
    from cairn.tools.bus_client import remote
    seen = {}

    def popen(cmd, **kw):
        seen["cmd"], seen["flags"] = cmd, kw.get("creationflags")
        return mock.Mock()

    with mock.patch.object(remote.subprocess, "Popen", popen), \
            mock.patch.object(remote.os, "name", "nt"):
        how = remote._spawn(home, True)
    want = 0x00000008 | 0x08000000 | 0x00000200
    cmd = seen.get("cmd") or []
    ok("the Windows spawn is detached, windowless, this python, over --tcp",
       how == "detached" and seen.get("flags") == want and cmd[:1] == [sys.executable]
       and "--tcp" in cmd and "--scratch" in cmd, f"how={how} seen={seen}")


# --- (b) ---------------------------------------------------------------------------------

def tooth_b_the_lan_door(base: Path) -> None:
    from cairn.tools.bus_client import tls
    home, mine, stranger, asker = base / "lanhome", base / "boxb", base / "boxc", base / "boxd"
    srv_tls = home / "tls"
    tls.make_identity(srv_tls, "boxa")
    for d, n in ((mine, "boxb"), (stranger, "boxc"), (asker, "boxd")):
        tls.make_identity(d, n)
        tls.trust(d, "boxa", (srv_tls / "box.crt").read_text())
    tls.trust(srv_tls, "boxb", (mine / "box.crt").read_text())
    lan = _free_port()
    before = len(FAILURES)
    log = open(base / "lan-bus.log", "w")
    proc = subprocess.Popen([sys.executable, "-m", _MODULE, "serve", "--home", str(home),
                             "--scratch", "--lan", str(lan)], env=_env(home), cwd=str(_REPO),
                            stdout=log, stderr=log)
    try:
        if not _wait_for(home / "bus.port"):
            ok(PROVES["5183005fa134"]["b"], False,
               f"no bus.port within 20s; log: {(base / 'lan-bus.log').read_text()[-600:]}")
            return
        far = f"127.0.0.1:{lan}"
        # plain TCP: the TLS server reads a ClientHello, gets JSON, and answers no JSON
        try:
            with socket.create_connection(("127.0.0.1", lan), timeout=10) as c:
                c.sendall(b'{"op": "stats"}\n')
                raw = c.recv(4096)
        except OSError as exc:
            raw = f"closed: {exc}".encode()
        plain_answered = raw.strip().startswith(b"{")
        ok("the LAN port refuses plain TCP", not plain_answered, f"got {raw[:120]!r}")

        def courier(tls_dir: Path, code: str) -> dict:
            r = _py(home, "import json\nfrom cairn.tools.bus_client.remote import exchange\n"
                    + code, CAIRN_BUS_TLS_DIR=tls_dir, CAIRN_BUS_HOME=far)
            try:
                return json.loads(r.stdout.strip().splitlines()[-1])
            except Exception:  # noqa: BLE001
                return {"courier_rc": r.returncode, "err": r.stderr.strip()[-300:]}

        pinned = courier(mine, "print(json.dumps(exchange({'op': 'stats', 'root': '/another/box'})))\n")
        ok("a pinned box is answered, and its other root is not stale",
           pinned.get("ok") is True and not pinned.get("stale"), f"{pinned}")
        listed = courier(mine, "from cairn.tools.bus_client.remote import RemoteBus\n"
                               "print(json.dumps({'ok': True, 'list': RemoteBus().list()}))\n")
        ok("RemoteBus at host:port speaks the BusDevice face across TLS",
           listed.get("ok") is True and "list" in listed, f"{str(listed)[:300]}")
        down = courier(mine, "print(json.dumps(exchange({'op': 'shutdown'})))\n")
        ok("a pinned box may not shut this box's bus down",
           down.get("ok") is False and "LAN" in str(down.get("error")), f"{down}")
        strange = courier(stranger, "try:\n    print(json.dumps(exchange({'op': 'stats'})))\n"
                                    "except Exception as e:\n"
                                    "    print(json.dumps({'refused': type(e).__name__ + ': ' + str(e)}))\n")
        ok("an unpinned box is refused at the handshake", "refused" in strange, f"{strange}")
        first = courier(asker, "from cairn.tools.bus_client import tls\nimport os\n"
                               f"print(json.dumps(tls.first_contact(os.environ['CAIRN_BUS_TLS_DIR'], '127.0.0.1', {lan})))\n")
        held = tls.asks(srv_tls)
        ok("a box with no certificate may only ask, and the ask is held, not pinned",
           first.get("home") == "boxa" and (first.get("reply") or {}).get("held") is True
           and held.get("boxd") == tls.identity(asker)["fingerprint"]
           and "boxd" not in tls.known(srv_tls), f"first={first} asks={held}")
        # The declared tooth's own verdict: green only when every assertion above held, so
        # the tester (which reads the PROVES name) sees (b) go green, not only go red.
        mine_reds = FAILURES[before:]
        ok(PROVES["5183005fa134"]["b"], not mine_reds, "; ".join(mine_reds)[:300])
    finally:
        _stop(home)
        try:
            proc.wait(20)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()


# --- (c) ---------------------------------------------------------------------------------

def _bench(home: Path, no_unix: bool, n: int = 400, repo: Path = _REPO) -> float:
    env = _env(home)
    env["PYTHONPATH"] = str(repo) + os.pathsep + os.environ.get("PYTHONPATH", "")
    code = ((_NO_UNIX if no_unix else "") +
            "import json, time, statistics\n"
            "from cairn.tools.bus_client.remote import exchange, ensure_bus\n"
            "ensure_bus(scratch=True)\n"
            "for _ in range(50):\n    exchange({'op': 'stats'})\n"
            "ts = []\n"
            f"for _ in range({n}):\n"
            "    t = time.perf_counter(); exchange({'op': 'stats'}); ts.append(time.perf_counter() - t)\n"
            "print(statistics.median(ts) * 1e6)\n")
    r = subprocess.run([sys.executable, "-c", code], env=env, cwd=str(repo),
                       capture_output=True, text=True, timeout=180)
    return float(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else float("nan")


def _paths(tree: Path) -> set[str]:
    """Every file under ``tree``'s cairn/ and bin/, relative, __pycache__ left out."""
    out = set()
    for top in ("cairn", "bin"):
        for dirpath, dirnames, filenames in os.walk(tree / top):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for name in filenames:
                out.add(str((Path(dirpath) / name).relative_to(tree)))
    return out


def _fill(src: Path, dst: Path, only: set[str]) -> tuple[int, int]:
    """Copy each path in ``only`` from ``src`` into ``dst``; a path whose place in ``dst`` is a
    directory, or whose parent is a file there, is skipped. (copied, skipped)."""
    copied = skipped = 0
    for rel in sorted(only):
        target = dst / rel
        if target.is_dir() or any(p.is_file() for p in target.parents if p != dst and dst in p.parents):
            skipped += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, target)
        copied += 1
    return copied, skipped


def _trees(base: Path) -> tuple[Path, Path]:
    """The pre-build tree and the code under test, as cairn/ + bin/ in one folder, so the two
    benches stat the same filesystem. EQUALIZED (ticket 1bfbc0832d8c): each path only one tree
    holds is copied into the other, so code_stamp walks the same files in both and the bound
    reads the bus code, not the tree's growth."""
    pre, now = base / "tree-pre", base / "tree-now"
    for d in (pre, now):
        d.mkdir(parents=True, exist_ok=True)
    arc = subprocess.run(["git", "-C", str(_REPO), "archive", PRE_BUILD_COMMIT, "cairn", "bin"],
                         capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(pre)], input=arc.stdout, check=True)
    # -rlpt, not -a: owner and group are not carried (ticket 0ef1c37afd86), so a repo whose files belong
    # to a group this sandbox cannot set still copies; the stamp reads contents, the bench times.
    subprocess.run(["rsync", "-rlpt", "--exclude", "__pycache__", str(_REPO / "cairn"),
                    str(_REPO / "bin"), str(now) + "/"], check=True)
    in_pre, in_now = _paths(pre), _paths(now)
    to_pre = _fill(now, pre, in_now - in_pre)
    to_now = _fill(pre, now, in_pre - in_now)
    print(f"         trees equalized: {to_pre[0]} now-only path(s) into pre ({to_pre[1]} skipped), "
          f"{to_now[0]} pre-only path(s) into now ({to_now[1]} skipped)")
    return pre, now


_PLANT_AT = "    def handle(self) -> None:\n"
_PLANT = "        __import__('time').sleep({s:.6f})  # planted by tooth (e), tickets 1bfbc0832d8c, 64630aa04ad6\n"
# QUIET-ANCHORED (ticket 00b9507d055b): the size 64630aa04ad6's spread rule gave on a quiet
# akiendelllinux, 2026-12-22 (pre p50 ~12.5 ms). Quiet it read planted/pre 1.41; under two busy
# cores, 1.21 per round, and min over 7 ABBA rounds red 0.954 of resamples.
PLANT_S = 0.004218


def _abba(rnd: int, a, b) -> tuple:
    """Round ``rnd``'s bench order: a then b in rounds 0 and 3 of each four, b then a in 1 and 2,
    so neither tree is always second in its round."""
    return (a, b) if rnd % 4 in (0, 3) else (b, a)


def _planted(now: Path, base: Path, seconds: float) -> Path:
    """A copy of the now tree with a ``seconds`` sleep at the top of ``_Handler.handle``."""
    slow = base / "tree-slow"
    if slow.exists():
        shutil.rmtree(slow)
    subprocess.run(["cp", "-a", str(now), str(slow)], check=True)
    server = slow / "cairn" / "devices" / "cairn" / "machines" / "bus" / "server.py"
    text = server.read_text(encoding="utf-8")
    at = text.find("class _Handler(")
    i = text.find(_PLANT_AT, at)
    if at < 0 or i < 0:
        raise AssertionError(f"no _Handler.handle to plant in: {server}")
    i += len(_PLANT_AT)
    server.write_text(text[:i] + _PLANT.format(s=seconds) + text[i:], encoding="utf-8")
    return slow


def latency_ratio(pre: list[float], now: list[float]) -> float:
    """How much slower the now rounds read than the pre rounds: the bound is ratio <= 1.10.

    THE BOUND READS EACH TREE'S FASTEST ROUND (ticket 00b9507d055b, ruled TOOTH 2026-12-20).
    Under load a bus lifetime sits whole in a slow or a fast mode, in both trees alike, so a
    median of three is whichever mode drew two of them (tooth (f)'s fixture: 22:41 read +22%
    over equal trees), and the per-round paired median flipped too at landing on 2026-12-22
    (1.239). Load only adds; a slower bus raises every round, its fastest included. Over seven
    ABBA rounds the minimum is the one reading that passed both rates (see _ROUNDS)."""
    return min(now) / min(pre)


# THE ROUNDS THE BOUND FLIPPED ON (ticket 00b9507d055b), read off the seals of 2026-12-20, both
# over equal trees: (pre rounds, now rounds) in microseconds. 16:14 read green at -15% and 22:41
# read red at +22%, from the same two trees.
_EQUAL_TREE_ROUNDS = {
    "2026-12-20 16:14": ([16637, 19839, 19775], [16742, 20387, 16640]),
    "2026-12-20 22:41": ([16220, 16066, 20597], [16125, 20710, 19756]),
}


def tooth_f_the_bound_reads_measured_equal_trees_as_within() -> None:
    reads = {when: latency_ratio(pre, now) for when, (pre, now) in _EQUAL_TREE_ROUNDS.items()}
    ok(PROVES["00b9507d055b"]["1"], all(r <= 1.10 for r in reads.values()),
       ", ".join(f"{w} reads {r:.3f}" for w, r in reads.items()) + " (bound 1.10)")


def tooth_c_latency(base: Path) -> None:
    if not hasattr(socket, "AF_UNIX"):
        # Clause (c) reads "on Linux": the Unix-socket half has no socket to regress where
        # there is no AF_UNIX (and its tree copy needs tar + rsync, absent on Windows —
        # measured on akiendell 2026-11-08, WinError 2). TCP loopback is still measured.
        thome = base / "tcp"
        try:
            tcp = _bench(thome, True)
        finally:
            _stop(thome, no_unix=True)
        print(f"         no AF_UNIX: unix half is Linux's; tcp loopback p50 {tcp:.0f} us")
        ok(PROVES["5183005fa134"]["c"], tcp == tcp, f"tcp={tcp:.0f}us")
        return
    try:
        pre_tree, now_tree = _trees(base / "c-trees")
    except subprocess.CalledProcessError as exc:
        ok(PROVES["0ef1c37afd86"]["1"], False, f"{exc.cmd[0]} exited {exc.returncode}")
        return
    ok(PROVES["0ef1c37afd86"]["1"], True, "both trees copied")
    in_pre, in_now = _paths(pre_tree), _paths(now_tree)
    ok(PROVES["1bfbc0832d8c"]["1"], in_pre == in_now,
       f"pre-only {sorted(in_pre - in_now)[:5]} ({len(in_pre - in_now)}), "
       f"now-only {sorted(in_now - in_pre)[:5]} ({len(in_now - in_pre)}); {len(in_now)} paths")
    pre, now, slow, pre_e = [], [], [], []
    for rnd in range(_ROUNDS):
        for tree, out in _abba(rnd, (pre_tree, pre), (now_tree, now)):
            home = base / f"c-{tree.name}-{rnd}"
            try:
                out.append(_bench(home, False, repo=tree))
            finally:
                _stop(home)
    plant = PLANT_S
    slow_tree = _planted(now_tree, base / "c-trees", plant)
    for rnd in range(_ROUNDS):
        for tree, out in _abba(rnd, (pre_tree, pre_e), (slow_tree, slow)):
            home = base / f"e-{tree.name}-{rnd}"
            try:
                out.append(_bench(home, False, repo=tree))
            finally:
                _stop(home)
    thome = base / "tcp"
    try:
        tcp = _bench(thome, True)
    finally:
        _stop(thome, no_unix=True)
    p_pre, p_now, p_slow = statistics.median(pre), statistics.median(now), statistics.median(slow)
    p_pre_e = statistics.median(pre_e)
    print(f"         unix p50 pre-build {p_pre:.0f} us, now {p_now:.0f} us "
          f"(rounds {[round(x) for x in pre]} / {[round(x) for x in now]}, pre spread "
          f"{max(pre) - min(pre):.0f} us; min/min {latency_ratio(pre, now):.3f}); plant {plant * 1e6:.0f} us; beside it pre-build "
          f"{p_pre_e:.0f} us, planted {p_slow:.0f} us (rounds {[round(x) for x in pre_e]} / "
          f"{[round(x) for x in slow]}); tcp loopback p50 {tcp:.0f} us")
    r_now, r_slow = latency_ratio(pre, now), latency_ratio(pre_e, slow)
    within = r_now == r_now and r_now <= 1.10
    ok(PROVES["5183005fa134"]["c"], within and tcp == tcp,
       f"pre={p_pre:.0f}us now={p_now:.0f}us tcp={tcp:.0f}us")
    ok(PROVES["1bfbc0832d8c"]["2"], within, f"pre={p_pre:.0f}us now={p_now:.0f}us")
    ok(PROVES["1bfbc0832d8c"]["3"], r_slow == r_slow and r_slow > 1.10,
       f"min pre={min(pre_e):.0f}us min planted={min(slow):.0f}us plant={plant * 1e6:.0f}us "
       f"(planted/pre {r_slow:.3f}, bound 1.10)")


def main() -> int:
    from cairn.tools.scratch.scratch import scratch_dir
    base = Path(scratch_dir("bus-tcp"))
    a_home = base / "a1"
    try:
        tooth_a1_no_af_unix_lazy_starts_over_tcp(a_home)
    except Exception as exc:  # noqa: BLE001
        ok("tooth_a1_no_af_unix_lazy_starts_over_tcp", False, f"raised {type(exc).__name__}: {exc}")
    finally:
        _stop(a_home, no_unix=True)
    try:
        tooth_f_the_bound_reads_measured_equal_trees_as_within()
    except Exception as exc:  # noqa: BLE001
        ok("tooth_f_the_bound_reads_measured_equal_trees_as_within", False, f"raised {type(exc).__name__}: {exc}")
    for tooth, arg in ((tooth_a2_server_claims_without_fcntl, base),
                       (tooth_a3_windows_spawn_flags, base / "a3"),
                       (tooth_b_the_lan_door, base),
                       (tooth_c_latency, base)):
        try:
            tooth(arg)
        except Exception as exc:  # noqa: BLE001 — every tooth prints; none stops the rest
            ok(tooth.__name__, False, f"raised {type(exc).__name__}: {exc}")
    if FAILURES:
        print(f"RED — {len(FAILURES)} failed")
        return 1
    print("GREEN — the bus speaks TCP on a box with no AF_UNIX, and only to pinned boxes")
    return 0


def test_the_bus_speaks_tcp():
    assert main() == 0, FAILURES


if __name__ == "__main__":
    sys.exit(main())
