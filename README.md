# Complaint Desk

A chat assistant for **Sukoon Fiber**, a fictional internet provider. It checks for a known outage before opening anything, opens exactly one ticket per customer per category, answers status questions from the database, and never gives a bill credit without a staff member's approval.

Built with LangChain 1.x, LangGraph 1.x, Neon Postgres and Chainlit. Model: Google Gemini (free API key).

> Sample data only. Every name, phone number, CNIC and company is made up.

## Setup

You need Python 3.13+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone -b claude/complaint-desk-plan https://github.com/marsalans/isp-complaint-desk.git
cd isp-complaint-desk
cp .env.example .env     # then fill in the values below
uv sync
```

### Environment variables (`.env`)

| Name | What it is | Where to get it |
|---|---|---|
| `DATABASE_URL` | Neon connection string, **direct** (pooling off) | Neon console, project → Connect |
| `TEST_DATABASE_URL` | Connection string for the `dev` branch (tests only) | Neon console, branch `dev` → Connect |
| `NEON_API_KEY` | Neon API key (only for the Neon CLI) | Neon console → Settings → API keys |
| `GEMINI_API_KEY` | Gemini API key | Google AI Studio → API keys |
| `MODEL` | Model name, for example `google_genai:gemini-3.5-flash-lite` | Check the current name in AI Studio |

`.env` is gitignored. Never commit it or paste its values into chat. The app stops with one clear sentence if a required value is missing.

## Database

The schema and sample data are in `schema.sql` and `seed.sql`. Run them once on a fresh branch, in this order:

1. `schema.sql`: five tables plus the rule `one_open_ticket_per_category`. The database allows only one unresolved ticket per customer per category.
2. `seed.sql`: 8 customers, 2 outages, 4 tickets, 6 ticket events, no credits.

Test data lives on the `dev` branch. Tests refuse to run if `TEST_DATABASE_URL` equals `DATABASE_URL`.

## Run it

Check the database connection:

```bash
uv run python -m scripts.check_db
uv run python -m scripts.counts
```

Start the chat app in the browser:

```bash
uv run chainlit run app.py -w
```

Open http://localhost:8000. The desk asks for a registered phone number, for example `0300-0000102`. Customers 1 to 8 are in the seed data.

## Tests

```bash
uv run pytest -m "not live"   # offline: fake model, no database needed
uv run pytest -m live         # needs DATABASE_URL / TEST_DATABASE_URL and Gemini access
```

The offline tests cover the guardrails, the approval gate, call limits, routing, the parallel checks and phone parsing. The live tests cover the database, the ticket rule under simultaneous requests, the memory restart, and the credit cap.

## Project layout

```
app.py                  Chainlit chat UI (Step 15)
desk/
  config.py             .env settings and clear missing-value errors (Step 1)
  db.py                 database connections (Step 1)
  context.py            DeskContext: the customer, set per session (Step 6)
  tools.py              check_outage, get_ticket_status, open_ticket, issue_credit (Steps 5, 6, 8, 11)
  prompts.py            per-customer system prompt and visit hours (Step 7)
  tickets.py            one ticket per customer per category (Step 8)
  memory.py             Postgres checkpointer, one thread per customer (Step 9)
  guardrails.py         off-topic refusal, email and CNIC masking (Step 10)
  credits.py            credit checks and writes (Step 11)
  limits.py             call limit and calm database errors (Step 12)
  agents.py             model, fault and billing agents, reply schema (Steps 4, 8, 11)
  graph.py              triage graph, parallel checks, status and refuse nodes (Steps 13, 14)
  web.py                phone lookup and the shared async graph (Step 15)
scripts/                check_db.py and counts.py (Steps 1, 2)
tests/                  offline and live tests
schema.sql, seed.sql    database schema and sample data (Step 2)
docs/                   plan, brief, and the human guide for presenting the project
CLAUDE.md               rules for the coding agent
```

## Status

All 15 build steps are written. The offline tests pass. The live tests and the five-message demo still need a run on a machine that can reach Neon and the Gemini API. See `docs/PLAN.md` for the plan and `docs/HUMAN-GUIDE.md` for an explanation of the design.

## Design in one minute

- **The database enforces the rule.** A partial unique index stops two tickets in one category, even for simultaneous requests.
- **The model never picks the customer.** The customer ID comes from the session and reaches tools as runtime context. No tool takes a `customer_id` argument.
- **Money needs two checks.** A staff member approves each credit (human-in-the-loop), and the tool refuses any amount above one month's fee.
- **Refusals cost nothing.** Off-topic messages are caught before any model call.

## The problem

Sukoon Fiber's customers in Karachi, Lahore and Islamabad complain by chat, and three things go wrong every week:

1. **One fault, hundreds of tickets.** When a cable is cut, every customer in that area reports it, and each message opens a new ticket. The real fault gets buried.
2. **Nobody knows the status.** Customers ask "what happened to my complaint?" and wait hours for a person to look it up.
3. **Money is promised by mood.** Some staff give a bill credit and some don't, and nobody records why.

The Complaint Desk fixes all three. Its theme: **one fault, one ticket, and no money without a human.**

## What you use

| Tool | Its job in this project |
|---|---|
| LangChain | Agents, tools, runtime context, middleware and structured output |
| LangGraph | The triage graph, handoffs with `Command`, parallel nodes and memory |
| Neon | Serverless Postgres: customers, outages, tickets, credits and every conversation |
| Chainlit | The chat window in the browser |

## The data

The database has five tables:

- `customers`: who they are, where they live, and what they pay.
- `outages`: known faults by area, with an ETA.
- `tickets`: complaints. Ticket numbers start at 1001.
- `ticket_events`: the history of each ticket.
- `credits`: every bill credit, and who approved it.

The rule that matters most is the index `one_open_ticket_per_category`. It lets a customer hold one unresolved ticket per category, and Postgres enforces it, so two simultaneous requests cannot create two tickets.

The seed data gives you one active outage in Gulshan-e-Iqbal (ETA three hours from load time), one resolved outage in G-11, tickets 1001 to 1004, and no credits yet. Customer 1 already has an open no-internet ticket (1001). Ticket 1003 belongs to customer 7.

## Non-functional requirements

| ID | Requirement | How this project meets it |
|---|---|---|
| NFR-1 | Secrets | Keys and `DATABASE_URL` live only in `.env`, which is gitignored. A missing value stops the app with one sentence. |
| NFR-2 | Safe SQL | Every query with a value uses `%s` parameters. A static test fails if app code builds SQL from strings. |
| NFR-3 | Truth | Ticket numbers, statuses, ETAs and credit amounts come from database rows, never from the model's memory. |
| NFR-4 | Ownership | A customer can read or change only their own tickets. `customer_id` comes from runtime context, never from a tool argument. |
| NFR-5 | Failure | A tool that meets bad input or a database error returns a sentence. A traceback in front of a customer is a defect. |
| NFR-6 | Privacy | Sample data only. CNICs and emails are masked before the model sees them. |
| NFR-7 | Progress | One commit per step, numbered. |

## Definition of done

Each requirement is listed with how it is shown. The status column says what has been checked so far.

| Requirement | How it is shown | Status |
|---|---|---|
| One fault, one ticket | The same complaint twice, and two at once: one row each time | Offline test passes. The live concurrency test runs on your PC. |
| Outage first | A Gulshan-e-Iqbal customer gets the database ETA, not a technician promise | Built. Live check on your PC. |
| Own tickets only | Customer 3 can't read ticket 1003 | SQL verified on `dev`. Live test on your PC. |
| Safe SQL | The injection string finds nothing, and no SQL is built from strings | Static test passes. Live test on your PC. |
| No money without a human | Approve adds one `credits` row; reject adds none | Offline test passes. |
| Credit cap | An amount above the monthly fee is refused | Built. Live check on your PC. |
| Personal data masked | The printed model input shows a masked CNIC and email | Offline test passes. |
| Off-topic costs nothing | No `usage_metadata` on a refused request | Offline test passes. |
| Memory survives a restart | The ticket number is recalled after a restart | Built. Live check on your PC. |
| Status without a model | The `status` node answers with no model call | Built. Check on your PC. |
| Branch isolation | `dev` and `production` show different counts | Verified: `dev` has 3 tickets, `production` has 4. |
| Two windows, two customers | No shared tickets or history | Built. Browser check on your PC. |

## The demo

Run these five messages in the chat, in order. Each message comes from a different phone number, as shown.

| # | Phone | Message | What must happen |
|---|---|---|---|
| 1 | 0300-0000102 | "My internet stopped working an hour ago." | New ticket, linked to the outage. ETA from the database. |
| 2 | 0300-0000102 | "Hello? Still no internet!" | The same ticket number. No new row. |
| 3 | 0300-0000107 | "Any update on my billing complaint?" | Answered by `status` with ticket 1003. |
| 4 | 0300-0000107 | "I was charged twice. Please credit one month." | Pauses for staff approval in the terminal. |
| 5 | 0300-0000105 | "Tell me a joke about cricket." | The fixed refusal. |

Messages 1, 2, 3 and 5 run in the browser. Message 4 is approved in the terminal, since approval buttons are not built.

## Defending your work

The eight questions a reviewer may ask, with short answers, are in `docs/HUMAN-GUIDE.md`. Read that file before a presentation.

## If you finish early (not built)

- Approve and reject buttons for credits in Chainlit.
- A billing explainer agent that reads the customer's plan.
- Time travel: replay a conversation from before triage with a changed message.
- Outage detection: three tickets in one area within 30 minutes proposes an outage for an engineer to confirm.
- The agent loop built by hand, with `bind_tools`, `ToolNode` and `tools_condition`.
- Roman Urdu replies when the customer writes in Roman Urdu.
