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
