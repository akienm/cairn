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
# Every commit, pull and push is read, never piped away (979a63671481). Measured 2026-11-20 closing
# 380d524e6e9c: the commons pull failed ('fatal: Cannot rebase onto multiple branches.'), the push was
# refused, nothing read either status, and the close printed CROSSED and exited 4 five commits ahead.
# `cairn artifact quiet` runs its command from the cairn root (its -C picks only the lock), so every git
# here names its repo with `git -C "$d"`; and a push origin outran is pulled and pushed again, at most 3
# pushes in all (eb583e674939: measured 2026-11-23, the commons pull had been re-pulling the house).
sync_repo() {
  local d=$1 out rc ahead try
  for try in 1 2 3; do
    out=$($C/bin/cairn artifact quiet -C "$d" -- git -C "$d" pull -q --rebase --autostash 2>&1); rc=$?
    if [ $rc -ne 0 ]; then
      # a stopped rebase would leave the tree mid-rewrite under every later door write: undo it
      [ -d "$(git -C "$d" rev-parse --absolute-git-dir)/rebase-merge" ] \
         && $C/bin/cairn artifact quiet -C "$d" -- git -C "$d" rebase --abort >/dev/null 2>&1
      break
    fi
    out=$(git -C "$d" push -q 2>&1); rc=$?
    [ $rc -eq 0 ] && break
  done
  ahead=$(cd "$d" && git rev-list --count '@{u}..HEAD' 2>&1) || { rc=1; out="$ahead"; }
  if [ $rc -ne 0 ] || [ "$ahead" != 0 ]; then
    echo "NOT PUSHED: $d: $(echo "$out" | grep -v '^[[:space:]]*$' | tail -1)${ahead:+ ($ahead commit(s) not on origin)}"
    return 1
  fi
}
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
  local out; out=$(cd $C && N=$(python3 $C/cairn/devices/cc/scripts/house_paths.py $ID $CC) && [ -n "$N" ] && git add -- $N && git commit -qm "$ID: $1$TRAILER" -- $N 2>&1)
  if echo "$out" | grep -q "HOLLOW VOIDED"; then
    echo "$out" | grep -A3 "HOLLOW VOIDED"; VOIDED=1
  fi
  # A commit that did not land leaves the step's own paths dirty: read that, not the exit of a chain
  # whose empty selection also exits 1. The shared journal is left out: another hand's door write dirties it.
  local left rc=0
  left=$(cd $C && python3 $C/cairn/devices/cc/scripts/house_paths.py $ID $CC | grep -vx '\.artifact-journal\.jsonl')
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
cd $C && bin/cairn cleanup 2>&1 | tail -1
commit_all "PROVED — $NOTE" || exit 5
echo "--- status"; (cd $C && git status --short); (cd $CC && git status --short | head -5)
