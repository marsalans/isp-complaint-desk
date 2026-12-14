---
name: complaint-desk-step
description: Build one numbered step of the Complaint Desk project. Use when the user asks for "step N" of the Complaint Desk brief, or to continue to the next step.
---

# Complaint Desk: build one step

Use this skill for one step at a time. The step list and "Done when" checks are in `docs/PLAN.md` (section 6) and `docs/project-brief.md`.

## Routine

1. **Read the step.** Find the step in `docs/PLAN.md`. Note its files, its "Done when" check and its traps.
2. **Check the previous step.** Its "Done when" must still pass. If it fails, fix it first and say so.
3. **Write the check first.** Add or update the pytest test (or the printed check) for the "Done when" line. Run it and confirm it fails for the right reason.
4. **Build the smallest change** that passes the check. Only the files the step names.
5. **Run the check and the full test suite** against `TEST_DATABASE_URL` (the `dev` branch). Never run against production.
6. **Explain the code.** List each new function and what it does in two sentences, and name the trap you avoided.
7. **Commit** with the step number first, for example `step 5: read tools with safe SQL`. No model names in the message.

## Rules that always apply

- Parameterized SQL only (`%s`). No f-strings, `+` or `.format()` in SQL.
- `customer_id` comes from `DeskContext`, never from a tool argument.
- The model name comes from `MODEL` in `.env`.
- Never print `.env` values or `DATABASE_URL`.
- If the step needs a key or a Neon branch you do not have, stop and say which one.

## Stop and ask when

- A "Done when" check cannot pass without changing an earlier step's behaviour.
- A package API in the brief is missing from the installed version.
- The free Gemini quota blocks a check. Use the fake model for the check instead, and say so.
