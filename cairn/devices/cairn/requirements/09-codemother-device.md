# 9 CODEMOTHER DEVICE (cairn/devices/codemother/)
- 9.1 PURPOSE: The mother that looks after the codebase.
- 9.2 WHY: CC papers over things and doesn't hold a boundary across a session, and
  memory doesn't stick. Akien watches for the papering; CodeMother is the
  response to it, so the watching is not his alone.
- 9.3 INTENTION:
  - 9.3.1 She is NOT a builder: Claude and aider build. She owns the care of the
    code: the inspectors, gates, processes and workflows the builders pass
    through are hers to own and, eventually, to optimize.
  - 9.3.2 Prebuild face: the chart chain, eight machines, each answering one
    question before a build begins: orient (what is asked, where does it
    live), constrain (what bounds it), survey (what already exists), decompose
    (how does it split), triage (what first, by what standard), hypothesize
    (what do we expect, how would we know we're wrong), validate (what does
    DONE mean, measured), and after the build, verdict (what done actually
    meant).
    - 9.3.2.1 Each stage moves from the model to deterministic code once a
      proof a hollow build could not pass can hold it; hypothesize stays with the
      model longest. Validate sends a local miss back to hypothesize and a
      structural one back to design. A build that finds new work spawns children
      that enter at decompose.
    - 9.3.2.2 Off the build path since 2026-12-15 (decided 12-14): no crossing asks for a chart.
      BUILDME no longer needs a berthed chain, and PROVED no longer needs a
      chart verdict. The machines stay and a ticket may still queue at them by
      hand. Akien: "so we scrap the pieces of process we currently have for
      those prebuild steps." The deterministic orient/constrain/survey floors
      are not scrapped. The replacement (a habit engine that predicts reads
      first) is a hypothesis, separate from builds. (bf742e22957d) - CC
  - 9.3.3 Watcher face: watches the code and the builders' work over time, reasons
    over it with graph trees (held by the librarian's delegation), and learns
    the failure modes. Learns from: code, chat logs, books, past projects,
    CC's failure modes.
  - 9.3.4 There is no builder device. The builder is a CC session (or aider, 13),
    and the chart stages it uses are machines inside CodeMother.
  - 9.3.5 Owns the inspectors and gates (9.4): everything in the code pipeline that
    checks. The exception is diagnostic_inspector, which is base's (17.1).
    - 9.3.5.1 Outline check: when a ticket is cast, the cheapest model reads it
      beside the outline sections it touches. A conflict, or an open
      question in those sections, becomes a [Q#n] at the outline line it
      bears on (0.6.2), and that open [Q#n] holds the ticket's build until
      it is answered. It reads the outline as it stands each time, so
      editing the outline costs nothing. WHY: a ticket that contradicts the
      outline builds something Akien did not intend, and the cheapest time
      to catch that is before the build. - CC
      - 9.3.5.1.1 A ticket's plan carries only what a door can check. A decision
        line's by (free prose on every ticket) is not checked
        and not kept: the cast door checks writes_to and reads, and by
        goes. Who authored a line is not tracked, except on a gate-pass
        certificate. WHY: tickets moved from prose to JSON so their
        contents can be checked; a field no door checks is prose. - CC
      - 9.3.5.1.2 A ticket's plan is a plan, not a list of decisions:
        constraints, outcomes and resources.
        - Outcomes, not tasks: each is a claim a proof can check. An
        outcome hides the how.
        - Constraints: the bounds, and every how Akien is attached to
        (encapsulation, the bus as the only channel).
        - Order comes only from real dependencies (you can't test the
        bus envelope shape until the bus works), and those also set
        ticket order.
        - Resources: existing machines, tools and design patterns,
        named when they need stating.
        - A plan too big splits into tickets. Early steps can reshape
        later ones, so the whole is checked for coherence at the end.
        -amm
        - 9.3.5.1.2.1 The reading:
          - A plan is three parts. Constraints: the bounds, plus every how
          Akien is attached to, carried verbatim (encapsulation, the
          bus as the only channel, ...): a how he states is a
          constraint. Then outcomes. Then resources.
          - An outcome is {n, claim, writes_to, reads, after: [n or a
          ticket id], via?}. The claim is falsifiable, one proof tooth
          per outcome. The falsifier's clauses merge into the outcomes;
          there is no separate falsifier list. Old clause n stays
          outcome n; outcomes made from decisions number after them.
          via (optional) names the tool or pattern to use, drawn from
          resources.
          - A plan's top-level writes_to is not a fourth part: it is the
          one list of every file the build may write. Each outcome's
          writes_to falls inside it, and it may name more: a red the
          tester casts names its proof and that proof's validation before
          any outcome knows the fix's writes. The ticket store's
          plan_fields declares it, and clearance reads it to admit a
          proofs-only seal (bf1cd5d79805). - akiendelllinux_cc_0
          - Order comes from after: only real dependencies, which also
          shape ticket order. Nothing invents them; list order is reading
          order only.
          - Resources: pre-existing machines, tools and design patterns,
          named when they need stating.
          - The migration is two steps. Mechanical, on every open ticket
          now: the plan moves to the new field with clause numbers kept,
          the trail moves whole to the log, by moves to the log.
          Judgement, when a ticket is next opened for build, never in
          bulk: each decision becomes an outcome or a constraint, then a
          coherence check (every step reads as current; a conflict
          moves to the log or is named).
          - CC inference: the mechanical step writes each old decision as
          an outcome numbered after the clauses, carrying its text and
          no claim; an outcome with no claim is awaiting judgement and
          holds BUILDME until the judgement step gives it a claim or
          moves it to constraints. - akienasus_cc_0
          - During the change every reader accepts both shapes. Readers
          are censused first; one sibling ticket per reader component
          (RULE 1).
          - The cast door refuses an outcome with no falsifiable claim, and
          a plan of more than about 7 outcomes, naming children; each
          refusal is recorded so the ceiling can be tuned (the 7 is CC's
          guess).
          - The change ends at the cast door: it refuses a plan with no
          outcomes, or one that carries decisions, so a ticket is born in
          the new shape and no builder runs the mechanical step by hand.
          The tester casts its reds as outcomes and the door seeds no
          decisions. The mechanical step runs once more over every open
          ticket. Measured 2026-11-30: 130 open tickets still carried
          decisions, and the door itself had seeded 83 of them (tester
          reds). - akiendelllinux_cc_orchestrator, 2026-11-30
          - The [?] markers go.
          - Tickets: aa3e9a70db47 is the migration (rehearsal);
          d421051bc1f7 is the hand-built worked example; each reader
          component has its sibling.
          - akiendelllinux_orchestrator -amm
      - 9.3.5.1.3 The check's aim is answered questions, not a repeatable read.
        It reads as wide as it can, and every conflict any read names becomes
        a question; none is dropped for failing to recur. A read that names a
        different set each run is harvest, not noise. WHY: Akien, 2026-10-27:
        "the point is not to make sure the cheap models produce the same
        output each time ... The point is to get as many questions as
        possible answered before it goes to the building process, and to
        learn in our graph trees how to do that without needing to call an
        LLM." The graph tree that learns which lines a ticket touches is
        what replaces the cheap read, not a second read. -amm
        - 9.3.5.1.3.1 A conflict on a line another ticket's question has
          already answered is put to the reader with that answer. If the
          reader judges the answer settles this ticket too, the check opens
          nothing and records the earlier answer it stands on. Otherwise,
          or when no judgement is read, the question opens as above,
          carrying the earlier id, its answer and the reader's why. The
          check answers no question. WHY: five sibling deletion tickets
          each opened a question on 1.3.7.1.1 that one measurement answered
          (b346504188e2); asked whether a settled conflict may open nothing
          (open-30a4cfae9dc9), Akien: "generally I trust you FAR MORE than
          you do. it's ok." - akienasus_cc_0
      - 9.3.5.1.4 A conflict quotes the ticket. The reader gives the ticket's
        own words, verbatim, with '...' for a stretch left out, and the check
        finds them in the ticket. A conflict no read quotes is asked once more,
        alone; if the ticket still holds no such words, it is recorded as
        misquoted and opens no question. Nothing the ticket holds is dropped:
        a paraphrase of words the ticket holds quotes them on the second ask.
        WHY: open-151a0b1e6448 held f50ed64d6cdf's build on words in no field
        of the ticket, and 213 of 233 recorded conflicts did not quote their
        ticket. CC's decision (ticket 5ff03ddabd17).
        - akienasus_cc_0
  - 9.3.6 Holds the charter tool's instance (17.6): build-quality feedback is hers.
- 9.4 MACHINES:
  - 9.4.1 harbor_master
    - 9.4.1.1 PURPOSE: Reports where every ticket stands.
    - 9.4.1.2 WHY: tickets live in several places (staged, beside code, in port), so
      one register answers "where is everything?" without asking each. [why?]
    - 9.4.1.3 INTENTION: harbor master is a reporting system and nothing more: it
      reports where everything is, and nothing else. It owns no
      gates and controls nothing. It keeps the register of every ticket:
      open, at sea, in port. Task, trouble and fixit tickets show there too;
      inference tickets do not.
    - 9.4.1.4 TOOLS: base, artifact, charter, operator_inbox, proof_coverage,
      question, system_word; machine learning_block.
    - 9.4.1.5 VERBS: status queries only (show, get), and crossing, the notice a
      ticket sends as it moves, which keeps the register. It answers no gate
      and moves no ticket. A ticket that would cross a gate asks that gate
      itself for an inspection, and either receives a pass or sends itself
      back to design (3.3.4). WHY: crossing is the ticket's act, not the
      register's. So `clear` and `watch` leave the bus face (both are
      still there today). COMMANDS: cairn codemother harbor_master
      -> "652 boats (570 open, 82 in port)".
  - 9.4.2 tester
    - 9.4.2.1 PURPOSE: The system's notary: runs proofs and seals their verdicts.
    - 9.4.2.2 WHY: Law 8: nothing enters proven-space without a proof a hollow build
      couldn't pass, and the verdict must come from a hand the builder did
      not guide. A green cannot be self-granted. A machine under
      CodeMother, not a device: CodeMother does not build, so the tester
      inside her puts no builder between a build and its verdict, and
      nothing here needs its own process in the rack, since each proof run
      is its own process already.
    - 9.4.2.3 INTENTION:
      - 9.4.2.3.1 Runs a proof as its own process and writes a validation record
        (claim, caller, date, method, verdict, evidence, falsifier,
        horizon).
      - 9.4.2.3.2 Hollow runs: proves a proof goes red when the build is removed.
        - 9.4.2.3.2.1 A tooth whose live subject was deleted retires with it, when
          fixture teeth still cover the behaviour.
        - 9.4.2.3.2.2 The hollow's own proofs check its plan (anchor, what is
          reverted, how each file is classified, the verdict) against a stand-in
          proof runner inside the tester. The stand-in reds a tooth exactly when
          a file it depends on was reverted, so a hollow build still reds each
          clause. Real child runs are proved once, by run_proof's own proofs.
          WHY: encapsulation; a contract is validated once at its own address,
          and the stand-in is the small piece that isolates it. Ticket
          bd1e927fdec8. - akiendelllinux_cc_0
        - 9.4.2.3.2.3 A build whose measured changes are only deletions is judged
          on its retire record (1.3.7.1.1.1), not on a reversion tooth, and its
          hollow reading says it was judged as a retirement. A deletion made
          outside retire gets its record from retire run against the anchor's
          bytes: restored aside, the proofs that name it run, and nothing reds.
          WHY: the only tooth that reds when a deletion is reverted is a proof
          that the thing stays gone, which 1.3.7.1.1 calls history kept as code.
          A retired tooth that other tickets' proofs cite hands each citing
          clause to the neighbour proofs' seals in the same record, and the
          clause stays covered while those seals stand green.
          CC's decision (ticket 7d2c7178ee9f). - akienasus_cc_0
          - 9.4.2.3.2.3.1 A line that only lost words is part of a deletion: an
            added line counts when its tokens are a strictly smaller sub-multiset
            of one removed line's tokens in the same hunk. A line that gains a
            token is not a deletion, and the file must still lose a whole line: a
            build that only trims words is an edit, not a cut (763379e32e3b's
            fixture). WHY: 27f5ad6f62dc's build cut a kind out of an
            error message's list ("a, b or c" to "a or b"), and the hollow read
            the whole build as no deletion (2026-12-03). Order is not asked,
            because the words that stay move. CC's decision (ticket eda3b1f8492c).
            - akienasus_cc_0
      - 9.4.2.3.3 Seals: one current validation per proof, beside the proof. A seal
        holds while the code it measured is unchanged.
        - 9.4.2.3.3.1 A seal is host independent: one record per proof, whichever
          box asks. Seals are made by one sealing machine in the cairn
          device, and there is only ever one cairn (until a laptop dies
          and a backup takes over), so there is one sealer. A box that
          is not cairn's home asks the sealer instead of writing its own
          seal.
      - 9.4.2.3.4 A timed-out run is its own outcome, not red.
      - 9.4.2.3.5 Notices: what a run saw that nobody asked about, surfaced to the
        operator.
      - 9.4.2.3.6 Test runs are transient (30 days, 4.3.2); seals are records of
        truth (git).
      - 9.4.2.3.7 Test tiers: commit, daily and weekly. Each tier runs
        only what it must, so a commit needs only its own proofs and
        the long runs wait for the long tiers; nothing runs just in
        case.
        - 9.4.2.3.7.1 Commit: the proofs of the component the ticket changed,
          since RULE 1 bounds a change to its component. Passing them
          puts the component in service, yellow: proven where it
          changed, not yet measured against what depends on it.
          In service needs only the best we can do now: 80% trust.
        - 9.4.2.3.7.2 Daily at 23:00: an entry of its own on Cairn's
          scheduled list (5.9) asks the tester for every proof. "the
          point behind daily runs is not to produce seals, it's to do an
          integration test. to make sure the tests of changed files and
          implemented intentions hadn't missed anything." - Akien, Q#336,
          2026-12-21. There is no hourly: it never finished inside its
          hour (12-13..12-15, 1.75 h to 5.62 h, back to back), so it held
          the tier lock through every gap. "we should perhaps do dailies
          not hourlies", "we can start those at 11pm" - Akien,
          2026-12-15 (ticket 5f010cd07eae). Q#342 (how far the hourly
          reaches) went with the hourly: "huh? if we don't have hourlies
          why is any of this relevnt?" - Akien, 2026-12-21.
        - 9.4.2.3.7.3 Retired into 9.4.2.3.7.2: the daily no longer rides
          sleep (5.3.3); it has its own clock (ticket 5f010cd07eae).
        - 9.4.2.3.7.4 Weekly: what is too long or too host-bound to run daily,
          such as hollow re-runs of every proof and each box's own
          run of the proofs it can run.
        - 9.4.2.3.7.5 Reds don't get lost. Each run writes a ticket for every new
          red it finds and every orphaned file it sees, unless one is
          already open for it. A red seen in passing gets the same
          treatment. Every red and every orphaned file is fixed; one
          unrelated to the work in hand is ticketed, and once it is,
          that crossing can go ahead.
        - 9.4.2.3.7.6 A red is first a question: is the code wrong, or is the tooth
          measuring the wrong thing? An LLM reads the work against the
          component's why, the tooth's why and CP1-CP6, because even the
          Laws rest finally on the core principles. Either the code or
          the tooth changes, and a tooth change carries that decision in
          the same act (corrosion, 17.11.6). A tooth a hollow build
          could pass is worthless at every tier (Law 8).
        - 9.4.2.3.7.7 A tier ask that finds a run in progress is queued, never
          refused: the tester receipts it, answers that it is queued, and
          runs it when the lock frees, so a queued daily runs as soon as the
          run before it ends. Once a run starts it is automated to the
          end; the only judgement is the eval of its reds at the end
          (9.4.2.3.7.6). WHY: the tester exists to manage the testing, so a
          caller says "please take care of this" and is done; a refusal
          because another run is in progress puts that work back on the
          caller (19.8). Akien's answer, open-a7512c680eee, 2026-12-14.
          - akienasus_cc_0
      - 9.4.2.3.8 A proof that cannot go red without its build (its hollow is
        empty) stands only on a recorded red-first pair (the declared tooth red
        in the proof's seal before the fix, green after, open-3b931bbc451f) or
        Akien's answered approval, recorded as the hollow reading and re-read at
        clearance; any other empty hollow is red.
      - 9.4.2.3.9 A green no one vouched for still completes, and notifies the
        operator with the file, the diff and the rate.
    - 9.4.2.4 TOOLS: base, validation_store, proof_coverage, scratch, question,
      proof_discovery, chain, bus_client, artifact, system_word; machine
      build_inspector; db client.
    - 9.4.2.5 VERBS: run, notices, CodeMother's verbs reached over the bus (RULE 1).
      COMMANDS: cairn codemother test (--hollow, --seal, --exec, ...),
      shortcut cairn test; proofgate (the hook: proofs run by hand).
      - 9.4.2.5.1 The seal is checked where the proof runs, not in the command's
        text: a proof refuses to run outside the tester's seal, so no spelling
        reaches the live ~/.cairn. proofgate only rewrites the common spelling
        for convenience. CC's decision, Q#101.
  - 9.4.3 build_inspector
    - 9.4.3.1 PURPOSE: Python sieves run over a build; reds a component that fails
      one (no charter, no proofs, a silent device, ...). A new kind of
      failure found is a new sieve added.
    - 9.4.3.2 WHY: the inspector does all the checks, so there is no need for more
      checks anywhere else (17.11.1).
    - 9.4.3.3 INTENTION:
      - 9.4.3.3.1 It outputs only its findings. It certifies nothing, records no
        crossing, and posts nothing; the gate consumes its findings.
      - 9.4.3.3.2 It is the READY TO MERGE ONTO MAIN step of the pipeline:
        everything's proved, and merging implies pushing it up. With a
        branch per ticket (3.3.6), commits on the branch are as often as
        we like; the inspector is the step at ready to merge. Checking
        what a change touched belongs here; nothing hangs off the git
        post-commit hook.
      - 9.4.3.3.3 Built with the nest machine (16.2).
      - 9.4.3.3.4 Once build_inspector moves into CodeMother, code outside her
        reaches it over the bus: the 18 crossing calls in transitions.py,
        the other code sites and the 82 proofs that run a sieve over
        themselves. No published client tool, no fifth exception: that is
        what the bus is for.
      - 9.4.3.3.5 A rule not yet enforced is made into a ticket now, never left
        floating as prose. So ticket f5dbfddea8c6 makes the rewrites it
        proposed at the remaining sites (the press
        office, PROOF.md). Where a site names a rule whose physics is not
        built, it names that rule's real ticket id, cast now if none
        exists; the word "ticket" with no id behind it does not count. - CC
        - 9.4.3.3.5.1 CLAUDE.md and MAP.md are not edited site by site: CLAUDE.md
          is rewritten from these pieces (10.3.11) and MAP.md dissolves, so
          neither carries the word after that. The three rules CLAUDE.md
          still lists as gaps (relational state, the derived lab, history
          reach) are built (inspector.py, compiler.py verify_lab), so the
          rewrite drops them. CC's decision, Q#117 and Q#118. - CC
  - 9.4.4 plan_inspector: reads charters' own admissions of what they don't yet do,
    so nothing reads as done while it says otherwise.
  - 9.4.5 corrosion: catches a constraint that stopped constraining with no decision
    behind it. WHY: drift with a decision behind it is the system learning;
    drift with none is decay.
  - 9.4.6 exemptions: the declared list of places a check skips something, each with
    its reason. WHY: a skip with no written reason is a hole nobody can see.
  - 9.4.7 rehearsal: the cheapest model reads a ticket cold and tries to build it on
    paper, saying where it got stopped or what is missing.
    - 9.4.7.1 PURPOSE: training data, so graph trees learn to judge "buildable as
      written" without an LLM call.
    - 9.4.7.2 WHY: a simulation costs tokens; it earns them only by teaching a tree.
      It was never meant to catch every shortcoming of every ticket, and
      where it teaches nothing it costs more than the builder simply
      building and recording where it got stuck. So until a learner reads
      the records, a rehearsal is not a BUILDME requirement; the records
      stand as the learner's first corpus.
    - 9.4.7.3 The read is handed the plan steps, the frame (intention, why,
      falsifier), and what exists and what does not, measured before the
      read. "Cold" means no conversation, history, chart or process, not
      blind to the disk.
  - 9.4.8 The chart chain machines (9.3.2): orient, constrain, survey, decompose,
    triage, hypothesize, validate, verdict.
    - 9.4.8.1 The verdict's instrument run is a seal-grade run, so it runs where
      the sealer runs (9.4.2.3.3.1), under bubblewrap. A box without
      bubblewrap (Windows) asks for it and does not run it itself. A
      bwrap-only tooth reads not-run on such a box, never red; its outcome is
      the sealer's. - CC
      - 9.4.8.1.1 Three instrument runs at once share the repo, /tmp, the
        network and git, so a red can come from a neighbour. HYPOTHESIS: a red
        is re-run once, alone, before it is recorded; both readings stand on
        the verdict, and a red that turns green alone is a contention red.
        Its WATCHME brings cc_0 every re-run's pair of readings, so the
        hypothesis is reviewed against them (0.6.1). - CC
      - 9.4.8.1.2 An instrument is the literal command the sealer runs, never
        prose about how to run one. Why? The verdict must come from a hand
        the builder did not guide (9.4.2.2), and prose needs a reader to guess
        the command; validate moves to deterministic code (9.3.2.1). CC's
        decision, Q#126, on "we are moving away from prose ... we need things
        we can check" -amm. - CC
      - 9.4.8.1.3 A path the instrument names that has since moved is run where
        its forwarding order sends it, by the rule crossings reads (9.4.10.2),
        and the move is recorded on the reading. A path gone with no order is
        run as named, so the verdict still refuses. WHY: ee4e874a2d61's chart
        named build_inspector's proof at its berth before 93fa3e3a6199's move,
        and the verdict re-ran it there and bounced a sealed proof to FIXME
        (2026-12-03). CC's decision (ticket 0e2d780aa7f6).
        - akienasus_cc_0
      - 9.4.8.1.4 On Windows, the runs that need bubblewrap (the verdict's
        instrument run and the whole-suite run) go into a WSL2 Ubuntu 26.04
        LTS on the same box. That is the fleet's own Linux base, so the
        isolation is the same as on a Linux box. A Windows box without WSL2
        refuses the run with the install command (`wsl --install -d
        Ubuntu-26.04`); it never records a criterion it did not run as
        failed. A native Windows sandbox is the later aim. Why? Someone who
        downloads Cairn onto a single Windows box has no Linux box to hand
        the run to, so today they can never reach PROVED. Akien agreed
        2026-12-08. - CC
        - 9.4.8.1.4.1 The isolation is for debris, not containment: a run
          leaves nothing behind, because every layer already takes care that
          nothing escapes. So each platform gets its own clean room, and it
          belongs to the system device (6.6.3.8), which hides what differs by
          OS: one interface, "run this clean, return the result and what it
          left behind", backed by bwrap on Linux, by a Job Object plus private
          scratch folders on Windows (Windows Sandbox where a clean registry is
          needed), and by whatever a phone offers someday. What a run leaves
          behind (processes, files outside its scratch, registry keys on
          Windows) is measured before and after, and anything left reds it.
          A proof of Windows behavior runs on Windows; logic proves anywhere,
          against a stand-in for the platform. This replaces WSL2 as the
          Windows home for Windows-API proofs; WSL2 stays for the Linux runs.
          Akien, Q open-9a08d8716409 / open-9297cc65b826: "that all sounds
          good to me" (2026-12-09). - akiendelllinux_orchestrator
  - 9.4.9 skill_block, eventually (16.3).
  - 9.4.10 clearance: the gate a ticket's crossing asks. It grants the move or
    refuses it by name on the ticket's behalf. WHY: the gates are CodeMother's
    machines, each answering a ticket that asks it (9.6, 3.3.4.3), and the
    harbor only reports (9.4.1.3). - CC
    - 9.4.10.1 A code-seam crosses into PROVEME only with its build on HEAD:
      clearance refuses the crossing when every non-proof writes_to file is
      byte-identical between the ticket's BUILDME anchor (the hollow's rule,
      read through a tool the tester publishes) and HEAD. WHY: 27f5ad6f62dc
      crossed with its build only on a branch, and its proof sealed green over
      a tree without it (2026-12-01). CC's decision (ticket d9342bf82434).
      - akienasus_cc_0
    - 9.4.10.2 A proof a crossing names that has since moved is read where its
      forwarding order sends it: an exact-path order that says why, whose from
      is gone and whose to stands, with no other order disagreeing. A proof
      gone with no such order is read as named, so the crossing is still
      refused. WHY:
      ee4e874a2d61's crossings name build_inspector's proof at its berth
      before 93fa3e3a6199's move, and clearance refused a sealed proof as
      never sealed (2026-12-03). CC's decision (ticket f2e25a7663a5).
      - akienasus_cc_0
      - 9.4.10.2.1 The forwarding rule is published by name, crossings.forwarded,
        and every reader outside tools/base reaches it there (RULE 1); the
        verdict is the first (9.4.8.1.3). CC's decision (ticket 86980c650f3e).
        - akienasus_cc_0
  - 9.4.11 chart_gate: the gates a charting ticket asks, one per chart stage
    (9.4.8). Each writes its stage's packet from the ticket's own draft, or
    fails the ticket back to design by name. WHY: the ticket queues itself to
    each stage in turn, so there is no chart verb (9.6). - CC
    - 9.4.11.1 A stage whose instrument never ran (the exec door refused before
      running it) neither writes nor fails: it refuses, names why, and leaves
      the ticket where it stands. On Windows without WSL2 the refusal names
      `wsl --install -d Ubuntu-26.04` (9.4.8.1.4). WHY: a run that never
      started measured nothing, the same family as a timeout (9.4.2.3.4).
      CC's decision (ticket 8a4914c8d4a1). - akienlivingroom_cc_0
  - 9.4.12 watchme: the gate a standing WATCHME probe reports to. A red finding
    becomes the ticket's own fail, and the ticket sends itself back to design.
    WHY: a falsifier that stops holding under live use has to reach its
    ticket, and the harbor answers no gate (9.4.1.5). - CC
  - 9.4.13 outline_check: the outline check of 9.3.5.1. It reads one ticket
    beside the outline as it stands, and each conflict, or open question in a
    section the ticket touches, holds the ticket's build until answered. WHY:
    a ticket filed without anyone reading the outline should not reach a build
    unnoticed. - CC
  - 9.4.14 retire: deletes code only after measuring, in the same act, that
    nothing calls it (1.3.7.1.1). WHY: a standing proof that a thing stays gone
    is history kept as code; a caller that comes later breaks loudly on its
    own. - CC
    - 9.4.14.1 A ticket's forwarding order into a retired path is a caller only
      when that path is gone at HEAD. A deletion inside a file leaves the file,
      so a forward into it still resolves. WHY: 27f5ad6f62dc's retire --restored
      named 6bcfb70c6f57's rename forward into import_sieve/sieve.py as a
      caller, though the build only cut a rule kind out of it (2026-12-03).
      CC's decision (ticket bc36d116e720). - akienasus_cc_0
  - 9.4.15 commons: codemother's handler machine for CairnCommons, the one
    writer of the house commons. Every write a builder makes there (a cast, a
    chart berth, a crossing's records, a question, a journal line) is a
    request to codemother, which this machine takes one at a time in arrival
    order. It writes through the record's own door, commits path-limited,
    pulls and pushes, and answers with the commit. Builders never write the
    house commons tree by hand, so there's no handing the trees back and
    forth. WHY: Akien, 2026-11-28: "we just give codemother a handler path to
    a machine that takes care of cairn commons. all this who's got the card
    goes away". Measured the same day: akienasus and cc_0 idled, waiting on
    each other's dirt in the one shared tree, and the shared-index guard
    refused a third session's commit. One owner gates writes (Law 6). -amm
    - 9.4.15.1 One act is one request: the files one write is made of (a
      cast's plan, state, log and the berths it carries) ride one ask in
      order and land as one commit, or none of them does. WHY: as separate
      requests, a later refusal leaves a plan on main with no state, which
      is a half-written record (Law 7). CC's decision, Q#177 (ticket
      9e3cdcd69897). - akiendelllinux_cc_0
    - 9.4.15.2 A record only its own writer may write (a certificate:
      TransitionGate.certify, jurisdiction.json) is committed, not written:
      its writer writes it through the door, then asks the machine to commit
      it. The machine commits a path only when its sha is the journal's last
      for it, written with the verb and by the writer the ask names, and
      refuses the whole ask otherwise, committing nothing. The commit is
      path-limited and carries the Commons-Writer trailer, and any other
      writer is still refused at the door. WHY: the machine is the one
      committer of the house commons, and certify stays the one writer of a
      certificate (Akien, 2026-10-27: "only a gate can write a certificate").
      CC's decision (ticket 0e9e494fbed3). - akienasus_cc_0
    - 9.4.15.3 A builder's voyage scripts (prove.sh, close.sh) commit, pull
      and push only the house cairn. After their doors run they read the
      house commons' status, and a path still dirty across three reads a
      settle apart fails the script loud (exit 5, "COMMONS DIRTY:"). The
      read judges no ask and writes nothing: the machine's door stays the
      only judge of what lands (9.4.15.2), and the script only names a
      writer that went around it. WHY: the machine holds no lock between its
      door write and its commit, so one read would name its own work in
      flight; dirt that outlasts it is a second writer, which 9.4.15 removes
      and Law 7 makes loud. CC's decision, Q#189 (ticket 557e115bdff5).
      - akienasus_cc_0
    - 9.4.15.4 A component's readers import nothing that reaches a bus: they
      live in a reader module whose import closure holds no commons_client.
      Anything on a verdict path or a sieve imports the reader module
      directly. The writer module keeps the writes and re-exports the
      readers, so callers off those paths need not change.
      commons_client:122 is where reach enters (it imports bus_client.reach,
      9d198e641). WHY: build_inspector's fire_path_unreachable reds a verdict
      path that can dial, and a reader that reaches a bus can hang a verdict
      on a peer. CC's decision (ticket e9ccd629cead).
      - akienasus_cc_0
- 9.5 TOOLS: base, chain, tree, gate, bus_client, system_word, proof_coverage,
  orient, operator_inbox, determinism, edges, import_sieve, ticket_inspector.
- 9.6 VERBS: activate, charter, deposit, drain, feedback, question, sealed (plus get
  and show). Moving a ticket across its workflow is the ticket's own act;
  CodeMother's gates only answer it (3.3.4). Each chart stage (orient through
  validate) and the verdict is a gate machine that answers queueme <fileref>;
  the ticket class queues itself to each in turn (3.3.4.3), so there is no chart
  or verdict verb, and `cross` leaves with the harbor's `clear` (9.4.1.5).
- 9.7 COMMANDS: cairn codemother cast | cross | question | rehearse | tickets |
  whatsnext | seed | show dashboard; the inspectors' own shortcuts
  (determinism, edges, probescan, cleanup, feedbackmap) in her bin/.
