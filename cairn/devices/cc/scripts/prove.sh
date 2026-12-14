#!/bin/bash
# prove.sh <id> <reflection.json> <proof> — reflection, seal, commit and push the house, cross PROVEME at
# codemother's clearance gate (it derives the proofs from their PROVES), commit, hollow --seal.
# The house commons is never committed, pulled or pushed here: codemother's commons machine is its one
# writer (outline 9.4.15, ticket 557e115bdff5), and every record a crossing writes there lands through it.
# Exit 5 = a commit did not land ("NOT COMMITTED:" names its paths), the house did not push before the
# PROVEME crossing ("NOT PUSHED:" names it; 3ec1d6eaf238), or a path in the house commons stayed
# dirty after the doors ran ("COMMONS DIRTY:" names it); it stops before the next step.
# Exit 6 = the hollow did not finish ("HOLLOW DID NOT FINISH (exit N)"): no reading yet, not red (ae531c6b49db).
# Exit 8 = the hollow ran and sealed a red reading ("HOLLOW RED"; the verb exited 1): fix the build or its
# writes_to, then retake (bcbd91dcaa7a).
# Exit 7 = the hollow is not ready ("HOLLOW NOT READY (seal)"): a proofs-only build the plan's top-level
# writes_to does not name; nothing sealed or crossed (f4d289446dba).
set -u
ID=$1; REFL=$2; P=$3; shift 3
C=~/dev/src/cairn; CC=~/dev/src/CairnCommons
X=~/dev/src/cairn/cairn/devices/cc/scripts/sail.py
TR=$'\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\nClaude-Session: '"${CLAUDE_SESSION_URL:?set CLAUDE_SESSION_URL to the session URL}"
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
  # the house stages only the seals this ticket's step wrote, never 'git add -u' (91908f3b3bb3)
  (cd $C && N=$(python3 $C/cairn/devices/cc/scripts/house_paths.py $ID $CC) && [ -n "$N" ] && git add -- $N \
     && git commit -qm "$ID: $1$TR" -- $N 2>&1 | grep -E " red |FAIL|REFUSED|HOLLOW VOIDED|will bounce on hollow" )
  # read whether the commit landed: the step's own paths left dirty mean it did not (979a63671481);
  # the shared journal is left out, since another hand's door write dirties it
  local left
  left=$(cd $C && python3 $C/cairn/devices/cc/scripts/house_paths.py $ID $CC | grep -vx '\.artifact-journal\.jsonl')
  if [ -n "$left" ]; then echo "NOT COMMITTED: $(echo $left | cut -c1-300)"; return 1; fi
  commons_clean
}
cd $C
python3 $C/cairn/devices/cc/scripts/hollow_ready.py $ID $CC seal || exit 7
echo "--- reflection"; PYTHONPATH=. python3 -m skills.sail.reflection $REFL 2>&1 | tail -1
echo "--- seal"; bin/cairn test --seal $P 2>&1 | grep -E "proof ·|HOLLOW VOIDED|will bounce on hollow"
commit_all "proof sealed" || exit 5
# the house is pushed before the crossing is asked, so origin holds the seal it names (3ec1d6eaf238)
sync_repo $C || exit 5
echo "--- PROVEME"; python3 $X cross $ID 2>&1 | tail -1
commit_all "PROVEME" || exit 5
(cd $C && git status --short); (cd $CC && git status --short | head -3)
# no wall-clock bound of its own: the hollow verb bounds each proof run (cairn/devices/tester/hollow.py)
echo "--- hollow"; bin/cairn test --hollow $ID --seal 2>&1 | tail -4
H=${PIPESTATUS[0]}
if [ "$H" -eq 1 ]; then echo "HOLLOW RED: the reading is sealed red; fix the build or its writes_to, then retake"; exit 8; fi
if [ "$H" -ne 0 ]; then echo "HOLLOW DID NOT FINISH (exit $H)"; exit 6; fi
