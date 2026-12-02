# Deck baselines

Snapshots of the project's presentation decks, kept so each version is recorded with the work it describes. The live
copies stay the master; when a live deck changes, the cloud session commits a new snapshot here.

| Folder | What | Live copy | Snapshot of |
|---|---|---|---|
| `progress/project/` | Progress and demo-plan deck (23 slides, speaker notes with first-use acronym expansions) | https://claude.ai/artifact/AvoPKBmKU4BajbHH7UsoEL | version `1796249996-c057`, 2026-12-02 |
| `final/` | Final 20-minute presentation draft (18 slides + glossary appendix, 39 in all, speaker notes) | this folder (`TinyML_EEG_final_presentation_DRAFT.pptx`) | build of 2026-12-02 |

## Progress deck

`progress/project/` is the deck's own source in the Claude Slides format: `deck.json` (slide order and sections),
`deck.css` (shared styles) and one HTML file per slide in `slides/`, each ending in its speaker notes (`<aside>`).
Images are embedded as inline SVG; there are no separate image files.

## Final presentation

- `TinyML_EEG_final_presentation_DRAFT.pptx`: the deck to present. Bracketed placeholders on slides 1, 4, 14, 15 and 17
  wait for bring-up and demo results.
- `deck.js`, `glossary.js`, `notes_extra.json`: the pptxgenjs sources it is built from. `notes_extra.json` adds the
  detailed notes and the acronym expansions, keyed by slide number. Rebuild with `node deck.js` (needs `pptxgenjs`, and
  `PPTX_APPLY_THEME` pointing at the pptx skill's `scripts/apply_theme.js`).

Neither deck contains raw data from `data/`; Oura values shown are Farid's own, which he approved for project documents
on 2026-11-24.
