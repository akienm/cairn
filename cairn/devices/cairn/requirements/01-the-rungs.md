# 1 THE RUNGS (the complexity axis)
- 1.1 PURPOSE: Name what every component is, so it has one place to live.
- 1.2 WHY: Each rung adds one thing to the rung below, so a component's place says
  how complex it is, and the line between rungs is measured, not judged.
  Without hard boundaries Claude creates a tangled mess that exceeds its own
  complexity limit long before completion.
- 1.3 INTENTION:
  - 1.3.1 Tool: a complete primitive. Has users, not an owner. Owns no state of
    its own. May use any library, other tools included. Lives in cairn/tools/
    (17). Its data for a holder lives under that holder:
    ~/.cairn/devices/<device>/<instance>/tools/<tool>/. WHY: the rule keeps
    encapsulation useful inside our world, so the system stays within the
    complexity CC can manage. Forbidding libraries would forbid opening files. -amm
  - 1.3.2 Machine: tools plus the glue that holds them together. Has an owner.
    Anything that calls a machine or device, or owns state it must gate, is a
    machine. Lives inside its device
    (cairn/devices/<device>/machines/<machine>/), or in cairn/machines/ when
    several devices hold one (16).
  - 1.3.3 Device: its own process, in the rack, on the bus (2).
  - 1.3.4 Instance: every device has at least one; a singleton is instance 0.
  - 1.3.5 First class object: a thing with a charter that stands on its own in
    this outline (Ticket, a machine; Graph Trees; Rescue).
  - 1.3.6 Tools and machines are peers in the tree; the rung is complexity, not
    rank.
  - 1.3.7 Code that is no longer needed is deleted. Git history keeps it if we ever
    need it back.
    - 1.3.7.1 Deleting code is about running code, not about the record of what
      happened. A retired path that something still CALLS is the defect; a
      retired path named by a record of what passed through (history, state,
      validations, verdicts, a measured fixture) is not. Requirements that
      police history are de-emphasized, because the aim is less history
      noise in front of Claude, not hidden history (Law 5).
      - 1.3.7.1.1 A retirement checks its callers in the same act as the deletion:
        nothing imports the module being deleted, and nothing runs the command or
        path being deleted. A file that only names it (a fixture, a record, a
        charter) is not a caller. Nothing checks afterwards. Why? Naming is history;
        only a caller breaks, and a caller that comes later breaks loudly on its own.
        A standing proof that a thing stays gone is history kept as code.
        This holds for a name a later caller would use silently, such as an env
        var, too. -amm
        - 1.3.7.1.1.1 `cairn codemother retire <path>...` does the deletion. It runs
          the proofs of the files that name the target, before and after moving it
          aside. A proof that turns red is a caller, and the target goes back. Why?
          Running a proof tells a caller from a mention; reading the text cannot.
        - 1.3.7.1.1.2 Deleting or renaming a name greps for every instance of it,
          as a prebuild step of the deleting ticket. Open tickets that still use
          the old name are updated to the new one; where it is unclear what to do
          with an instance, a question is opened at the line it bears on. Why? The
          change is managed in the act, not guarded afterwards: when
          CairnComponentOutline went away from the commons and outline.md took its
          place in his temp folder, the change was handled intelligently once and
          kept up as we go. Any name change should be similar. -amm
