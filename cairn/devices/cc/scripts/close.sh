#!/bin/bash
# close.sh <id> "<PROVED note>" — commit and push the house, cross PROVED at codemother's clearance gate,
# cleanup, commit, push. The gate derives the proofs; the note rides the PROVED commit message.
# The house commons is never committed, pulled or pushed here: codemother's commons machine is its one
# writer (outline 9.4.15, ticket 557e115bdff5), and every record a crossing writes there lands through it.
# Exit 0 = PROVED; 1 = refused; 2 = hollow voided; 3 = clearance unanswered; 4 = a crossing accepted short of PROVED;
# 5 = the house not committed or not pushed ("NOT PUSHED:"/"NOT COMMITTED:" names it), or a path in the house commons
#     left dirty after the doors ran ("COMMONS DIRTY:" names it), printed before any crossing line;
# 6 = the hollow is not ready ("HOLLOW NOT READY (proved)" names each proof): nothing crossed (f4d289446dba).
set -u
ID=$1; NOTE=$2; shift 2
C=~/dev/src/cairn; CC=~/dev/src/CairnCommons
X=~/dev/src/cairn/cairn/devices/cc/scripts/sail.py
TRAILER=$'\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\nClaude-Session: '"${CLAUDE_SESSION_URL:?set CLAUDE_SESSION_URL to the session URL}"
# A commit's pre-commit hook may reseal, and a reseal names every ticket whose hollow it voided
# ("HOLLOW VOIDED"). That line was swallowed here, and the cross below then bounced to FIXME
# (measured 2026-11-13 by akienasus). It is surfaced now, and a void stops the close BEFORE the cross.
VOIDED=0
# the proofs the after-PROVED reseal ran: their seals join the PROVED commit (c8b95b8c8dae)
ALSO=
. "$(cd "$(dirname "$0")" && pwd)/sync_repo.sh" || { echo "NOT PUSHED: sync_repo.sh did not load"; exit 5; }
# A path left dirty in the house commons after the doors ran was written beside its one writer. The machine
# leaves its own write dirty only until its commit lands, so a path is named only when every read finds it.
commons_clean() {
  local left now i
  left=$(git -C "$CC" status --porcelain -uall 2>&1) || { echo "COMMONS UNREAD: $CC: $left"; return 1; }
  left=$(echo "$left" | cut -c4- | sort)
  for i in 1 2; do
    [ -z "$left" ] && return 0
    sleep "${CAIRN_CC_COMMONS_SETTLE_S:-5}"
    now=$(git -C "$CC" status --porcelain -uall 2>&1) || { echo "COMMONS UNREAD: $CC: $now"; return 1; }
    left=$(comm -12 <(echo "$left") <(echo "$now" | cut -c4- | sort))
  done
  [ -z "$left" ] && return 0
  echo "COMMONS DIRTY: $(echo $left | cut -c1-300) — written beside codemother's commons machine, its one writer (outline 9.4.15)"
  return 1
}
commit_all() {
  # the house stages only the seals this ticket's step wrote, never 'git add -u' over another hand's edits (91908f3b3bb3)
  local out; out=$(cd $C && N=$(python3 $C/cairn/devices/cc/scripts/house_paths.py $ID $CC ${ALSO:-}) && [ -n "$N" ] && git add -- $N && git commit -qm "$ID: $1$TRAILER" -- $N 2>&1)
  if echo "$out" | grep -q "HOLLOW VOIDED"; then
    echo "$out" | grep -A3 "HOLLOW VOIDED"; VOIDED=1
  fi
  # A commit that did not land leaves the step's own paths dirty: read that, not the exit of a chain
  # whose empty selection also exits 1. The shared journal is left out: another hand's door write dirties it.
  local left rc=0
  left=$(cd $C && python3 $C/cairn/devices/cc/scripts/house_paths.py $ID $CC ${ALSO:-} | grep -vx '\.artifact-journal\.jsonl')
  if [ -n "$left" ]; then echo "NOT COMMITTED: $(echo $left | cut -c1-300)"; rc=1; fi
  # The pull runs under the door lock: an autostash cannot interleave with a door write (0f8aefbba1d0).
  sync_repo $C || rc=1
  commons_clean || rc=1
  return $rc
}
commit_all "hollow sealed, verdict" || exit 5
if [ $VOIDED -ne 0 ]; then
  echo "--- HOLLOW VOIDED by the commit: retake 'bin/cairn test --hollow <id> --seal' for each ticket named, then re-run the verdict and close"; exit 2
fi
# a proof clearance would refuse for hollow_evidence_absent or hollow_nothing_measured stops the close here
cd $C && python3 $C/cairn/devices/cc/scripts/hollow_ready.py $ID $CC proved || exit 6
# The commit is named for what the gate did, never for what was asked: a commit saying "PROVED"
# over a refused crossing is a false record (2026-11-09).
cd $C && OUT=$(python3 $X cross $ID 2>&1); RC=$?; echo "$OUT" | tail -2
if [ $RC -eq 3 ]; then
  commit_all "clearance unanswered" || exit 5; echo "--- CLEARANCE UNANSWERED: the gate may still cross it; read the cursor with: cairn codemother show artifact $ID"; exit 3
fi
if [ $RC -ne 0 ] || ! echo "$OUT" | grep -q -- '-> \[PROVED\]'; then
  echo "$OUT" | grep -E '^\s*\[|refused|Red|Error' | cut -c1-700 | head -20
  # The subject names the crossing the gate answered, read from sail.py's own words (60ca4c6a9b50).
  if [ $RC -eq 0 ]; then
    T=$(echo "$OUT" | grep -o '\[[A-Z]\+' | tail -1 | tr -d '[')
    commit_all "${T:-a phase} crossed at clearance, not yet PROVED" || exit 5; echo "--- CROSSED TO ${T:-a phase}, NOT YET PROVED: close again to climb"; exit 4
  fi
  T=$(echo "$OUT" | grep -o "refused $ID at [A-Z]\+" | tail -1 | awk '{print $NF}')
  if [ "$T" = PROVED ]; then commit_all "PROVED refused at clearance" || exit 5; else commit_all "${T:-the crossing} refused at clearance" || exit 5; fi
  echo "--- ${T:-CROSSING} REFUSED"; exit 1
fi
# A ticket that fixed the world re-runs the reds its plan names (a52f0742edda), and the seals that run
# wrote ride the PROVED commit (c8b95b8c8dae). Measured 2026-12-17: serve_returns read red ~5h after
# d575633a4bc3 fixed what it named, because only a hand re-ran it. A red that stays red is still a
# verdict: its seal is committed too. The crossing already stands, so the reseal never fails the close.
RESEALED=$(cd $C && bin/cairn test --reseal --named-by $ID --quiet 2>&1)
echo "$RESEALED" | grep -E '^reseal:|^  (RESEAL|RED|TIMEOUT) ' | cut -c1-300
ALSO=$(echo "$RESEALED" | awk '$1=="RESEAL" || $1=="RED" {print $2}' | tr '\n' ' ')
cd $C && bin/cairn cleanup 2>&1 | tail -1
commit_all "PROVED — $NOTE" || exit 5
echo "--- status"; (cd $C && git status --short); (cd $CC && git status --short | head -5)
