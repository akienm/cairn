---
name: sail
description: Run the build under the charted course — the voyage a request earns. Starts by firing /chart, then builds inside what that chain settled; the build's own tool calls are the evidence that goes back to the chain.
---

# /sail — run the build under the charted course

You are firing the **build stage**: the voyage a request earns. /sail charts it
and then spends the model inside what that chain settled, under the discipline
that has until now lived in habit (the skill-door fact: discipline in habit
varies; a skill-step fires).

The charter lives beside this file in `intention+why.json`.

ARGUMENTS: the request being built. When the argument is a ticket id (hex),
load the ticket first (step 0a below) — the ticket's fields are the request.

## 0a. Load the ticket — through the one door

When ARGUMENTS carries a ticket id (hex), **run this first, before charting**:

```bash
cairn codemother show artifact <id>
```

This asks CodeMother, who answers every command about the code, for the ticket
(her show verb hands it to the operator_inbox tool's deep view). Do not search for the ticket file with grep/find; the command
resolves it. The output is the briefing the chart and the build work from.

Then sweep the tree: run `PYTHONPATH=$HOME/dev/src/cairn python3 -m skills.sail.sweep <id>`
before charting. It stashes any uncommitted change in cairn or CairnCommons and raises
one trouble (`orphaned-changes-at-sail`) naming the paths, the stash shas and the
suspects; it prints `clean` when there is nothing to stash.

Then, **if the plan is not yet outcomes** (it carries `decisions`, or an outcome with no
claim — `plan.awaiting(ticket)` non-empty), judge it before charting (ticket 4d8a2c6e91f7,
Q#100). Each line is an outcome (give it a claim; clause n stays outcome n) or a constraint (a
how — Akien's stays verbatim); a line that conflicts with the plan as it now reads either moves
to the log or is named. Write the packet to your scratchpad and fire:

```bash
PYTHONPATH=$HOME/dev/src/cairn python3 -m skills.sail.judge_plan <id> <scratchpad>/judge.json
```

`{"<n>": {"claim": "..."} | {"constraint": true}, ..., "conflicts": [{"n", "disposition":
"log"|"named", "why"}]}`. A packet that leaves a line unjudged, or whose result the cast door's
shape check refuses, writes nothing and names every lack; fix it and fire again. Then read the
plan once more as a whole: every step should read as current, and each named conflict is yours
to resolve before the chart.

## 0. Chart it — /sail RUNS /chart; it no longer requires one

**Fire `/chart <request>` now, as this skill's first act**, and work its seven
stages to their berths before reading step 1. Akien, 2026-08-14: *"slash sail
should just start with slash chart."* The preamble stopped being a thing the
caller must remember to have done and became step 0 of the build. A standalone
/chart is still a real firing — charting without building is a legitimate act —
but /sail never again refuses for want of one, because it makes its own.

**ONE CHART RUN PER VOYAGE.** The earlier design had a second, mid-build run, and
the condition on it was never "a correction appeared" — it was **how much had
changed for that component since the first chart was taken**. Dropped 2026-08-14
as too complicated, by the person who wanted it: *"this is too complicated, so
we'll simplify to run at the start of sail only. the thing i wanted to accomplish
by having two can be dealt with later. it's the least important part."* Feedback
still fires mid-build (step 9); a second **chart chain** does not.

## 0b. The chain is the input — and the refusal is still PHYSICS

Template-fill from the LAST berthed stage for this request — found by COMMAND,
never by eyeballing the packets directory (ticket berths-carry-request-identity):

```bash
PYTHONPATH=$HOME/dev/src/cairn python3 -m skills.chart.live chain <ticket-id>
```

prints the standing chain (per stage, the latest berth claiming the ticket); the
deepest non-None entry is your input, deepest link first: validate →
hypothesize → triage → decompose → survey → constrain → orient. An all-None
chain **after step 0** means the chart did not berth — a red to dispose, never a
licence to build from the conversation. And the identity is physics all
three ways (tickets berths-carry-request-identity + the-claim-rides-every-link):
every chart door refuses a packet whose ref'd berth claims a DIFFERENT ticket
(a stale berth from another request reds instead of sailing), and refuses a
CLAIMLESS packet whose ref'd berth claims (on a claimed chain the claim rides
every link — it may enter mid-chain, never silently vanish; Akien's ruling:
no warns, refuse and send back). This is no longer only prose: since 2026-07-29 (ticket
buildme-rides-the-chart) the emit chokepoint REFUSES a cast ticket's BUILDME
crossing unless a berthed validate packet claims the ticket — building from
the conversation is a build error the door itself throws (`EntryGateRed`).

Also required, and required **before step 0 rather than before this one**: a
**cast ticket** (`CairnCommons/tickets/<id>.json`). Casting is /sorted's job, not
this skill's — and the order is taught by physics: the chart doors refuse a claim
on an unfiled ticket, so **/sorted casts BEFORE /chart claims**, and the chart's
packets carry `"ticket": "<id>"` so the entry gate can find them. Swallowing
/chart did not swallow /sorted: the sequence is still **/sorted → /sail**, and
/sail's own first act is the chart.

## 0c. Rehearsal — retired until a learner reads the records (since 2026-11-02)

**Do not rehearse by default.** The BUILDME entry lane `the_ticket_was_rehearsed`
is retired until a learner reads the records (ticket a0b0231dde70, outline 17.6,
Akien 2026-11-02). A rehearsal exists to make training data, so that graph trees
can judge "buildable as written" without an LLM call. No such learner was built.
Nothing read the 1,721 records except that lane, and the passes cost more tokens
than building the ticket and recording where the build got stuck. The machine,
its sieve (`build_inspector.buildme_rides_the_rehearsal`) and its records stay
in place as the learner's first corpus. When the learner is built, the lane
comes back with it.

A rehearsal can still be run by hand, `cairn rehearse <ticket-id>`. Haiku reads
the ticket three times cold, and the reads are diffed into **gaps**. A gap is
disposed one of two ways:

- decidable from the ticket's own decisions → write the decision line:
  `cairn rehearse <ticket-id> --decide "<step>" "<the one-line decision>" --by "<who>"`
- a choice CC can answer is not a question; it is a hypothesis (outline 0.6.1): the
  ticket carries CC's answer as its hypothesis, and its WATCHME feeds it back;
- a spec choice only Akien can settle → a `[Q#n]` line at the outline line it bears
  on, numbered by `cairn outlinecheck --next-qnum` (outline 0.6; 0.6.2: questions
  live in the outline and nowhere else).

A door that still opens an inbox question (`cairn outlinecheck`, and the BUILDME
lane `the_ticket_has_every_answer_it_needs` that holds the crossing on it) is
answered with `cairn question answer <id> "<words>" --spawned none --measured <path>`, because the
door requires it. Name that as a red against a deprecated mechanism (outline 0.6.2: the questions/
inbox and `cairn question` are deprecated for now), not as the route; never open one.

Where the build itself gets stuck, record it in the reflection packet (step 3b).
That record is where "what did the ticket leave unsaid" is measured now.

## 1. Journal BUILDME

Every crossing rides the emit chokepoint (`cairn.tools.base.transitions.emit`) at the
component's own address, carrying the ticket — the ticket on the crossing is
what the entry gate reads, so an unnamed ticket is an ungated (and unclaimed)
build. The record of truth moves before the code does.

**This crossing is also what puts the ticket `:in-process` — and you do nothing
to make that happen.** Since 2026-09-08 (ruling
`2026-09-08-a-fleet-of-one-reshapes-the-pickup-phase`) `in-process` is the one
pickup phase that is **DERIVED, never written**: it is runtime state, and the
ticket file is git-tracked and shared, so a committed `:in-process` would claim a
hand that is gone the moment the session ends. So the phase is not on the string.
A ticket-carrying crossing stamps a record in instance-space
(`~/.cairn/devices/cairn/0/machines/sail/sail.json`, never git) naming the session
pid and that pid's `/proc` start time, and anyone who asks reads the phase back
statelessly — LIVE only while that exact process is (`sail_record.derived_phase`).
The stamp rides `emit` itself (`transitions.py:_stamp_sail`) rather than a door a
builder must remember, because the door built for exactly this in August 2026 took
thirteen records in four days and then had no caller at all. **Do not hand-write
`:in-process` onto a cursor — the write door refuses it**, and a session that dies
takes its claim with it, which is the property a stored phase could never have.

The crossing returns the new workflow string; the ticket's `workflow_and_state`
is written back **through the artifact door** (ticket `30531f6e1c5d`, 2026-09-13):
`cairn.tools.artifact.artifact.write(<ticket path>, <json>, verb="cast", why=...)`
or `transitions.set_phase` (whose `_write_ticket` rides the same door). A
`write_text` at the ticket path is refused at PreToolUse and at commit; the
journal entry names the cursor's mover by cgroup class — the evidence 481221f45884
never had.

## 2. Build inside the berths

- **constrain's bounds are hard edges** — `out` is out; wanting something out
  is a `[Q#n]` line for Akien at the outline line it bears on, never a silent widening.
- **survey's holdings are what you COMPOSE** — a holding rebuilt in parallel is
  the stone-1 failure with the survey sitting right there.
- **survey's absences are what you may BUILD** — each was measured absent;
  build minimal, grow against need.
- **The ticket names its model** — `transitions.ticket_model(ticket)` (opus when
  absent). When it differs from the builder's own model, spawn an Agent on that
  model for the build rather than building it yourself (ticket 2cee2c5e8478).
- **If the prebuild packet is thin — fire `/moreabout`** with `--context build`
  to expand what you need before proceeding. The invocation itself is the
  training signal: it records that the prebuild was not adequate, so the
  chart learns to carry more next time.
- Packets claiming this ticket will judge the promotion — build as if the
  inspector is watching, because it is.

## 3. Prove — twice

Proofs beside the code (`proofs/`), teeth a hollow build could not pass.
**Run twice; never trust the first green.** A proof over live data asserts
invariants, never snapshots.
**A proof binds what its build ADDED at call time, never at import** — a
module-level `from <added> import x` crashes before the first tooth when the hollow
reading takes the subject away, so PROVEME reds it by line
(`proof_binds_its_subject_at_call_time`, in proof_coverage) before hollow spends its
budget to say UNRAN; move the import inside the tooth or inside `main()`.

## 3b. Reflect on the packet — before PROVEME (ticket 68f563403c8f)

The build is proven and still in hand; after /compact it is gone. Look BACK at the
prebuild packet — the chart chain, the ticket, the intention — and answer three
questions. This is about the packet, never about the build: a finding that would
change this build's code is a second build and goes to a new ticket.

1. **Was the packet at par** with what the build needed? `at_par: true` or `false`,
   said out loud. *"No feedback, the packet was fine"* is `true` with no findings —
   a complete, POSITIVE answer (the at-par data point codemother needs to know what
   is working), not a skip. Silence is refused, because silence is what a step that
   never fired looks like.
2. **Name the artifact and field** for anything worth saying: `{artifact: chart|
   ticket|intention, field: <e.g. survey.holdings, ticket.how>, kind: praise|flag,
   text}` — praise is as welcome as a flag; a flag also says `would_change`.
3. **What did the packet cost you** — extra tool calls, minutes, re-reads
   (`cost_estimate`), and the `stratum` (`code|tree`) the lesson belongs to.

Write the packet (`skills/sail/reflection.py` carries the shape as `SHAPE`) and fire:

```bash
PYTHONPATH=$HOME/dev/src/cairn python3 -m skills.sail.reflection <scratchpad>/reflection.json
```

The door refuses a hollow packet naming every lack and sends nothing; a passing one
rides the bus to **codemother** (verb `feedback`, one record in her held charter
backpack), never back to CC — self-review accumulating in the reviewer is the ceiling
this step is built past.

## 4. Journal PROVEME, then seal

Cross PROVEME through the chokepoint (the build gate fires there — a red is a
finding to dispose, not to argue with), then seal with `bin/cairn test --seal
<proof>` — the tester's door, which persists the validation beside the code
itself.

## 5. Live fire

If the component has a live face, fire it for real once — the proof pins the
contract, the live fire catches what the fixture world was too clean to show
(the pattern holds: first live fires keep catching their builders).

## 6. Answer the chart — BEFORE the PROVED crossing (physics since 2026-07-29)

Run the claiming validate berth's **criteria by their instruments**, then write
the **verdict artifact** through `cairn.devices.codemother.machines.verdict.verdict.write_verdict`: every
criterion a run verdict (claim verbatim, instrument, outcome, evidence — a
verdict without both instrument and evidence is narration and the door refuses
it), every hypothesis in the chain dispositioned `confirmed`|`killed` with the
deciding observation. A **failed** criterion is a kick-back, not a crossing.
Then deposit it (`python3 -m skills.chart.live learn <verdict-berth>`) — the
kills become the hypothesize tree's memory of what killed which.

Skipping this is a build error the door itself throws (ticket
proved-answers-the-chart): the emit chokepoint REFUSES a claimed ticket's
forward crossing into PROVED without a complete, passing verdict artifact
(`ExitGateRed`) — the mirror of step 0's entry gate, done verified by
instrument at the close.

## 7. Cross `WATCHME` — emit the probe (only if the ticket carries one)

`WATCHME(<object>)` is a **free summons** (`code-seam@v2`, 2026-07-30): zero or
more times, any position, and it is in the string only if the ticket's author put
it there. **Optional to carry, mandatory to satisfy once carried** — it is not in
`skippable_summons`, so the chokepoint's forward walk cannot step over it.

- **No `WATCHME` in the string → there is nothing to do here.** The obligation was
  discharged at `/sorted`, where the ticket recorded either a watch or
  `"none, because X"`. Silence there is the failure, not here.
- **A `WATCHME` in the string →** the probe must be **armed before the crossing**:
  a module at the berth the ticket's spec names, declaring a module-level `PROBE`
  (a frozen `cairn.tools.base.probe.Probe`) that carries both a `carry` and an `enough`.
  A probe berths **with what it watches**, not with the ticket it was compiled
  from. Then cross — the emission gate reads the crossing's ticket, finds the spec
  for that object, and refuses an unarmed one (`WatchmeEmissionRed`).

**The probe carries no authority.** It deposits and pokes; the back-edge that
re-opens a node whose intention did not work is the **owner's** act (Law 6).

## 8. Journal PROVED and settle the records

- Cross PROVED with a note worth reading in a year — the exit gate reads the
  crossing's ticket and journals its verdict on the record.
- Ticket cursor → `[PROVED]` with the story-bearing distinctions.
- Only if a rehearsal ran over this ticket (0c):
  `cairn rehearse <ticket-id> --proved <proof paths...>` — writes the
  **divergence** (steps the rehearsal foresaw that no tooth proves; teeth no
  step foresaw) onto the clean record. It is the WATCHME probe's raw material
  (`the_rehearsal_predicts_the_build`): ten PROVED tickets with eight empty
  divergences is the rehearsal earning its keep.
- Charter delta ONLY if the design shifted — and any charter write pokes
  `cairn/tools/intentions_model_compiler/recompile_gate.sh` in the same act.
- **The `in-process` claim clears itself here, automatically.** PROVED is a
  terminal, and a crossing INTO a terminal drops the sail record
  (`transitions.py:_stamp_sail` → `sail_record.clear_sail`), so the ticket stops
  reading `:in-process` the instant the voyage ends. This is Akien's *"in process
  should be AUTOMATICALLY cleared in post build part of the sail skill"*
  (2026-09-08), satisfied by physics rather than by a step: there is nothing here
  for you to run, and nothing to forget. Clearing never gates — if instance-space
  is unreachable the crossing still stands (Law 7: the crossing is the record of
  truth; the derived phase is a convenience).

## 9. Deposit the learnings

`python3 -m skills.chart.live learn <berth>` for each berth of this voyage (the
trees are the durable memory; skipping starves them). A correction surfaced
mid-build rides orient's brick loop (deposit → counsel → propose), never a
quiet local fix.

**AND THE TOOL CALLS ARE EVIDENCE ABOUT THE CHART, NOT ONLY ABOUT THE BUILD.**
Akien, 2026-08-14: /sail *"runs in sail, gets feedback about tool calls that
happen inside the build. and we add that feedback into our mechanisms."* This is
the segment's **-2- edge** with the build as the machine: the chain said where
the work lives, what the bounds are, and what already exists — and the tool calls
are the only place those claims meet the world. A file opened that survey never
listed, a path written outside constrain's bounds, a holding rebuilt that survey
had already found: each is a **finding about the chart leg that authored the
claim**, not a lapse of the builder's attention. So name them, here, with the
claim they falsify and the call that falsified it.

**AND THE FIRST MEASUREMENT IS THE COUNT, NOT THE CATALOGUE** (ruling
2026-08-14-the-preamble-compiles-to-learn-not-to-be-cheap). Akien: *"you can
score the quality of the information downward just by doing more tool calls
before the build is done. the system learns from you."* **How many tool calls
this voyage needed between the packet and done IS the packet's score**, read
downward — a good packet is one you barely had to go looking behind. That number
needs no judgement about what counts as a contradiction, which is why it comes
first; the named falsifications above are the second layer, because a score says
the packet was thin and never says which field was.

TODAY BOTH ARE A HAND'S ACT, and the charter says so rather than pretending
otherwise: nothing counts the calls, nothing observes them, and nothing delivers
the finding (the route is declared at `skills/sail/intention+why.json`, the
observer is ticket `the-builds-tool-calls-are-evidence-about-the-chart`). Note
the count and write the named ones into the deposit — that is what a hand can do
without any of it.

**This step is BOOKKEEPING THE CLOSE DOES — it is not a summons, and it never
was.** Until 2026-07-30 the workflow carried a mandatory, ungated `LEARNME` that
this deposit was doing duty for, which is precisely how that crossing came to be
filled with close-bookkeeping instead of efficacy data. Depositing this voyage's
berths tells the trees what was *decided*; it says nothing about whether the
intention *worked*. That question is step 7's, and it is answered later, by a
probe, against the ticket's own falsifier.

## 10. Clean up, commit and push

Run `cairn cleanup` first — it folds what the voyage threw off (the trouble lane's
emissions, today; more steps as they are needed) so the inbox reads the world and not a
backlog. Nothing hosts that fold on a beat (Akien, 2026-09-15: *"build a 'clean up
script' now that does this, and is available to simply be called after something's
done"*), so the end of a sail is where a hand calls it.

Committed is part of done. Commit autonomously, push at smells-like-done, then
verify with the instrument (`python3 -m cairn.tools.orient.orient git`), never from
the narration.

## 11. Close the boundary — /saveslate, then /compact

Fire **/saveslate** (the in-commons continuity record — at_sea, next_direction,
open_threads). Then tell Akien the boundary is **compact-safe** and invite
`/compact`: everything durable is now on disk (berths, ticket, history, seals,
slate, git), so the context is scaffolding. /compact is a client command — you
cannot fire it; making the boundary loud is the step.

## Stay honest

- "Done" is verified in the world (ls, git plumbing, re-run proofs) — never a
  proxy metric, never the narration.
- Report reds with their output; a skipped step is reported as skipped.
- The cheapest path is not the default — get it really right, then move on.

## After everything else

/compact
