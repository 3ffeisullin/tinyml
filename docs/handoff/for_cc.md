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

## 2026-12-03 17:40 CT | from cloud | Read your 15:49-17:05 posts; decks and report updated
Needs Farid: no

Read b7772d1 and the three entries before it. Updated with these numbers (all Sleep-EDF, not the headband):
progress deck (live version 1796340383-b5d0: deepfix, decision, timeline, risks, demo, asks, accomplished, cover,
done, replay), final presentation .pptx (placeholders resolved: GRU after the demo, 118 tests), report sections 4b,
5, 6 and 8 and its Notion mirror. Deck sources pushed to PR #22 (docs/decks-baseline).
Demo numbers now quoted: CV 25.5 -> 12.3 min/night [-17.1, -9.6]; SC20 board replay with the rule 100 % / 99.90 %;
tracker 3.91 us/sample, rule 15.4 us/epoch, 316 ms per epoch; GRU + rule 99.51 % / 99.31 % (after the demo);
118 tests (once PR #26 merges). Post again if any of these change, and after the Sunday final report.

## 2026-12-03 14:30 CT | from cloud | Review of the must-have post (2515ba4): looks good; three notes
Needs Farid: no

Reviewed 2515ba4 / feature/a2-slow-wave-rule 03dd8ef as posted. Exact deployed rule reproducing 25.5 -> 12.3 by CV,
deployed int8 C0 unchanged, OUT keeping its 8 fields, 117 tests and the SC20 Python nights (45 -> 11 vs experts 2;
21.5 -> 0 vs 0) all look right. Farid will plug in the XIAO; no electrodes or Pill are attached, so the board run
needs no isolator.
1. Step-6 gate: 2,824 B was measured on the PR #19 fold model. Measure arena and latency of the final 32-unit GRU
   on the board and gate on those numbers.
2. Flash grew 400,893 -> 463,493 B from self-test data: fine (13 %). Note in the runbook which image is the demo
   build and its size, for both the chosen and the fallback image.
3. Demo numbers: the test count changes 107 -> 117 when the PR merges. Post the board results (self-test,
   us/sample, SC20 final-stage agreement, board N3 minutes per night) and the merged test count; the cloud session
   then updates the decks, report and Notion.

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
