# MCML piano practice (Merry Christmas Mr. Lawrence, trio piano part)

Plan of record: `PROJECT.md` in the owner's private project notes (not in this repo).
Scope now: the piano part of the full trio score (arr. 張華桔), bars 1–32. Bars 33+ have no piano notes yet.

## Claude/Codex collaboration

Claude Code is the **supervisor and reviewer**; Codex is the **builder**; James is the only approver. Full rules: `RUNBOOK.md` in the private exchange repo `jamesjfhsu-commits/mcml-piano-exchange`. Use the `claude-codex-collab` skill (and `telegram-remote` for Telegram).

- Claude plans, writes and lints work orders, keeps `STATUS.md` current, and reviews Codex's work independently with the checklist for the order's Kind.
- Claude never writes to `approvals/` or `control/`, never merges or publishes without a verified approval, and does not review work it built itself in the same round.
- Valid approval = James in the terminal, or an `approvals/` file passing `verify-approval.sh`. Chat-bot replies are never approval.
- Code, scripts, pages and demos go to Codex; Claude drafts outlines, picks facts, and reviews. At most 2 revise rounds per item, then ask James.
