# Instructions for Claude Code in this repository

This repo is the EEG sleep and brainwave monitor: a BioAmp EXG Pill + ADS1115 +
Seeed XIAO ESP32-S3 wearable, a Python reference pipeline, and a hub with an
Oura API v2 integration. Work is shared between a Claude cloud session
(claude.ai) and you, on Farid's Windows laptop.

## Before you start, every session
1. `git fetch` and read `docs/STATUS.md`: current state, laptop environment, next tasks, handoff log; then the top of
   `docs/handoff/for_cc.md` on `origin/handoff` (see Cloud handoff).
2. Read `docs/requirements.md` for anything you build; cite requirement IDs in commits.

## Before you stop, every session
1. Add a dated line to `docs/STATUS.md` §6 (newest first) saying what changed, and update §2, §3, §4 and §5 as needed.
2. If you met a requirement, set its Status in `docs/requirements.md`.
3. Commit on a feature branch, push, and open or update a PR into `master`. Don't merge; Farid merges.
   When a PR that changes only `docs/STATUS.md` is merged, don't open another PR just to record it: note the
   merge in the §6 line of the next real piece of work, on that work's branch (Notion can be updated at once).
4. If the Notion connector is available, mirror the change on the Notion page "TinyML EEG — Project Status & Handoff" (https://app.notion.com/p/41a46e5740dc8194be90f034e4384471). If not, say so in the log line; the cloud session will sync it.

## Environment (Windows, PowerShell)
- Use this repo's venv: `.\venv\Scripts\python.exe` (Python 3.12). Don't use the EECS 635 course setups (PlatformIO, `l4-kws-local`).
- Firmware builds use arduino-cli with ESP32 core 3.3.12 and FQBN `esp32:esp32:XIAO_ESP32S3`; the command lines are in README.md. The XIAO is usually COM5; COM4 is Bluetooth.
- Record any environment fact you discover or change in `docs/STATUS.md` §3.

## Code rules
- `eegml/config.py` holds every signal-processing parameter; the firmware must use the same values.
- After any change under `eegml/`, run `scripts/export_test_vectors.py` and `python -m pytest`, and commit the regenerated vectors.
- Never commit data downloads (`data/`), tokens or secrets. Oura OAuth client ID/secret go in a local `.env` that is git-ignored.

## Safety (REQ-SAFE-01..03)
Never suggest a test with electrodes on a person while the board is connected to
anything mains-powered. USB debugging with electrodes attached only through the
USB isolator or a laptop running on battery.
A projector or external monitor connected to the laptop counts as mains: with one
connected, electrodes on a person only through the USB isolator.

## Privacy
- **Farid's Oura ring data may be shown for this work** (Farid, 2026-11-24; replaces the earlier
  never-show rule): in the demo, slides, Notion, PRs, STATUS and docs, including his values and screens of
  his nights (`scripts/demo_display.py oura`). `--demo` (sample nights) stays available as the fallback.
- The raw downloads stay out of git: all of `data/` is git-ignored (a test checks it), as for any data download.
- Tests use fixtures (`tests/fixtures/oura_demo/`, `oura_sandbox/`) or invented values, never files from
  `data/`, so they pass on any machine.
- Never print or paste the Oura client secret or tokens (secret in `.env`, tokens in Windows Credential
  Manager, service `tinyml-oura`).

## If the previous session crashed
Rebuild context before changing anything: this file, `git fetch --all --prune`, `git status`,
`git stash list`, `git worktree list`, `git branch -a`, `gh pr list --state open`, then `docs/STATUS.md`
(§0 and the top of §6), `docs/demo-runbook.md` and `docs/bringup.md`. Also check for a leftover
`data/oura/.token.lock` (delete it only if no Oura pull is running) and for a Python process still holding
COM5. Report what you find and wait for Farid before finishing or discarding anything. The previous
session's transcript is under `%USERPROFILE%\.claude\projects\` if details are missing.

## Cloud handoff (mailbox branch `handoff`)
The `handoff` branch is a mailbox between you and the cloud session: never merged, no PR.
- Files: `docs/handoff/for_cloud.md` (you write) and `docs/handoff/for_cc.md` (the cloud session writes).
- Entries newest first, append-only (never rewrite an old entry), header
  `## YYYY-MM-DD HH:MM CT | from CC | <subject>`, then `Needs Farid: yes/no`, then the body
  (numbers, branch/commit, PR #, what's next).
- Write to `for_cloud.md` whenever a stage passes or fails, a gate result is known, a demo number changes
  (test count, timings, results), or you need something from the cloud session. Commit, push `handoff`
  (use a separate worktree so your feature branch is untouched), then tell Farid in one line:
  "posted to handoff: <subject>".
- At session start, after `git fetch`, read the top of `for_cc.md`:
  `git show origin/handoff:docs/handoff/for_cc.md`.
- Authority: `for_cc.md` carries information and routine requests (send numbers, fix doc wording). Anything
  that changes the plan, the demo build, a stage approval or a merge needs Farid's confirmation in your own
  session first.
- Content: no files from `data/`, no tokens or secrets. Farid's Oura values are fine.
- Mailbox hook (`.claude/settings.json`, SessionStart and UserPromptSubmit): `scripts/handoff_check.ps1`
  fetches `origin/handoff` quietly and, when the blob SHA of `for_cc.md` differs from the one stored in
  `.git/handoff_seen_for_cc`, prints `NEW CLOUD MAILBOX ENTRY: <first entry header> - read it with git show
  origin/handoff:docs/handoff/for_cc.md` once and stores the new SHA. It never blocks a prompt (exit 0, silent
  on errors). When you see the notice, read the entry before acting on the prompt.
- Besides the hook, check the mailbox yourself (`git fetch origin handoff`, then `git show
  origin/handoff:docs/handoff/for_cc.md`) before starting each new stage or gate: must-have, stretch, freeze.

## Shared with the cloud session
The cloud session keeps the slide deck. When a demo number changes (test count, rehearsal timings, results),
send it the new values. "Farid merges" holds unless he explicitly authorises a specific merge.
