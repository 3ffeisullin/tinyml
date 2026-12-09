# Deck baselines

Snapshots of the project's presentation decks, kept so each version is recorded with the work it describes. The live
copies stay the master; when a live deck changes, the cloud session commits a new snapshot here.

| Folder | What | Live copy | Snapshot of |
|---|---|---|---|
| `progress/project/` | Progress and demo-plan deck (24 slides incl. the slide-2 summary, speaker notes with first-use acronym expansions) | https://claude.ai/artifact/AvoPKBmKU4BajbHH7UsoEL | version `1796309090-6e53`, 2026-12-03 |
| `final/` | Final 20-minute presentation draft (19 slides + glossary appendix, 40 in all, speaker notes) | this folder (`TinyML_EEG_final_presentation_DRAFT.pptx`) | build of 2026-12-08 (talk and demo Thu 2026-12-10; AD8232 bring-up results) |

## Progress deck

`progress/project/` is the deck's own source in the Claude Slides format: `deck.json` (slide order and sections),
`deck.css` (shared styles) and one HTML file per slide in `slides/`, each ending in its speaker notes (`<aside>`).
Four slides show uploaded images, which the HTML references by the live deck's asset address (`/_blob/<id>`).
Their originals are in the repo:

| Slide | Asset | Original in the repo |
|---|---|---|
| electrodes | `bfdbdbe4…` (SVG) | `progress/project/assets/electrode-placement.svg` (copied from the deck) |
| screens | `400dccdc…` | `reports/demo_replay_sc20_2026-11-22.png` (same SHA-256) |
| screens | `eae0ed08…` | `reports/demo_live_fake_2026-11-22.png` (same SHA-256) |
| oura | `948ab814…` | `reports/oura_live_2026-11-27.png` on branch `docs/oura-night-1127` (same SHA-256) |

`progress/TinyML_EEG_Sleep_Monitor_Progress_and_Demo_Plan.pptx` is the deck's PowerPoint download of 2026-12-02 (24 slides; slide 2's panels evened out and its text set to 16 pt). It predates the 12-03 date changes: download again and rerun `fix_notes.py` for an up-to-date copy with
its notes pages reformatted by `final/fix_notes.py`: 7.5 × 10 in pages, a small slide thumbnail, the walkthrough in
16 pt and the background and acronym paragraphs smaller, centred. Downloading the deck again gives the default notes
layout; run `python final/fix_notes.py <file>` on the new download.

## Final presentation

- `TinyML_EEG_final_presentation_DRAFT.pptx`: the deck to present. Bring-up results (12-07/12-08, SparkFun AD8232 in place of
  the Pill) are on slides 2, 4 and 5. Bracketed placeholders remain only where the demo's own results go (slide 15) and
  the Oura night count before the talk (slide 16).
- `deck.js`, `glossary.js`, `notes_extra.json`: the pptxgenjs sources it is built from. `notes_extra.json` adds the
  detailed notes and the acronym expansions, keyed by slide number. Rebuild with `node deck.js` (needs `pptxgenjs`, a folder `img/` beside it holding
  `reports/demo_live_fake_2026-11-22.png` and `reports/demo_replay_sc20_2026-11-22.png`, and
  `PPTX_APPLY_THEME` pointing at the pptx skill's `scripts/apply_theme.js`), then `python fix_notes.py
  TinyML_EEG_final_presentation_DRAFT.pptx`, which splits each note into paragraphs, sets a 7.5 × 10 in notes page with a small
  slide thumbnail at the top, centres the notes below it, and sets the spoken script in 16 pt and the extra paragraphs
  (more detail, acronyms) in 12 to 10 pt so every note fits its notes page.

Neither deck contains raw data from `data/`; Oura values shown are Farid's own, which he approved for project documents
on 2026-11-24.
