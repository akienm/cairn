#!/usr/bin/env bash
# cairn/devices/recovery/bootstrap.sh — the HOST-SEAM that brings the floor up before Claude Code starts.
#
# Charter + why: cairn/devices/recovery/intention+why.json
# Ticket:        CairnCommons/tickets/superclaude-starts-itself.json
#
# ── WHAT ─────────────────────────────────────────────────────────────────────
# Sourceable. Exposes four functions and owns one artifact (a venv in instance-space):
#
#   cairn_venv_dir        echo the venv path      (~/.cairn/venv, or $CAIRN_VENV)
#   cairn_python          echo the python to use  (venv's if usable, else system python3)
#   cairn_bootstrap_verify   re-runnable: is the floor up? 0 = yes. Writes findings, fixes nothing.
#   cairn_bootstrap_apply    replayable: bring the floor up. Never fatal, always reports.
#
# verify + apply are the two halves CLAUDE.md requires of a host-seam: the implementation
# lives where git cannot see it (a venv is machine-specific compiled bytes), so the seam
# carries a recipe to rebuild it and a check that re-measures it. The seal EXPIRES — the
# host drifts with nothing in git changing, which is exactly what happened here.
#
# ── WHY THIS EXISTS (measured 2026-07-30, not hypothesised) ──────────────────
# A session opened, tried to run one proof, and burned four tool calls finding out how:
# `cairn test` (right address, empty), pytest (nothing in this repo uses pytest — the
# tester runs proofs bare as [sys.executable, path]), a module path (absent), and finally
# reading the proof to find the answer in its docstring. Law 1: an answered question that
# did not become structure, re-derived. Underneath it sat a real defect — pyproject
# promised "`pip install -e .` stays green at all times" while the install had NEVER been
# performed, `cairn` imported only because cwd happened to be the repo root, and PEP 668
# refuses that install into system python outright. The promise could not have been kept
# where it was made.
#
# ── WHY THE VENV IS NOT IN THE REPO ──────────────────────────────────────────
# CLAUDE.md's three roots: class-space holds "no runtime state, ever". A tree of
# machine-specific compiled bytes is runtime state by any reading. The tell is decisive —
# a repo-local .venv/ would need gitignoring, and needing to hide something from git means
# it is in the wrong root. So it lives at ~/.cairn/venv (instance-space, never in git).
#
# ── WHY A CLEAN VENV, NOT --system-site-packages ─────────────────────────────
# Considered and refused. Inheriting system site-packages would let this box's existing
# psycopg2 satisfy the dependency with no download, which is tempting for an offline
# rescue. But it makes the floor's contents a function of what the host happens to have,
# which is the very hypothesis that put us here — and psycopg2 + psycopg2-binary in one
# import namespace is a documented shadowing footgun. Reproducibility over offline
# cleverness: a clean venv, a binary wheel, the same floor on every box.
#
# ── NEVER `set -e` IN THIS FILE ──────────────────────────────────────────────
# This is SOURCED by superclaude, whose prime directive is that nothing between parse and
# exec may abort the launch. `set -e` in a sourced file leaks into the CALLER's shell, so
# one failed probe here would kill the launch — the precise inverse of the rescue ethos
# (be the tier that still works when the machinery does not). Every function below RETURNS
# a code; not one of them exits.

CAIRN_BOOTSTRAP_SOURCED=1

# Windows (Git Bash): Python's default text encoding is the ANSI code page (cp1252), which cannot
# read or write the UTF-8 the charters and records are in. Measured: UnicodeDecodeError 0x90/0x8f/0x9d
# and UnicodeEncodeError U+2192/U+2693. Python in UTF-8 mode fixes every site and subprocess at once;
# POSIX hosts are already UTF-8 and are left alone.
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) export PYTHONUTF8=1 ;; esac

# Resolve through symlinks before dirname — superclaude is linked into ~/.local/bin, and
# without readlink -f this would compute the LINK's directory. Same lesson bin/cairn
# learned on 2026-07-26; it is written down in both places because both places pay for it.
CAIRN_RECOVERY_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
CAIRN_REPO_ROOT="$(cd "$CAIRN_RECOVERY_DIR/../../.." && pwd)"

# Findings accumulate here — one line each, complete enough to act on (see the report
# contract below). Reset by verify, appended to by apply.
CAIRN_BOOTSTRAP_FINDINGS=()

# ── THE PROBE (WATCHME) ──────────────────────────────────────────────────────
# The report answers "what is broken NOW". This answers the question that needed TIME:
# does a floor this seam REPORTED but could not fix actually get fixed — or does the same
# finding ride in on --append-system-prompt launch after launch, a diagnostic everyone has
# learned to scroll past? That is unanswerable from any single run and from anything in
# git, so it is not a proof; it is a probe that lives where it watches (Law 3).
#
# It writes to its own namespace, ~/.cairn/logs/boot, so a boot's trail is greppable apart
# from ordinary shell traffic. Every launch appends what was tried, what came back, and
# what it cost; the last 1000 lines are the evidence.
if [[ -z "${CAIRN_LOGGER_SOURCED:-}" && -r "$CAIRN_REPO_ROOT/bin/logger_for_bash" ]]; then
  # shellcheck source=/dev/null
  source "$CAIRN_REPO_ROOT/bin/logger_for_bash" 2>/dev/null || true
fi

# Saves and restores CAIRN_LOGTARGET around every call rather than exporting it once.
# This file is SOURCED — setting the namespace globally would hijack the logging of any
# interactive shell that sourced it, and keep it hijacked. A child process gets its own
# namespace for free by exporting; a sourced file has to put it back.
_cairn_boot_log() {
  declare -F lognote >/dev/null 2>&1 || return 0
  local _save="${CAIRN_LOGTARGET:-}" _had="${CAIRN_LOGTARGET+set}"
  CAIRN_LOGTARGET="${CAIRN_BOOT_LOG:-$HOME/.cairn/logs/boot}"
  lognote "$@" 2>/dev/null
  if [[ -n "$_had" ]]; then CAIRN_LOGTARGET="$_save"; else unset CAIRN_LOGTARGET; fi
  return 0
}

cairn_venv_dir() {
  echo "${CAIRN_VENV:-$HOME/.cairn/venv}"
}

# sudo that never prompts: passwordless if the host allows it, else the session password
# superclaude collected at launch (CAIRN_SUDO_PW, served to sudo -A by SUDO_ASKPASS — Akien,
# 2026-11-11: "putting it in an env var that goes away when the session ends"). A prompt here
# would hang a sourced, non-interactive caller, so neither branch can ever ask.
_cairn_sudo() {
  command -v sudo >/dev/null 2>&1 || return 127
  if sudo -n true 2>/dev/null; then sudo -n "$@"; return $?; fi
  if [[ -n "${CAIRN_SUDO_PW:-}" && -x "${SUDO_ASKPASS:-}" ]]; then sudo -A "$@" </dev/null; return $?; fi
  return 1
}

# The venv's interpreter, wherever the host puts it: bin/python3 on POSIX, Scripts/python.exe
# under Git Bash. When neither exists yet, the POSIX path is returned (the absent-venv message
# names it, and apply re-resolves after it creates the venv).
_cairn_venv_python() {
  local d
  d="$(cairn_venv_dir)"
  if [[ ! -x "$d/bin/python3" && -x "$d/Scripts/python.exe" ]]; then echo "$d/Scripts/python.exe"; else echo "$d/bin/python3"; fi
}

# The HOST interpreter that builds the venv. `python3` is the name on POSIX, but on Windows
# (measured 2026-11-13, a fresh Win11 box) it resolves to the Microsoft Store alias stub in
# WindowsApps, which prints "Python was not found" and exits 49 — and the python.org/winget
# install ships python.exe and py.exe, never python3.exe. So a name is accepted only if it
# RUNS, first that does wins: python3 (every POSIX host, unchanged), then python, then py.
_cairn_host_python() {
  local c
  for c in python3 python py; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)' >/dev/null 2>&1; then
      echo "$c"; return 0
    fi
  done
  return 1
}

cairn_python() {
  local vpy
  vpy="$(cairn_venv_dir)/bin/python3"
  if [[ -x "$vpy" ]]; then echo "$vpy"; return; fi
  # Windows (Git Bash): the venv keeps its interpreter in Scripts/ (bin/cairn knows the same).
  vpy="$(cairn_venv_dir)/Scripts/python.exe"
  if [[ -x "$vpy" ]]; then echo "$vpy"; else _cairn_host_python || echo "python3"; fi
}

# The stamp gates only the EXPENSIVE half (a pip install costs seconds). It is not itself
# the verify — a matching stamp over a broken venv is a lie, and Law 3 says the floor is
# not known to be up until it is measured. So verify does both: the stamp decides whether
# a REBUILD is owed, and a real import decides whether the floor is actually there.
_cairn_stamp_want() {
  local py_version
  py_version="$("$(_cairn_host_python || echo python3)" -V 2>&1)"
  # Repo path is in the stamp because the editable install points AT it: the same venv
  # against a moved checkout is stale even with an identical pyproject.
  printf '%s\n%s\n%s\n' \
    "$CAIRN_REPO_ROOT" \
    "$py_version" \
    "$(sha256sum "$CAIRN_REPO_ROOT/pyproject.toml" 2>/dev/null | cut -d' ' -f1)"
}

_cairn_stamp_file() { echo "$(cairn_venv_dir)/.cairn-stamp"; }

# ── the house root (ticket 9376fc60cdcf) — one declared checkout owns the house venv ──
# floor.py declare is the one writer of the file; this mirror only reads it. A launcher from
# another checkout verifies against the house and never pip-installs into its venv (measured
# 2026-12-06: a worktree's bare bin/cairn repointed the live venv through apply).
_cairn_house_file() { echo "$HOME/.cairn/devices/recovery/0/house_root.json"; }
_cairn_house_field() { sed -n "s/.*\"$1\": *\"\([^\"]*\)\".*/\1/p" "$(_cairn_house_file)" 2>/dev/null | head -n 1; }
_cairn_phys() { (cd "$1" 2>/dev/null && pwd -P) || echo "$1"; }
_cairn_same() { [[ "$(_cairn_phys "$1")" == "$(_cairn_phys "$2")" ]]; }
# Echoes the house root when a declaration governs this venv and names another checkout (rc 0);
# rc 1 when none governs; rc 2 when the file stands but cannot be read.
_cairn_foreign_house() {
  local root venv
  [[ -e "$(_cairn_house_file)" ]] || return 1
  root="$(_cairn_house_field root)"; venv="$(_cairn_house_field venv)"
  [[ -n "$root" && -n "$venv" ]] || return 2
  _cairn_same "$venv" "$(cairn_venv_dir)" || return 1
  _cairn_same "$root" "$CAIRN_REPO_ROOT" && return 1
  echo "$root"
}

# ── the POSIX names on a Windows venv ────────────────────────────────────────
# Every device launcher (cairn/devices/*/0/bin/*, bin/cmd/*) is written the POSIX way:
# `export PATH="$CAIRN_VENV/bin:$PATH"; exec python3 ...`. A Windows venv has neither name —
# Scripts/, not bin/, and python.exe, not python3.exe — so measured 2026-11-13 on a fresh
# Win11 box, bare `cairn` fell through to the Microsoft Store stub ("Python was not found",
# exit 49). Rather than teach ~30 launchers two spellings, the venv is given the POSIX ones:
# Scripts/python3.exe (a copy of the venv launcher, which finds pyvenv.cfg one level up from
# wherever it is called) and bin -> Scripts. POSIX hosts already have both and are untouched.
_cairn_is_windows() { case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) return 0 ;; esac; return 1; }
_cairn_windows_posix_names() {
  local venv="$1"
  _cairn_is_windows || return 0
  [[ -x "$venv/Scripts/python.exe" ]] || return 1
  [[ -x "$venv/Scripts/python3.exe" ]] || cp "$venv/Scripts/python.exe" "$venv/Scripts/python3.exe" || return 1
  if [[ ! -e "$venv/bin" ]]; then
    ( cd "$venv" && MSYS=winsymlinks:nativestrict ln -s Scripts bin ) || return 1
  fi
  [[ -x "$venv/bin/python3" ]]
}

# ── verify — re-runnable, measures, repairs nothing ──────────────────────────
# Returns 0 when the floor is up. Every failure appends a finding carrying what a fixer
# needs on the FIRST report: what was probed, what came back, and where it lives. Akien's
# framework — a diagnostic that forces a second run to gather more has failed at its job.
cairn_bootstrap_verify() {
  CAIRN_BOOTSTRAP_FINDINGS=()
  local venv vpy rc out
  venv="$(cairn_venv_dir)"
  vpy="$(_cairn_venv_python)"
  _cairn_boot_log "verify: begin — venv=$venv root=$CAIRN_REPO_ROOT"
  local house hrc
  house="$(_cairn_foreign_house)"; hrc=$?
  if [[ $hrc -eq 2 ]]; then
    CAIRN_BOOTSTRAP_FINDINGS+=("HOUSE DECLARATION UNREADABLE at $(_cairn_house_file) — which checkout owns $venv cannot be known, so nothing is repointed. Repair by hand: fix or remove the file, then python <house checkout>/cairn/devices/recovery/floor.py declare")
    _cairn_boot_log "verify: FAIL house-unreadable"
    return 1
  fi

  if ! _cairn_host_python >/dev/null; then
    CAIRN_BOOTSTRAP_FINDINGS+=("NO RUNNABLE PYTHON 3 ON PATH (tried python3, python, py) — nothing below can be measured. PATH=$PATH")
    _cairn_boot_log "verify: FAIL no-python3 — PATH=$PATH"
    return 1
  fi

  if [[ ! -x "$vpy" ]]; then
    _cairn_boot_log "verify: FAIL venv-absent — $vpy is not executable"
    CAIRN_BOOTSTRAP_FINDINGS+=("VENV ABSENT at $venv (no $vpy). Nothing is installed; \`cairn\` imports only from the repo root, and only by cwd accident. Repair: cairn_bootstrap_apply, or \`python3 -m venv $venv && $venv/bin/pip install -e $CAIRN_REPO_ROOT\`.")
    return 1
  fi

  # The real measurement: does the import root actually resolve, from a cwd that is NOT
  # the repo? Running this from / is the whole point — importing from the repo root proves
  # nothing, because that is the accident we are trying to stop relying on.
  out="$(cd / && "$vpy" -c 'import cairn, sys; print(cairn.__file__)' 2>&1)"; rc=$?
  _cairn_boot_log "verify: probe import-cairn-from-/ -> rc=$rc out=${out//$'\n'/ | }"
  if [[ $rc -ne 0 ]]; then
    CAIRN_BOOTSTRAP_FINDINGS+=("IMPORT ROOT BROKEN — \`$vpy -c 'import cairn'\` run from / exited $rc. Output: ${out//$'\n'/ | }. The venv exists but the editable install is missing or points elsewhere. Repair: $venv/bin/pip install -e $CAIRN_REPO_ROOT")
    return 1
  fi
  # A venv that imports SOME OTHER checkout's cairn is a subtler wrong than none at all.
  # Git Bash: python prints C:\... while the launcher's root is /c/...; compare in one spelling.
  if command -v cygpath >/dev/null 2>&1; then out="$(cygpath -u "$out")"; fi
  local want="$CAIRN_REPO_ROOT"
  if [[ -n "$house" ]]; then   # a foreign launcher measures the declared house's floor, physically
    want="$(_cairn_phys "$house")"; out="$(readlink -f "$out" 2>/dev/null || echo "$out")"
  fi
  case "$out" in
    "$want"/*) : ;;
    *) CAIRN_BOOTSTRAP_FINDINGS+=("IMPORT ROOT POINTS ELSEWHERE — \`import cairn\` resolves to $out but this launcher lives under $CAIRN_REPO_ROOT. The venv is installed against a different checkout. Repair: $venv/bin/pip install -e $CAIRN_REPO_ROOT")
       _cairn_boot_log "verify: FAIL import-points-elsewhere — $out is not under $CAIRN_REPO_ROOT"
       return 1 ;;
  esac

  out="$(cd / && "$vpy" -c 'import psycopg2; print(psycopg2.__version__)' 2>&1)"; rc=$?
  _cairn_boot_log "verify: probe import-psycopg2 -> rc=$rc out=${out//$'\n'/ | }"
  if [[ $rc -ne 0 ]]; then
    CAIRN_BOOTSTRAP_FINDINGS+=("psycopg2 MISSING from the venv — exited $rc. Output: ${out//$'\n'/ | }. cairn/devices/db_domain/ imports it at module scope, so the db domain will fail far from this cause. Repair: $venv/bin/pip install -e $CAIRN_REPO_ROOT")
    return 1
  fi

  if [[ -z "$house" && "$(cat "$(_cairn_stamp_file)" 2>/dev/null)" != "$(_cairn_stamp_want)" ]]; then
    CAIRN_BOOTSTRAP_FINDINGS+=("FLOOR IS STALE — the venv works but its stamp does not match the current pyproject.toml / python / checkout path. Dependencies may have moved since it was built. Repair: cairn_bootstrap_apply")
    _cairn_boot_log "verify: FAIL stamp-mismatch — a rebuild is owed"
    return 1
  fi

  if _cairn_is_windows && [[ ! -x "$venv/bin/python3" ]]; then
    CAIRN_BOOTSTRAP_FINDINGS+=("WINDOWS VENV LACKS ITS POSIX NAMES — $venv/bin/python3 does not run, so every device launcher that does \`PATH=\$CAIRN_VENV/bin:\$PATH; exec python3\` falls through to the Microsoft Store stub (exit 49). Repair: cairn_bootstrap_apply (lays Scripts/python3.exe and bin -> Scripts)")
    _cairn_boot_log "verify: FAIL windows-posix-names — $venv/bin/python3 absent"
    return 1
  fi

  _cairn_boot_log "verify: OK floor is up"
  return 0
}

# ── apply — replayable, brings the floor up, never fatal ─────────────────────
# Returns 0 if the floor is up when it finishes. Findings survive for the report.
cairn_bootstrap_apply() {
  local venv vpy rc out
  venv="$(cairn_venv_dir)"
  vpy="$(_cairn_venv_python)"
  # The probe's sharpest signal: apply running AT ALL means the previous launch's floor did
  # not survive. Two applies in a row for the same reason is a repair that is not repairing.
  _cairn_boot_log "apply: begin — the floor was not up"
  local house hrc
  house="$(_cairn_foreign_house)"; hrc=$?
  if [[ $hrc -eq 2 ]]; then
    CAIRN_BOOTSTRAP_FINDINGS+=("HOUSE DECLARATION UNREADABLE at $(_cairn_house_file) — nothing is repointed. Repair by hand: fix or remove the file, then python <house checkout>/cairn/devices/recovery/floor.py declare")
    return 1
  fi
  if [[ -n "$house" ]]; then
    CAIRN_BOOTSTRAP_FINDINGS+=("FOREIGN CHECKOUT — NOT REPOINTED: $venv belongs to the house checkout $house (declared in $(_cairn_house_file)); this launcher lives under $CAIRN_REPO_ROOT and never pip-installs into it (ticket 9376fc60cdcf). The house venv's own floor: run apply from $house. A floor for this checkout: CAIRN_VENV=<a scratch venv>.")
    _cairn_boot_log "apply: REFUSED foreign-checkout — $CAIRN_REPO_ROOT is not the declared house $house"
    return 1
  fi

  local hpy
  if ! hpy="$(_cairn_host_python)"; then
    CAIRN_BOOTSTRAP_FINDINGS+=("CANNOT REPAIR — no runnable python 3 on PATH (tried python3, python, py) to build a venv with. This is below Cairn's floor; it needs a host fix (apt install python3; on Windows: winget install Python.Python.3.14) before anything here can run.")
    return 1
  fi

  # A HALF-BUILT VENV IS NOT A VENV (measured 2026-11-11, akienasus, a fresh 24.04 box):
  # `python3 -m venv` without ensurepip exits 1 but LEAVES bin/python3 behind, with no pip.
  # Every later launch then saw an executable interpreter, skipped the create, and failed
  # the install on "No module named pip", forever. So a venv whose interpreter cannot run
  # pip is rebuilt (--clear), never installed into.
  local rebuild=()
  if [[ -x "$vpy" ]] && ! "$vpy" -m pip --version >/dev/null 2>&1; then
    _cairn_boot_log "apply: step half-built-venv — $vpy exists but has no pip; rebuilding with --clear"
    rebuild=(--clear)
  fi
  # A VENV WHOSE INTERPRETER WAS UPGRADED AWAY IS NOT A VENV EITHER (measured 2026-11-11,
  # akienasus after 24.04→26.04): bin/python3 -> /usr/bin/python3.12, which no longer exists.
  # `python3 -m venv` over that dangling link exits 1 with ENOENT on bin/python3; --clear works.
  if [[ ! -x "$vpy" && -e "$venv/pyvenv.cfg" ]]; then
    _cairn_boot_log "apply: step stale-venv — $venv exists but $vpy does not run (interpreter gone); rebuilding with --clear"
    rebuild=(--clear)
  fi

  if [[ ! -x "$vpy" || ${#rebuild[@]} -gt 0 ]]; then
    # `python3 -m venv` does NOT create intermediate directories — measured 2026-07-30,
    # it exits 1 with ENOENT on the parent. On a genuinely bare box ~/.cairn does not
    # exist yet, which is precisely the box this tier exists to serve, so the seam makes
    # its own parent rather than reporting a failure it could have prevented.
    mkdir -p "$(dirname "$venv")" 2>/dev/null
    out="$("$hpy" -m venv ${rebuild[@]+"${rebuild[@]}"} "$venv" 2>&1)"; rc=$?
    _cairn_boot_log "apply: step create-venv \`python3 -m venv $venv\` -> rc=$rc out=${out//$'\n'/ | }"
    # Debian/Ubuntu ship python3 WITHOUT ensurepip; it is the python3-venv package. This
    # branch fires on the measured output naming ensurepip, never on a guess, and only
    # when sudo can actually be used without a prompt (passwordless, or the session's
    # password that superclaude collected — _cairn_sudo).
    if [[ $rc -ne 0 && "$out" == *ensurepip* ]] && command -v apt-get >/dev/null 2>&1; then
      local apt_out apt_rc
      apt_out="$(_cairn_sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y python3-venv 2>&1)"; apt_rc=$?
      if [[ $apt_rc -ne 0 ]]; then
        _cairn_sudo env DEBIAN_FRONTEND=noninteractive apt-get update >/dev/null 2>&1
        apt_out="$(_cairn_sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y python3-venv 2>&1)"; apt_rc=$?
      fi
      _cairn_boot_log "apply: step apt-python3-venv -> rc=$apt_rc out=$(tail -n 3 <<<"$apt_out" | tr '\n' '|')"
      if [[ $apt_rc -eq 0 ]]; then
        out="$("$hpy" -m venv --clear "$venv" 2>&1)"; rc=$?
        _cairn_boot_log "apply: step create-venv-retry -> rc=$rc out=${out//$'\n'/ | }"
      else
        CAIRN_BOOTSTRAP_FINDINGS+=("PYTHON3-VENV NOT INSTALLABLE — the venv create reported ensurepip missing, and \`sudo apt-get install -y python3-venv\` exited $apt_rc: $(tail -n 3 <<<"$apt_out" | tr '\n' '|'). sudo needs a password this launch does not hold, or apt is offline. Repair: sudo apt-get install -y python3-venv, then cairn_bootstrap_apply.")
      fi
    fi
    if [[ $rc -ne 0 ]]; then
      # The hint names CANDIDATES, never a cause. An earlier draft asserted "usually the
      # missing ensurepip package" and was measured saying exactly that over an ENOENT on
      # the parent directory — a diagnostic surface that confidently names the wrong cause
      # is worse than one that stays quiet (Law 7). The measured Output above is the fact;
      # everything after it is labelled as a guess.
      CAIRN_BOOTSTRAP_FINDINGS+=("VENV CREATE FAILED — \`python3 -m venv $venv\` exited $rc. Output: ${out//$'\n'/ | }. Read that output first; candidates if it is unclear: ensurepip absent (apt install python3-venv), the path not writable, or the disk full.")
      return 1
    fi
    vpy="$(_cairn_venv_python)"
  fi

  # --editable: the import root must FOLLOW the working tree, not snapshot it. A regular
  # install would freeze today's bytes and every later edit would be invisible to anything
  # importing cairn from outside the repo — a silent lie, the worst kind (Law 7).
  out="$("$vpy" -m pip install --quiet --editable "$CAIRN_REPO_ROOT" 2>&1)"; rc=$?
  _cairn_boot_log "apply: step editable-install \`$vpy -m pip install -e $CAIRN_REPO_ROOT\` -> rc=$rc out=${out//$'\n'/ | }"
  if [[ $rc -ne 0 ]]; then
    CAIRN_BOOTSTRAP_FINDINGS+=("EDITABLE INSTALL FAILED — \`$vpy -m pip install -e $CAIRN_REPO_ROOT\` exited $rc. Output: ${out//$'\n'/ | }. If this is a network failure the box is offline and the floor cannot be built from PyPI; the venv itself is fine and the repo-root cwd path still works.")
    return 1
  fi

  if ! _cairn_windows_posix_names "$venv"; then
    CAIRN_BOOTSTRAP_FINDINGS+=("WINDOWS POSIX NAMES NOT LAID — could not create $venv/Scripts/python3.exe and/or the $venv/bin -> Scripts link. Device launchers will reach the Microsoft Store stub. Check that $venv is writable and that native symlinks are allowed (Developer Mode, or MSYS=winsymlinks:nativestrict).")
    _cairn_boot_log "apply: step windows-posix-names -> FAIL"
    return 1
  fi

  # Stamp LAST and only on success — a stamp written before the install would mark a floor
  # that was never laid, and the fast path would then skip the repair forever.
  _cairn_stamp_want > "$(_cairn_stamp_file)" 2>/dev/null

  cairn_bootstrap_verify
  rc=$?
  if [[ $rc -eq 0 ]]; then   # the one writer declares; it no-ops unless none stands (ticket 9376fc60cdcf)
    _cairn_boot_log "apply: declare --auto -> $("$vpy" "$CAIRN_RECOVERY_DIR/floor.py" declare --auto 2>&1 | tail -n 1)"
  fi
  _cairn_boot_log "apply: end -> rc=$rc (0 = the floor is up after repair)"
  return $rc
}

# ── the report — what reaches Claude ─────────────────────────────────────────
# Two destinations, because they answer different questions:
#   (1) ~/.cairn/logs/preflight.json — durable, forensic, survives the session.
#   (2) stdout of this function      — the text superclaude hands to Claude Code via
#                                      --append-system-prompt, so the session OPENS
#                                      already knowing what is broken.
# Silence when the floor is up is the whole design: the tool is invisible when it works,
# and speaks only when there is something for Claude to fix.
cairn_bootstrap_report() {
  local venv logdir
  venv="$(cairn_venv_dir)"
  logdir="$HOME/.cairn/logs"
  mkdir -p "$logdir" 2>/dev/null

  # JSON through python3's own encoder — hand-rolled escaping in bash is how a report
  # becomes unparseable at the exact moment someone needs it.
  local rpy
  if rpy="$(_cairn_host_python)"; then
    CAIRN_RPT_VENV="$venv" CAIRN_RPT_ROOT="$CAIRN_REPO_ROOT" \
    CAIRN_RPT_FINDINGS="$(printf '%s\n' ${CAIRN_BOOTSTRAP_FINDINGS+"${CAIRN_BOOTSTRAP_FINDINGS[@]}"})" \
    "$rpy" -c '
import json, os, sys, datetime
findings = [f for f in os.environ.get("CAIRN_RPT_FINDINGS", "").split("\n") if f.strip()]
json.dump({
    "component": "cairn/devices/recovery/bootstrap.sh",
    "measured_at": datetime.datetime.now().isoformat(timespec="seconds"),
    "venv": os.environ["CAIRN_RPT_VENV"],
    "repo_root": os.environ["CAIRN_RPT_ROOT"],
    "floor_up": not findings,
    "findings": findings,
}, open(sys.argv[1], "w"), indent=2)
' "$logdir/preflight.json" 2>/dev/null
  fi

  # The probe's payload line. Findings here are the ones that SURVIVED apply — the set that
  # reaches Claude and asks to be fixed. Grep `report:` in ~/.cairn/logs/boot and the same
  # finding text recurring across launches is the measurement: reported, and not fixed.
  _cairn_boot_log "report: findings=${#CAIRN_BOOTSTRAP_FINDINGS[@]} floor_up=$([[ ${#CAIRN_BOOTSTRAP_FINDINGS[@]} -eq 0 ]] && echo yes || echo no)"
  local f
  for f in ${CAIRN_BOOTSTRAP_FINDINGS+"${CAIRN_BOOTSTRAP_FINDINGS[@]}"}; do
    _cairn_boot_log "report: unfixed — $f"
  done

  [[ ${#CAIRN_BOOTSTRAP_FINDINGS[@]} -eq 0 ]] && return 0

  echo "CAIRN PREFLIGHT — the launcher tried to bring the floor up and could not finish."
  echo "These are MEASURED at launch (host-seam: cairn/devices/recovery/bootstrap.sh), not guesses."
  echo "Full record: $logdir/preflight.json  ·  re-measure: cairn_bootstrap_verify"
  echo
  local f
  for f in "${CAIRN_BOOTSTRAP_FINDINGS[@]}"; do echo "  - $f"; done
  echo
  echo "Until these are fixed, python3 outside $CAIRN_REPO_ROOT cannot import cairn."
  return 1
}

# ── wire — instance-space bins from class-space, sourceable, exits never ─────
# Lifted whole from bootstrap_first_run.sh's step 3 on 2026-09-16 (ticket 0853294fe972) so
# the one wiring recipe has its callers — the first run, bin/cairn's floor check, and bin/cairn's
# dispatch for one addressed instance — and no copy. Uses CAIRN_INSTANCE_ROOT (default
# $HOME/.cairn/devices). Prints "linked N already M left K", counting class VERBS:
#   linked   symlinks made or repointed this pass
#   already  class verbs whose instance link already resolved to them (every verb under an
#            instance bin that IS its class bin counts here)
#   left     class verbs not linked because a hand-placed real file stands at the address
# THE UNIT IS THE FILE, NOT THE DIRECTORY (ticket f0ffa0db0952): a verb added to a class bin is
# linked into an instance bin that already exists. An instance bin that resolves to its class
# bin (a whole-directory symlink into the repo) is never written under: a per-file link there
# would commit a self-pointing link into class-space. A real file is never overwritten and a
# stale link is never pruned (instance-space has no undo, bin/cmd/deletegate).
#
#   cairn_wire_instances                       the full walk: superclaude, then every device's
#                                              class bin into instance 0
#   cairn_wire_instances <device> <instance>   that device's class bin into that instance only
#
# Nothing here is fatal except a refused argument (return 1, nothing created): a link that
# cannot be made is a finding the first run prints, not an abort.
cairn_wire_instances() {
  local instance_root="${CAIRN_INSTANCE_ROOT:-$HOME/.cairn/devices}"
  local linked=0 already=0 left=0

  _cairn_wire_link() {  # class_script inst_bin [verb] — one verb, the per-file rule
    # Both ln calls run under MSYS=winsymlinks:nativestrict (as the venv link at :198): in Git
    # Bash with MSYS unset a bare `ln -s` lays a COPY, which the next walk names hand-placed
    # and leaves stale. nativestrict lays a real link or fails loud (ticket 83ed9ee99acf);
    # POSIX shells ignore MSYS.
    local script="$1" inst_bin="$2" name="${3:-}"
    [[ -n "$name" ]] || name="$(basename "$script")"
    local at="$inst_bin/$name"
    if [[ -L "$at" ]]; then
      if [[ "$(readlink -f "$at" 2>/dev/null)" == "$(readlink -f "$script")" ]]; then
        already=$((already + 1))
      else
        MSYS=winsymlinks:nativestrict ln -sfn "$script" "$at" 2>/dev/null || echo "cairn wire: could not repoint $at" >&2
        linked=$((linked + 1))
      fi
    elif [[ -e "$at" ]]; then
      echo "cairn wire: hand-placed file stands where class verb $name would link: $at" >&2
      left=$((left + 1))
    else
      mkdir -p "$inst_bin" 2>/dev/null || true
      MSYS=winsymlinks:nativestrict ln -s "$script" "$at" 2>/dev/null || echo "cairn wire: could not link $at" >&2
      linked=$((linked + 1))
    fi
  }

  _cairn_wire_device() {
    local device="$1" instance="${2:-0}" class_bin="$3"
    local inst_bin="$instance_root/$device/$instance/bin"
    [[ -d "$class_bin" ]] || return 0
    local script
    local cls_real
    cls_real="$(readlink -f "$class_bin" 2>/dev/null)"
    if [[ -n "$cls_real" && "$(readlink -f "$inst_bin" 2>/dev/null)" == "$cls_real" ]]; then
      for script in "$class_bin"/*; do
        [[ -f "$script" && -x "$script" ]] && already=$((already + 1))
      done
      return 0
    fi
    for script in "$class_bin"/*; do
      [[ -f "$script" && -x "$script" ]] || continue
      _cairn_wire_link "$script" "$inst_bin"
    done
  }

  if [[ $# -gt 0 ]]; then
    local device="${1:-}" instance="${2:-}"
    if [[ $# -ne 2 ]]; then
      echo "cairn_wire_instances: takes no arguments or <device> <instance>, got $# argument(s)" >&2
      return 1
    fi
    if [[ ! "$instance" =~ ^[0-9]+$ ]]; then
      echo "cairn_wire_instances: instance must be a non-negative integer, got '$instance'" >&2
      return 1
    fi
    if [[ -z "$device" || "$device" == */* || ! -d "$CAIRN_REPO_ROOT/cairn/devices/$device/0/bin" ]]; then
      echo "cairn_wire_instances: no class bin for device '$device' at $CAIRN_REPO_ROOT/cairn/devices/$device/0/bin" >&2
      return 1
    fi
    _cairn_wire_device "$device" "$instance" "$CAIRN_REPO_ROOT/cairn/devices/$device/0/bin"
  else
    # superclaude is Python on every box (outline 10.3.2.1); the file is superclaude.py and the
    # verb it answers to is superclaude, as bin/cairn.py's _wire_instances lays it.
    local sc="$CAIRN_REPO_ROOT/cairn/devices/cc/superclaude.py"
    [[ -f "$sc" && -x "$sc" ]] && _cairn_wire_link "$sc" "$instance_root/superclaude/0/bin" superclaude
    local dev_dir dev
    for dev_dir in "$CAIRN_REPO_ROOT"/cairn/devices/*/; do
      [[ -d "$dev_dir" ]] || continue
      dev="$(basename "$dev_dir")"
      [[ -d "$dev_dir/0/bin" ]] && _cairn_wire_device "$dev" "0" "$dev_dir/0/bin"
    done
  fi
  _cairn_boot_log "wire: linked=$linked already=$already left=$left root=$instance_root"
  echo "linked $linked already $already left $left"
  return 0
}
