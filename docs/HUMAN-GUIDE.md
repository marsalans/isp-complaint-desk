# Complaint Desk: guide for explaining the project

Use this to explain the project to a teacher or reviewer. The task sheet says you must be able to explain every line the coding agent writes. Read section 1 aloud, then be ready for section 6.

## 1. The one-minute pitch

Sukoon Fiber is a fictional internet provider. Customers complain by chat, and three things go wrong each week:

1. **One fault, many tickets.** One cut cable creates a new ticket for every customer who writes in.
2. **Nobody knows the status.** Customers wait hours for a person to look up their complaint.
3. **Money is promised by mood.** Some staff give bill credits and some do not, and nothing records why.

The Complaint Desk is a chat assistant that:

- knows who the customer is, from their phone number;
- checks for a known outage before it opens anything;
- opens or reuses exactly one ticket per customer per category, enforced by the database;
- answers status questions from the database;
- never gives a credit without a staff member's approval, and never above one month's fee.

Its theme: **one fault, one ticket, and no money without a human.**

## 2. What is built from what

| Part | Tool | Job |
|---|---|---|
| Database | Neon Postgres | Customers, outages, tickets, events, credits, and the conversation memory |
| Agent loop | LangChain `create_agent` | The model, its tools, its prompt, its structured answer |
| Graph | LangGraph | Triage routes a message to one specialist; parallel checks; a pause for approval |
| Chat window | Chainlit | Browser chat with streaming |
| Model | Google Gemini (free key) | Reads messages, writes replies, picks routes |

## 3. The five ideas to be able to explain

1. **The database enforces the rule, not Python.** `one_open_ticket_per_category` is a partial unique index. Two requests at the same moment cannot create two tickets. A Python `if` check would lose that race: both requests read "no ticket", and both insert.
2. **The model never chooses whose data it sees.** `customer_id` comes from the session, through `DeskContext`, and reaches tools through `ToolRuntime`. No tool has a `customer_id` argument, so the model cannot ask for someone else's ticket.
3. **The model never invents facts.** Ticket numbers, statuses, ETAs and credit amounts come from database rows. The final answer is a typed `DeskReply`, not free text.
4. **Money needs two checks.** A human approves the credit (`HumanInTheLoopMiddleware` pauses before the tool runs). The tool also refuses an amount above `monthly_fee`, even when approved.
5. **Refusals cost nothing.** Off-topic messages are caught by a plain-Python check before any model call, so no tokens are billed.

## 4. The graph, in words

- **triage** (a model with structured output) reads the message and returns one route. It writes no reply.
- **fault** (an agent) handles outages and new faults. It can read the outage check and the customer's tickets, and open one ticket.
- **billing** (an agent) handles bills and credits. Its credit tool waits for staff approval.
- **status** (plain Python, no model) lists the customer's unresolved tickets from the database.
- **refuse** (plain Python) returns a fixed polite reply.
- **check_outage** and **check_tickets** run at the same time before **fault**. Each adds what it found to a shared list, and **fault** starts only after both finish.

## 5. Demo script (five messages, in order)

| # | Phone | Message | What should happen |
|---|---|---|---|
| 1 | 0300-0000102 | "My internet stopped working an hour ago." | New ticket linked to the Gulshan-e-Iqbal outage. ETA comes from the database. |
| 2 | 0300-0000102 | "Hello? Still no internet!" | The same ticket number. No new row. |
| 3 | 0300-0000107 | "Any update on my billing complaint?" | `status` answers with ticket 1003. |
| 4 | 0300-0000107 | "I was charged twice. Please credit one month." | Pauses for staff approval. Approve adds one credit row. |
| 5 | 0300-0000105 | "Tell me a joke about cricket." | The fixed refusal. No model call. |

If someone asks what to show for message 4 when it is rejected: the credit count stays the same, and the customer is told a person will review the request.

## 6. Questions you should be ready for

Answers are short, so you can say them in your own words.

1. **Customer 1 says "no internet" three times in one minute. Walk through what happens.**
   The first message opens ticket 1001 or finds it. Each later message goes through triage, then fault, then `open_ticket`. The tool looks for an active outage in the customer's area, then tries to insert a ticket in one transaction. Postgres rejects the second insert with a unique violation. The tool catches it, looks up the existing open ticket, and returns its number with `is_new=False`. No second row is created.

2. **Why is "one open ticket per category" a database index and not an `if` in your tool?**
   Because two requests can run at the same moment. Both would see "no ticket" in Python, and both would insert. The unique index is checked by the database inside the insert, so only one succeeds.

3. **Where does `customer_id` come from on every run, and what stops the model reading someone else's ticket?**
   It comes from the session (the phone number looked up at chat start) and is passed as `DeskContext` on every run. Tools read it from `runtime.context`. The tool schema has no `customer_id` field, so the model cannot pass one. Printing `tool.args` shows this.

4. **Your credit tool checks the cap, and a human approves. Why do you need both?**
   The human can make a mistake or be pressured. The cap is a rule that must always hold, so the code enforces it too. The approval is a decision that only a person should make. Each check covers the other's gap.

5. **The `status` node uses no model. What does the Desk gain, and what does it lose?**
   It gains speed, zero cost, and no chance of the model making up a status. It loses flexibility: it cannot answer a question phrased in an unusual way, or combine status with advice. For a fixed question, that trade is right.

6. **What is stored in the checkpoint tables, and what goes wrong if two customers share one `thread_id`?**
   The checkpoint tables hold each conversation's saved state (messages and graph position) under a `thread_id`. If two customers share one, they read and write the same messages, so one customer can see the other's conversation and tickets. That is why the thread id is built from the customer id and the chat.

7. **The guardrail (Step 10) and the `refuse` route both turn away off-topic messages. Which runs first, which costs a model call, and would you keep both?**
   The plain-Python keyword check runs first, inside triage, and costs nothing. The triage model call happens only if it passes, and the `refuse` route catches anything triage labels off-topic. The guardrail in the agents is a second layer. I would keep both: the cheap check saves money, and the model route catches phrasing the word list misses.

8. **Why does this project use Neon's direct connection instead of the pooled one?**
   The LangGraph checkpointer and schema setup need session features (prepared statements, and the `.setup()` table changes) that a transaction-mode pooler can break. The class uses direct for reliability. Pooling is a production optimization you can add later.

## 7. Things to say honestly

- The model is Gemini, on a free key. Free quotas limit how many calls you can make in a minute, so the tests use a fake model, and the concurrency test calls the database path without the model.
- The data is fictional. No real customer data is in the database, the prompts or the screenshots.
- Anything you could not explain, you did not finish. Say so and say what you would check.

## 8. Glossary

- **Agent:** a model running a loop, where it can call tools and read their results until it has an answer.
- **Tool:** a Python function the model can call. Its name, docstring and type hints are what the model sees.
- **Runtime context:** data the tools can read but the model never sees.
- **Middleware:** code that runs around the agent loop (guardrails, limits, approvals).
- **Checkpointer:** saves graph or agent state under a `thread_id`, so conversations survive a restart.
- **Interrupt:** a point where the graph stops and waits for a person's decision.
- **Structured output:** the model's answer is checked against a schema, so code can rely on its fields.
- **Partial unique index:** a database rule that applies only to rows matching a condition (here, tickets that are not resolved).
- **Neon branch:** a copy of the database. `dev` is for class work and tests, `production` holds the real demo data.
