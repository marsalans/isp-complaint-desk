# Complaint Desk: Implementation Plan

Source: `docs/project-brief.md` (converted from the task sheet PDF).
Goal: a chat assistant for the fictional ISP Sukoon Fiber that uses LangChain, LangGraph, Neon Postgres and Chainlit. The theme is **one fault, one ticket, and no money without a human**.

## 1. What I understood

The task sheet asks for 15 steps in four phases, plus a five-message demo. The steps build one system in layers:

1. **Data** (Neon Postgres): customers, outages, tickets, ticket events, credits. One database rule does the hardest job: a partial unique index allows only one open ticket per customer per category.
2. **One agent** (LangChain `create_agent`): tools with safe SQL, runtime context so the model never chooses whose data it sees, a dynamic prompt, and Postgres memory.
3. **Control** (middleware): an off-topic guardrail, PII masking, a human approval gate for credits, call limits, and error messages that customers can read.
4. **Graph and UI** (LangGraph + Chainlit): a triage router, two specialist agents, parallel checks, and a browser chat.

The sheet also sets rules that matter as much as the code:

- The learner must be able to explain every line the coding agent writes.
- Each step has a "Done when" check. A step is done when the check can be shown on demand.
- One commit per step, with the step number at the start of the message.
- Sample data only. No real phone numbers, CNICs or bills.
- If time runs short, cut in this order: Step 14, then Step 3, then Step 7. Never cut Step 8 or Step 11.

## 2. Constraints from you

| Constraint | What it changes |
|---|---|
| No OpenAI key | The sheet's `openai:gpt-5.4-mini` becomes a Gemini model string, `google_genai:<model>`. Only one string changes, which is the point of Part 2 of the guide. |
| No Claude API key (you have Claude Pro) | The app does not call Claude. Claude Code is still the coding agent, which is how the sheet is meant to be used. |
| Gemini key is free from AI Studio (you have a Gemini Pro plan, but the API key is separate) | Free-tier rate limits apply. Plan for a few model calls per demo minute, and retries on HTTP 429. |
| Neon account | Needed before Phase 1 (Step 1). Free tier is enough. |

Gemini free keys may send prompts to Google for product improvement. This is acceptable only because the data is sample data (NFR-6). Do not change that.

## 3. Decisions I am making (you can redirect any of them)

1. **Provider: Gemini.** `MODEL=google_genai:<flash-lite model>`. Pick the exact model name in Step 4 with one test call, because free-tier model availability changes. The guide's `.env` used `GEMINI_API_KEY`. Check which variable the installed connector reads, and use that name.
2. **Keep the 15 steps, and the sheet's file names and folders.** The sheet leaves layout to the learner, so I chose a layout that stays small (section 5).
3. **Tests are real pytest tests.** Every "Done when" that can be checked by code becomes a test. The demo is for the things a test cannot show, such as the browser.
4. **Tests run only on the `dev` branch.** The test database URL is a separate variable, `TEST_DATABASE_URL`. The test helper refuses to run if that URL matches `DATABASE_URL` for production. This is branch isolation (Step 3) put into practice.
5. **The concurrency check (Step 8) calls the `open_ticket` function directly with `asyncio.gather`, not the model.** Two model calls at the same moment would hit free-tier rate limits and prove nothing extra. The point is the database rule, so the test calls the database path. One live model run is still done in the demo.
6. **Guardrail order (Step 10 and Step 13 interaction).** A plain-Python keyword check runs inside the `triage` node before its model call. Off-topic messages then cost nothing. The `refuse` route is still the fallback for anything the triage model labels off-topic. Both are kept: the keyword check saves money, and the route catches what the words miss. The `before_agent` guardrail stays inside the fault and billing agents as a second layer.
7. **Credit cap is enforced in Python and in the approval step.** The cap is the customer's `monthly_fee`, read from the database (not from the model). The tool refuses an amount above the cap even when a human approves.
8. **`customer_id` comes only from `DeskContext`.** No tool has a `customer_id` argument. This is NFR-4, and it is tested by printing `tool.args`.
9. **Parameterized SQL everywhere, including test scripts.** Constant SQL with no values needs no parameters. Any SQL with a value uses `%s`.
10. **Async in the app, sync only in scripts.** Chainlit handlers use `astream` and async psycopg. Scripts (`check_db.py`, `counts.py`) use sync psycopg.

## 4. Architecture

```
            Chainlit chat (app.py)
                    |  phone -> customer_id (plain Python)
                    v
   START -> triage (structured output, Command(goto=...))
                 |            |             |            |
              fault        billing        status       refuse
           (create_agent) (create_agent)  (no LLM)   (fixed reply)
              ^   ^            |                          |
   check_outage  check_tickets (run in parallel, add to facts)
        \____ both finish, then fault starts ____/
                 |
                END

   Every tool and node reads/writes Neon Postgres.
   Checkpointer (PostgresSaver) saves each conversation under thread_id.
```

Two things to notice:

- The **model chooses a route, and the code does the work.** Triage returns a structured route. Tools run SQL. The model cannot invent a ticket number, because the number only comes from a database row.
- The **database enforces the rules that matter most** (one open ticket per category, amount > 0, status values). Python checks are for messages, not for correctness.

## 5. Project layout (kept small on purpose)

```
complaint-desk/
  CLAUDE.md                 rules for the coding agent (short)
  .env.example              variable names, empty values (committed)
  .env                      real keys (gitignored, never printed)
  pyproject.toml            uv project
  schema.sql, seed.sql      from the sheet appendix
  scripts/
    check_db.py             Step 1
    counts.py               Step 2
  desk/
    config.py               reads .env, one-sentence errors, model setup (Steps 1, 4)
    db.py                   connections and parameterized queries (Steps 1, 5)
    context.py              DeskContext dataclass (Step 6)
    prompts.py              dynamic prompt, field-visit hours (Step 7)
    tools.py                check_outage, get_ticket_status, open_ticket,
                            issue_credit, list_open_tickets (Steps 5, 8, 11, 12)
    guardrails.py           before_agent check, PII, CNIC detector (Step 10)
    agents.py               fault and billing agents (Steps 4, 7, 10-12)
    memory.py               PostgresSaver setup (Step 9)
    graph.py                triage, status, refuse, parallel checks (Steps 13, 14)
  app.py                    Chainlit UI (Step 15)
  tests/
    test_sql_safety.py      Steps 5, NFR-2
    test_tickets.py         Steps 6, 8, 9
    test_credits.py         Step 11
    test_guardrails.py      Step 10 (fake model: no usage_metadata)
    test_graph.py           Steps 13, 14
```

About 800 lines of Python in total. Nothing is split into services, queues or extra frameworks.

## 6. Phases and steps

Each step lists: the files, the "Done when" test (as a pytest name where possible), and the traps.

### Phase 0 — Before class (your actions, not code)

- Create a Neon project. Default branch `production`. Copy the **direct** connection string (pooling off).
- Create a free Gemini API key in AI Studio.
- Optional: LangSmith free account for Step 15 tracing. Cut it first if time is short.
- Do **not** create OpenAI or Anthropic keys. The plan does not use them.

### Phase 1 — The database (Steps 1–3, 0:00–0:25)

**Step 1 — Connect.** `desk/config.py`, `desk/db.py`, `scripts/check_db.py`.
- Done when: `check_db.py` prints the Postgres version. With `DATABASE_URL` removed, it prints one sentence and no traceback (test: `test_missing_url_message`).
- Trap: never print the URL. Print only the server version and `current_database()`.

**Step 2 — Schema and seed.** `schema.sql`, `seed.sql`, `scripts/counts.py`.
- Done when: counts show 8 customers, 2 outages, 4 tickets, 6 events, 0 credits. The insert for customer 1 with `no_internet` is rejected by `one_open_ticket_per_category`.
- Trap: Neon's SQL Editor runs one statement set at a time. Paste `schema.sql` and `seed.sql` separately.

**Step 3 — Dev branch.** No code. Neon console: branch `dev`, "Automatically delete" unticked. Point `TEST_DATABASE_URL` at `dev`.
- Done when: deleting ticket 1004 on `dev` leaves 3 tickets on `dev` and 4 on `production`.

### Phase 2 — The agent and its tools (Steps 4–9, 0:25–1:00)

**Step 4 — Model and empty agent.** `config.py`, `agents.py`.
- Read `MODEL` once at startup. Set `temperature=0`, `timeout`, `max_retries=2`.
- Done when: "Who are you?" returns the complaint-desk identity, and `grep -r "gemini\|google_genai"` finds only `.env.example`, `config.py` and the tests.
- Trap: `init_chat_model` must be called once, not per message.

**Step 5 — Read-only tools with safe SQL.** `db.py`, `tools.py`.
- `check_outage(area)` and `get_ticket_status(ticket_id)`. Parameterized queries only.
- Done when: the injection string `x'; drop table tickets; --` finds nothing and every table still exists (test: `test_sql_safety.py`).
- Trap: `%s` with psycopg. Never `f"..."`, `+` or `.format()` in SQL text.

**Step 6 — Runtime context.** `context.py`, `tools.py`.
- `DeskContext(customer_id, channel)`. `get_ticket_status` reads `runtime.context.customer_id`.
- Done when: `[t.args for t in tools]` shows no `customer_id`. Customer 3 asking about ticket 1003 gets "I can't find that ticket on your account". Customer 7 gets the real status.
- Trap: the tool must return a sentence for "not found", not raise.

**Step 7 — Dynamic prompt.** `prompts.py`.
- `@dynamic_prompt` adds the customer's name, plan, area, and any active outage. Field visits are 9 am to 9 pm. Outside those hours the prompt says "tomorrow morning", never "today". Current time comes from an injectable function so the test can fake 11 pm.
- Done when: customer 1 and customer 5 get different prompts (printed), and the 11 pm test promises a visit the next morning.

**Step 8 — Open one ticket, exactly once.** `tools.py`, `db.py`.
- `open_ticket(category, summary)`: find an active outage in the customer's area, link it, insert the ticket and its first event in **one transaction**. On `UniqueViolation`, return the existing open ticket number.
- The agent's final output is `DeskReply` (`response_format`) with `message`, `ticket_id`, `is_new`, `outage_eta`.
- Done when:
  - Customer 2 "My internet is down" opens one ticket linked to outage 1, and `outage_eta` matches the database.
  - Customer 1 gets 1001 with `is_new=False` and no new row.
  - Two `open_ticket` calls for one customer run with `asyncio.gather` leave exactly one new row (test: `test_tickets.py`).
- Traps:
  - After a unique violation, the transaction is aborted. Run the lookup in a **new** transaction.
  - "Check first in Python, then insert" is a race: two requests both see "no ticket" and both insert. The index is what stops this.
  - Use `psycopg.errors.UniqueViolation`, not a generic exception.

**Step 9 — Memory in Neon.** `memory.py`, `agents.py`.
- `PostgresSaver` on `DATABASE_URL`, `.setup()` once. `thread_id = f"customer-{id}-chat"`.
- Done when: open a ticket, stop the process, start it, ask "What was my ticket number?", and get the right number. Neon's Tables page shows `checkpoint*` tables next to the five app tables.
- Traps: `PostgresSaver` needs autocommit and `dict_row`. Follow the connector's current docs for the exact connection setup. `.setup()` is safe to run at every start, but only needed once.

### Phase 3 — Safety and control (Steps 10–12, 1:00–1:25)

**Step 10 — Guardrails.** `guardrails.py`, `agents.py`.
- `before_agent` with `can_jump_to=["end"]`: off-topic requests get a fixed reply with no model call. A word list is enough today.
- `PIIMiddleware("email", strategy="redact")`, plus a custom detector for CNICs (`\d{5}-\d{7}-\d`), masked before the model sees it.
- Done when: "Who won the cricket match?" returns no `usage_metadata`. A message with a CNIC and an email reaches the model masked (a `before_model` hook prints it, and `test_guardrails.py` checks it with a fake model).
- Trap: `can_jump_to` must be set on the decorator, or the jump is silently ignored.

**Step 11 — Credits with a human gate.** `tools.py`, `agents.py`.
- `issue_credit(ticket_id, amount)`: the ticket must belong to the customer (from context), `amount <= monthly_fee`, then insert into `credits` with `approved_by`. `HumanInTheLoopMiddleware` interrupts before the tool runs.
- Done when: approve adds exactly one `credits` row. Reject leaves the count unchanged. An amount above the fee is refused even when approved (test: `test_credits.py`).
- Trap: the interrupt re-runs the node from its first line. Keep database writes inside the tool, after approval.

**Step 12 — Limits and failures.** `agents.py`, `tools.py`.
- `ModelCallLimitMiddleware(run_limit=N, exit_behavior="end")`, and a `wrap_tool_call` hook that turns a `psycopg` error into a `ToolMessage` ("Our system is busy, please try again in a minute").
- Done when: a misspelled table name in one query gives a calm sentence, and the program keeps running. With `run_limit=1`, the run ends politely.

### Phase 4 — Graph and browser (Steps 13–15, 1:25–1:55)

**Step 13 — The triage graph.** `graph.py`.
- `StateGraph(MessagesState)` with `DeskContext` as context schema. `triage` returns `Command(goto=...)` from a structured `Route` model. Specialist agents are nodes. `status` is plain Python. `refuse` is a fixed reply.
- Done when: the Mermaid diagram prints, and the four demo-style messages reach fault, billing, status and refuse (a test checks each route).
- Trap: `triage` must return a `Command` typed with `Literal[...]` destinations, or LangGraph cannot draw the edges.

**Step 14 — Parallel checks.** `graph.py`. *(First to cut.)*
- `check_outage` and `check_tickets` run from `START`. Both write to `facts: Annotated[list[str], operator.add]`. `fault` waits for both (`add_edge([...], "fault")`).
- Done when: with a one-second sleep in each, the timings overlap. Removing the reducer makes LangGraph raise an error that you can explain.

**Step 15 — Chainlit.** `app.py`.
- `on_chat_start` asks for the phone number and looks it up in plain Python (no model). Store `customer_id` in `cl.user_session`. `on_message` builds `DeskContext` and `thread_id` from `cl.context.session.id`, then streams with `astream`.
- Use `AsyncPostgresSaver` here, because Chainlit is async.
- Done when: two browser windows, signed in as two customers, never see each other's tickets. Tokens stream. One conversation is one LangSmith trace (if tracing is on).
- Trap: a sync `invoke` inside the handler blocks every other user. Use `a...` methods only.

### Demo (1:55–2:00)

Run the five messages from the sheet, in order. Message 4 is the credit approval in the terminal, unless the buttons exist.

## 7. Test plan

- Run `uv run pytest` against `TEST_DATABASE_URL` (the `dev` branch). The test helper refuses to start if that URL equals `DATABASE_URL`.
- Use the fake chat model from `langchain_core` for guardrail and routing tests. These cost no quota.
- Run only one live model call per test session, to protect the free-tier quota.
- The demo is the only manual check. Everything else is a test you can rerun.

## 8. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Gemini free-tier rate limits (HTTP 429) | Demo stalls | `max_retries`, few live calls, the concurrency test avoids the model, a tested fallback reply |
| Model name is removed or renamed | Startup error | `MODEL` in `.env`; the error message names the replacement; check in Step 4 |
| Package versions differ from the guide (guide: LangChain 1.5.2, sheet: 1.6) | Import errors | Let `uv add` resolve, then check each guide API exists before using it |
| Neon compute sleeps after idle | First query is slow | Run `check_db.py` before class |
| Connection strings leak into git or logs | Secret exposure | `.env` is gitignored; `check_db.py` never prints the URL; tests never print `.env` |
| Behaviour differs between `dev` and `production` | Confusing demo | Demo runs on `dev`, as in Step 3 |
| Time runs out | Missing steps | Cut list in the sheet, in order: 14, 3, 7. Never 8 or 11. |

## 9. Skills and sub-agents

- **Neon skills** are installed in `.claude/skills/` (`neon`, `neon-postgres`, and five others). `neon-postgres` covers branches and connection strings. The others (auth, functions, realtime, object storage, AI gateway) are not needed by this project, and I will not use them.
- **Project skill `complaint-desk-step`** (`.claude/skills/complaint-desk-step/SKILL.md`) makes each step follow the same routine: read the step, write the check first, build, run the check, commit with the step number.
- **Sub-agents:** not used. The project is small, and each step depends on the one before it. An extra agent would add cost without saving time.

## 10. What I did in this session and what is next

Done:

- Read the uploaded guide (all 3,045 lines) and the task sheet (15 pages).
- Converted the PDF to Markdown: `docs/project-brief.md`.
- Installed Neon's agent skills with `npx neon@latest skills -y` and committed them.
- Wrote this plan, `CLAUDE.md`, the step skill and the human guide.

Not done (on purpose, per your request):

- No application code. Phase 1 starts after you have a Neon project and a Gemini key.

You need to do before Phase 1:

1. Create the Neon project and copy the direct connection string.
2. Create the Gemini API key in AI Studio.
3. Send me both values through `.env`, never in chat. I will not print them.
