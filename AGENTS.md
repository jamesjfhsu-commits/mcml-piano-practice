# MCML piano practice: agent instructions

A private practice tool for the piano part of a trio arrangement of "Merry Christmas Mr Lawrence"
(violin, cello, piano; arranged by 張華桔). The player uses a Roland GO:KEYS 5 (61 keys, USB-C MIDI).

## Source of truth

- `input/score.pdf` (gitignored) is the only source for pitches, rhythms, bar numbers and hands.
  It is a vector PDF exported from Sibelius 8.5; notation glyphs (Opus font) and staff lines can be read
  with PyMuPDF (`.venv/Scripts/python.exe`, `pymupdf` and `mido` are installed).
- Never substitute another arrangement, a solo version or audio transcription for the score.
- Keep the original key (5 flats), the original bar numbers and the meters: 12/8 in bars 1–16 (dotted quarter = 60), 4/4 from bar 17 (quarter = 90, the eighth note stays the same length).
- Hands follow the two piano staves (RH treble; LH treble in bars 1–16, bass from bar 17). Never split hands by middle C.
- Mark anything uncertain as uncertain; do not guess.

## Privacy

- The arranger (張華桔) agreed on 2026-12-23 that the score may be public: this repo, its score crops (`output/score*/`) and pages are public.
- The score PDF itself stays in gitignored `input/`. Never copy the teacher's videos into any repo or public place.
- `input/` stays gitignored.

## Claude/Codex collaboration

Codex is the **builder**; Claude Code is the **supervisor and reviewer**; James is the only approver. The full rules live in the private exchange repo `jamesjfhsu-commits/mcml-piano-exchange`; read its `RUNBOOK.md` before acting on any work order.

- Work only from a work order in `instructions/<ID>.md`, within its Scope and outside its "Not included" list. Write the report's Plan check before building, and finish with `reports/<ID>.md`.
- Run every "Done when" check (the project's test command is `TEST_CMD` in `scripts/exchange.env`) and paste the real output. Claude reruns them.
- Never write to `approvals/` or `control/`. Never merge, push, publish, change repo visibility, or delete.
- Private gitignored paths: edit locally and list every changed file in the report; no PR. Never copy private content into the exchange repo.
- If `control/STOP` exists in the exchange repo, stop and do nothing further.
