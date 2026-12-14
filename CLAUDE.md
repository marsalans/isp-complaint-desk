# Complaint Desk: rules for the coding agent

Read `docs/PLAN.md` and `docs/project-brief.md` before changing code.

## Scope
- Build only the 15 steps in the brief, in order. Each step starts with `step N:` in its commit message.
- Use LangChain 1.x and LangGraph 1.x: `create_agent`, `init_chat_model`, `StateGraph`, `Command`. Do not use `AgentExecutor`, `LLMChain`, `initialize_agent` or `create_react_agent`.
- Check installed package versions and confirm each API exists before using it.

## Model and keys
- The model comes from `MODEL` in `.env` (Gemini, `google_genai:...`). Do not hard-code a model name anywhere else.
- No OpenAI or Anthropic keys. Do not add those providers.
- Never print, log or commit `.env`, `DATABASE_URL` or any key. `.env` is gitignored.

## Database
- Every SQL statement that has a value uses `%s` parameters. Never build SQL with f-strings, `+` or `.format()`.
- Tests run only against `TEST_DATABASE_URL` (the `dev` branch). Never run tests against production.
- Business rules live in the database: one open ticket per customer per category, `amount > 0`, status values.

## Customer data
- `customer_id` comes from `DeskContext` only. No tool takes `customer_id` as an argument.
- Sample data only. Mask CNIC numbers and email addresses before they reach the model.

## Tools and errors
- A tool returns a sentence for bad input, not found, or a database error. Never let a traceback reach the customer.
- Credits: a human approves through `HumanInTheLoopMiddleware`, and the tool also refuses amounts above `monthly_fee`.

## Tests
- Turn each "Done when" check into a pytest test where code can check it.
- Use a fake chat model for routing and guardrail tests. Live model calls are rare, to protect the free quota.

## Git
- One commit per step. Do not put model names in commit messages.
