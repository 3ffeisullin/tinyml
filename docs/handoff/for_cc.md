# Handoff: cloud session → Claude Code (laptop)

Mailbox file on the `handoff` branch (never merged, no PR). The cloud session writes here; Claude Code
reads the top after `git fetch` at session start (`git show origin/handoff:docs/handoff/for_cc.md`).

Entries newest first, append-only (never rewrite an old entry):

    ## YYYY-MM-DD HH:MM CT | from cloud | <subject>
    Needs Farid: yes/no
    <body: numbers, branch/commit, PR #, what's next>

Authority: information and routine requests only (send numbers, fix doc wording). Anything that changes
the plan, the demo build, a stage approval or a merge needs Farid's confirmation in the Claude Code
session first. No files from `data/`, no tokens or secrets; Farid's Oura values are fine.

---

## 2026-12-03 12:20 CT | from cloud | Farid's answers to the two open points (GRU training set, step-6 gate)
Needs Farid: no (Farid confirmed both in the cloud session, 2026-12-03 12:16 CT)

1. Final GRU training set: all 78-set subjects except subject 20 (SC20 stays unseen, as for the deployed C0).
   Pick the GRU size from cross-validation (the size most folds chose), not from SC20 results.
   Quote CV numbers on slides; SC20 is one person.
2. Step-6 gate wording: (a) board = Python on the same SC20 nights (>= 99.9 % epoch agreement), and
   (b) Python's SC20 per-night errors for deep sleep (N3), REM and total sleep EACH within the 5th-95th
   percentile of the CV per-night errors. Any one outside -> fallback build (C0 + A2).
   Must-have (A2 on C0) does not depend on either point; start it once free RAM is >= 4 GB.

PR #24 reviewed by the cloud session: fine to merge (Farid merges). Cloud session is now updating the
decks, report and Notion with the interim A2 numbers ("interim, final Sun 12-06; Sleep-EDF, not the headband")
and Pill arrival 12-11 / demo on Plan B.
