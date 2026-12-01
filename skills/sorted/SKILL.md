---
name: sorted
description: The resolution pivot — assert the points are wrapped, run the inward completeness check, cast the node THROUGH THE DOOR (typed, gates bound, watch answered — a packet a gate refuses incomplete), spawn children and/or escalate, then resolve. Casting lives here; there is no separate /ticket.
---

# /sorted — the resolution pivot

You are firing the **sorted nexus**: the moment a piece of thinking stops being
open and gets resolved into structure. This is where a node is **cast** — typed and
bound to the gates its type requires. There is no separate `/ticket`; casting is a
step *inside* `/sorted`. Filing to the commons is a *consequence* of resolving, not
the meaning of it.

**The cast rides a door** (since 2026-08-03, ticket `sorted-becomes-a-learning-block`
— tenant #2 of the skill_block seam): the completeness answers, the class, the bound
gates and the watch are a PACKET, fired through a gate that refuses an incomplete one
with every lack named in one pass. A refused or berthed packet survives on disk, so a
cast interrupted mid-thought is a file to resume, not a conversation to re-derive.

The charter lives beside this file in `intention+why.json` — its `input_contract`
is the packet's live field list (`python3 -m cairn.machines.skill_block contract sorted`).

## The sequence

### 0. Load the ticket — through the one door

When ARGUMENTS carries a ticket id (hex), **run this first, before reasoning**:

```bash
cairn codemother show artifact <id>
```

This asks CodeMother, who answers every command about the code, for the ticket
(her show verb hands it to the operator_inbox tool's deep view). Do not search for the ticket file with grep/find; the command
resolves it. The output is the briefing the rest of the sequence works from.

### 1. Assert — "all points wrapped"
You (or the human) claim the design/conclusion is complete. This is a claim, and a
claim gets checked — by the door, as fields, not as a feeling.

### 2. Inward completeness check (the challenge GATE)
Answer the coverage questions — this is the *at-the-claim* check, distinct from the
`/challenge` skill's *before-the-claim* pass. Each answer is a packet field, IN
SUBSTANCE (a one-word pass is the hollow check the door refuses):
- **assumption_check** — any unstated assumption still load-bearing?
- **missing_check** — any point asserted-wrapped that actually isn't?
- **falsifier_check** — the stated falsifier and horizon. (No falsifier → not
  ready to cast.)
- **collision_check** — collides with an existing intention/Law/decision — *really*
  (why of each side, exclusive-and-terminal), or a distinction to record?
- **builder_check** — putting on the hat of Boris Cherny, what questions will a
  Haiku-level builder need answered which aren't? The existing checks are
  self-referential (same mind writes and judges); this forces a perspective shift
  to the cheapest possible builder, who cannot infer what the caster left implicit.
  Answer with the questions a builder would need, or the explicit finding that the
  ticket already carries everything. Cocoon principle: inference cost paid here in
  the cast, not at build time where it's expensive.

**Red on any of these → the firing exits `routed_out`, `disposition:
"not-ready"`.** Casting an incomplete node is the defect this gate exists to
stop — and the kill gets fired too: a red that lives only in conversation teaches
nobody.

### 3. Assemble the cast — the packet's remaining fields
- **node_class** — name it (`skill`, `concept-piece`, `code-seam`, …). The class is
  a charter in `CairnCommons/node_classes/`; the door refuses one that does not
  resolve — an absent class needed is a demand to write it FIRST.
- **workflow** — **render it, never hand-write it.** Build the workflow string
  through `cairn.tools.base.transitions.render()` by constructing a `Workflow` from
  the node class definition's registered path and calling `render(wf, 'TICKETME')`.
  For nodes carrying a `WATCHME(<object>)`, place the object in the Workflow's
  `objects` tuple at the corresponding position. The cursor position is the leaf
  fork — express it as `render()`'s target, never by deleting a skippable summons
  from the path. Example:

      ```python
      from cairn.tools.base.transitions import Workflow, render, load_class_def
      cd = load_class_def(node_class)
      ver = cd["workflow_versions"]["v2"]  # or whichever version
      path = tuple(ver["path"])
      objects = tuple(None for _ in path)  # add WATCHME objects where needed
      wf = Workflow(node_class=node_class, version="v2", path=path, cursor=0, objects=objects)
      workflow_str = render(wf, "TICKETME")
      ```

  The door validates the result through `parse_workflow` and `_conform` — a
  render()-produced string passes by construction, so a drifted string costs one
  fix here instead of a dead voyage at its first crossing.
- **gates_bound** — the class's gate-set transcribed onto this node. Invariant for
  every class: it gets **proved** and it **feeds back to origin on failure** (Laws
  3 + 8). Variable per class: which gate, which check-type.
- **watchme** — **BY DEFAULT, CAST ONE.** How will we know this intention actually
  *worked*? Either the full spec the emission gate reads (matching the
  `WATCHME(<object>)` in the workflow string — the door fires the gate's own
  `watchme_spec_error`, so passing the door is passing the gate):

      "watchme": {"object": "<the same object named in the string>",
                  "trigger":  "when does it fire",
                  "enough":   "when has it learned enough to stop",
                  "carrier":  "what rides back (default: a verdict artifact
                               against THIS ticket's falsifier)",
                  "nexus":    "which tree/target it teaches",
                  "consumer": "who reads it",
                  "probe":    "<berth path — where the probe module will live;
                               the gate resolves ARMED from this path>"}

  or `"none, because <X>"` — and the reason must carry a **resolvable referent**
  (a path on disk, a cast ticket id, a roster command): a plausible sentence
  pointing at nothing checkable is the hollow pass the door was built against.
  UNSPECIFIABLE is a RED (route back — the falsifier is unwritable); specifiable
  but-not-yet **drops a ticket and cites it in the reason**. The probe berths
  **with what it watches**, and carries **no authority** (Law 6).
- **task_or_ticket** — carry through from /intent: `"ticket"` or `"task"`. This
  determines the disposition at resolve: a TICKET's voyage freezes beside the code
  as provenance (the fabric changed, Law 5); a TASK's voyage depots-and-forgets
  (it defined no component, so there is nothing to be provenance OF). One flag,
  two dispositions, no judgment at resolve time.
- **children** — the deconstruction, if any (`/sorted` fires again per child;
  children prove before parents), or `"none, because <X>"`.
- **questions** — **the spec choices this cast could not settle** (Akien,
  2026-09-14, ticket `9adc6fddf185`: *"slash sorted should lead to questions, and
  if i can't answer then right then ... they become open questions in the inbox.
  and yes, the answer to the question is the decision"*). A choice that only his
  head can settle is NOT an assumption to carry in `assumption_check` — it is a
  question, opened FIRST, through its door, bound to the ticket:

      cairn question open --ticket <ticket-id> "<the question?>" --why "<what the build cannot settle without it>"

  The field is the list of ids that printed (`open-<12hex>`), or `"none, because
  <X>"` with a resolvable referent. The door refuses an id that does not resolve
  under `CairnCommons/questions/`. He answers in chat (record it verbatim with
  `cairn question answer <id> "<his words>" --spawned none`) or from his own
  shell; an answer that bears more questions opens them with `--spawned "<q?>"`
  (repeatable — `--spawned` is required, so "spawned nothing" is a recorded
  claim, not a default), and the loop goes around until every one is answered.
  The link has two ends: the door writes the id onto the ticket's `questions`
  in the same act, and the inspector's `question_links_agree` sieve reds the
  two ends disagreeing. Physics, not policy: the BUILDME entry
  gate's lane `the_ticket_has_every_answer_it_needs` holds the crossing while any
  question on the ticket stands open. **Rulings are retired** — the ruling intake's
  code is deleted (ticket 640a7a48e1c5); a decision is a question, and its answer is the decision.
- **exit / disposition** — `routed_forward` + `"cast"`; or `routed_out` +
  `"not-ready"` / `"escalated:<rung>"`. The escalation ladder, cheapest
  first: back up and re-question · `/advisor` · a bounded subagent · review the
  field · **open a question for Akien** (`cairn question open`, above — the cast
  can still go forward with the question standing; BUILDME waits for the answer).
  Stuck → escalate, don't confabulate (CP1).
- **bullets** — what this firing learned that Akien should see, `{text, stratum}`,
  stratum `code|tree`. Forced at BOTH exits.

### 4. FIRE THE DOOR — the firing is the cast, not a note about it

Write the packet to your scratchpad and fire:

```bash
PYTHONPATH=$HOME/dev/src/cairn python3 skills/sorted/door.py <scratchpad>/sorted_packet.json
```

A refusal names **every** lack — flat and semantic — in one pass; fix the packet
and fire again (the door re-judges the whole packet, so one fix cannot earn a new
first-pass refusal for something already named). The refusal is traced: it is the
denominator the `sorted-door-refusals` watch reads, data rather than a mistake to
hide. **The firing prints a berth path — carry it.**

### 5. Resolve
Survivors **file to CairnCommons** — the cast node to `tickets/`; the questions
the packet carries are already in the corpus (`questions/open-<id>.json`, bound
to the ticket by their `ticket` field — they surface in his inbox on his next
`akienupdate`). Filing is the consequence of resolving, not a separate act. **The ticket carries the berth**: put the printed path in the
ticket's `"sorted_berth"` field — the emit chokepoint's BUILDME entry gate demands
it (`buildme_rides_the_sorted`), alongside the chart claim and `intent_berth`. A
cast that predates the door, or genuinely cannot fire it, records
`"sorted_berth": "none, because <X>"` with a resolvable referent — silence reds at
the crossing.

**Rebind the questions raised before the id existed.** A question opened at
`/intent` could only name the intent berth path as its ticket. Once the ticket
file is filed with its `intent_berth`, run `cairn question rebind <id>`: every
question bound to that berth path is rewritten to the ticket id and the id lands
on the ticket's `questions` in the same act (ticket bc7b64626405). The BUILDME
lane already counts berth-bound questions, so an unrebound question still holds
the crossing — the rebind is what makes the ticket show it.

**The filing itself rides the casting door** (since 2026-09-18, ticket
`23089d52d805`; the artifact door beneath it since 2026-09-13, ticket `30531f6e1c5d`).
A ticket is a record of truth and it ENTERS the store through exactly one judge,
`cairn.tools.base.transitions.cast_ticket`. Assemble the fields as JSON in your
scratchpad — the caster mints the id (twelve lowercase hex, `openssl rand -hex 6`) and
carries every required field: `id`, `title`, `date`, `owner`, `owning_intention`,
`intention`, `why`, `traces_to`, `how`, `outcomes`, `node_class`,
`workflow_and_state`, `watchme`, `sorted_berth`, `intent_berth`, `bounds`, `measured`
(`questions`, `chart_claim` and the rest ride along as extras) — then fire:

    cairn cast <scratchpad>/ticket_fields.json --actor cc

**The plan is JSON data, not prose** (ticket `e4f02a1ceef5`; Akien 2026-11-05: *"should
be json"*), and **the plan is outcomes** (outline 9.3.5.1.2.1, ticket `d415ab2bcf29`): the door
refuses a doc carrying `decisions`, or one with no `outcomes`, by name. It reads these shapes
from the store charter's `plan_shapes` and refuses each one it cannot read, by name:

- **outcomes**: `[{"n": 1, "claim": "...", "writes_to": [...], "reads": [...], "after": []}, ...]`,
  numbered 1..k, at most 7 (more is a split). Each `n` is the key the proof's `PROVES` declares
  for that outcome, one tooth per outcome. `writes_to` and `reads` are lists of repo-relative
  paths (empty lists are allowed); every `reads` path must resolve to a file. `after` names the
  outcomes this one waits on. No `falsifier` and no `decisions` beside it.
- **constraints**: a list of strings, the hows the build must keep (optional).
- **bounds**: `{"in": [...], "out": [...]}`. `in` holds every outcome's `writes_to`, the
  proof included; the door refuses a write outside it. `in` may hold more (a tester red
  ticket names its red proof before the fix's writes are known).
- **measured**: `[{"when": "YYYY-MM-DD", "saw": "...", "how": "..."}]`, the measurement the
  `why` rests on.

One shaped ticket, admitted as written by the door (its proof,
`skills/sorted/proofs/test_sorted_instructs_the_shaped_plan.py`, casts it into a scratch
commons, so this example tracks the door). Swap the id and the two berths for your own:

<!-- the shaped example (ticket 02a4ddc2d12a) -->
```json
{
  "id": "<twelve lowercase hex>",
  "title": "the cast door names a blank owner",
  "date": "2026-11-05",
  "owner": "CC",
  "owning_intention": "cairn/tools/base/intention+why.json",
  "intention": "cast_ticket refuses a ticket whose owner is blank, naming the owner.",
  "why": "Measured 2026-11-05: a blank owner cast without a lack named.",
  "traces_to": "Law 6 — everything has exactly one owner.",
  "how": "Add owner to the required set in cast_ticket; red-first proof casts a doc with owner blank.",
  "outcomes": [
    {"n": 1, "claim": "a doc with owner blank is refused, the lack naming owner, and nothing lands",
     "writes_to": ["cairn/tools/base/transitions.py",
                   "cairn/tools/base/proofs/test_the_cast_names_a_blank_owner.py"],
     "reads": ["cairn/tools/base/transitions.py"], "after": []},
    {"n": 2, "claim": "the same doc with owner set casts",
     "writes_to": ["cairn/tools/base/proofs/test_the_cast_names_a_blank_owner.py"],
     "reads": [], "after": [1]}],
  "constraints": ["owner joins the required set in cast_ticket; the proof casts into a scratch commons"],
  "bounds": {"in": ["cairn/tools/base/transitions.py",
                    "cairn/tools/base/proofs/test_the_cast_names_a_blank_owner.py"],
             "out": ["every other component"]},
  "measured": [{"when": "2026-11-05", "saw": "a blank owner cast with no lack named",
                "how": "cairn cast over a scratch doc with owner \"\""}],
  "node_class": "code-seam",
  "workflow_and_state": "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED",
  "watchme": "none, because its proof cairn/tools/base/proofs/test_the_cast_names_a_blank_owner.py is the whole of its correctness",
  "sorted_berth": "<the path /sorted's door printed>",
  "intent_berth": "<the path /intent's door printed>"
}
```

The door refuses with **every** lack named in one pass and writes nothing: a blank
required field, an id the store already holds, a `workflow_and_state` that
`parse_workflow` rejects, a `sorted_berth` that is not this cast's firing (its
`answers.workflow` and `answers.node_class` must match the doc), an `intent_berth`
that is neither a file nor a `none, because <X>` with a resolvable referent. On pass it
prints the path it wrote (`CairnCommons/tickets/<id>-<slug>.json`, the slug derived
from the title) and stamps `cast` with today's date.

**Check it against the outline** (ticket c66b25d122e6; outline 10.3.5.1). Right after `cairn cast` prints the path, run `cairn outlinecheck <id>`. The cheapest reader reads the ticket beside the outline, `cairn/devices/cairn/requirements/*.md`, as it stands; each outline line the ticket contradicts, and each open `[Q#n]` in a section it touches, opens a question on the ticket. The BUILDME lane `the_ticket_was_checked_against_the_outline` refuses a ticket no check has read, and `the_ticket_has_every_answer_it_needs` holds it while those questions stand.

The artifact door's journal line —
verb `cast`, `sha_before` absent, this function's own frame in the stack — IS the
who/when record of the cast; `cairn cast --sweep` reads it back, and the WATCHME
probe `the_casting_door_has_callers` counts what still arrives beside it. A
`write_text`/heredoc at a record path is refused at PreToolUse by `bin/cmd/artifactgate`
and, if it somehow lands, at commit by `cairn artifact check`. Later edits to the
ticket (measured_at_build, chart_claim, a cursor the harbor moved) ride the artifact
door — `cairn artifact write <path> --verb cast --why '<why>' --from <file>` — a cursor
moved by `clearance.clear` is written back through it in the same act. A change you
cannot route through a door is a **hand edit**: `cairn artifact hand-edit <path> --why
'<why>'` parks it for Akien and the record stays at its journaled bytes until he
approves.

**Write-through the model.** If what you filed is a *model source* — a homeless
intention in `intentions-not-beside-code/`, or a beside-code `intention+why.json` charter —
poke the compiled model's sole write-door in the **same act**, so the next
"I intend X" dup/conflict check reads a current model (Law 1):
`"$(git rev-parse --show-toplevel)"/cairn/tools/intentions_model_compiler/recompile_gate.sh`.
A cast that only files a `tickets/` entry is *not* a model source yet — it becomes
one when its charter is written beside the code, and that write pokes the door then.

### 5b. Operator reviews the ticket

The artifact is **queued for operator review** — it shows up in the session-open
banner and the operator inbox. The operator reviews it with `cairn review <id>
"words"` when ready. **Do not block waiting** — proceed to close the boundary.
The review queue replaces the old adjudication model.

### 6. Close the boundary — /saveslate, then /compact

A resolution pivot is a compaction-safe boundary by construction: the cast node,
its berth, its gates, and its filings are all on disk. Fire **/saveslate** (the
in-commons continuity record), then tell Akien the boundary is compact-safe and
invite `/compact` — the context above the pivot is scaffolding now. /compact is a
client command you cannot fire; making the boundary loud is the step.
(Ruling 2026-07-28: the same close ends /sail, the build skill.)

## Routing

- Completeness red → `routed_out` / `not-ready`, fired and berthed. The node stays
  in hand; re-question the gap or escalate.
- Can't resolve → `routed_out` / `escalated:<rung>` (not a dead end).
- Resolved → the node is cast through the door, filed with its berth, and its
  gate-set is now live; build proceeds under the bound gates, prove closes it (or
  kicks it back — a disposition, CP2).

## Stay honest

- Don't cast to feel progress. An un-wrapped node fires `routed_out`; respect the
  red — the door records it either way, which is the point.
- "Verdict and seal from the same hand" holds only for code (the tester). For a
  human-proved class the reviewers are the verdict and the notary is the seal —
  different hands. Don't collapse them. (Owed physics: none yet — a human-proved
  cast is rare; the door's `gates_bound` field is where it would land.)

## Finally, when all else done

/compact
