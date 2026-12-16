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
