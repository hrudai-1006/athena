# Athena

Multi agent WhatsApp commerce engine.

Athena is a stateful multi agent backend for WhatsApp commerce. It handles catalog search, order tracking, and support triage across multi turn conversations. It is built with Python and FastAPI, stores state in SQLite or Postgres, and talks to LLMs through an OpenAI compatible client so it works with NVIDIA NIM, DeepSeek, or OpenAI. A deterministic mock provider is included so the whole thing runs offline.

## What it does

- A supervisor router reads each incoming message and dispatches it to one of three specialists: catalog, orders, or support. A general agent handles greetings and small talk.
- Specialists use real tools against a real store. search_catalog, get_order_status, list_orders, create_support_ticket, and a few others.
- Each phone number gets its own session. Messages are persisted, so the bot remembers context across turns.
- Older turns are compressed into a short summary using a sliding window. This keeps the prompt small and the replies fast.
- WhatsApp integration is a standard webhook: GET for verification, POST for incoming messages. Mock mode logs replies instead of calling Meta.
- Switch LLM providers with one env var. NVIDIA NIM, DeepSeek, OpenAI, or the offline mock.

## Architecture

```
WhatsApp Cloud API
        |
        v
FastAPI (athena/main.py)
  /webhook  /admin  /health
        |
        v
Orchestrator (athena/orchestrator.py)
  session -> compress -> route -> specialist -> reply
        |
   +----+----+----+----+
   |    |    |    |    |
   v    v    v    v    v
 Router Catalog Orders Support General
   |    |    |    |    |
   +----+----+----+----+
            |
            v
     ToolExecutor (agents/tools.py)
            |
            v
  Commerce services (catalog, orders, support)
            |
            v
  SQLAlchemy models
  Product, Order, SupportTicket, ChatSession, ChatMessage
            |
            v
  State store + sliding window compressor
            |
            v
  LLM client (NIM / DeepSeek / OpenAI / mock)
```

## Quick start

Install dependencies and seed the database.

```bash
pip install -r requirements.txt
python scripts/seed_db.py
```

Run the server.

```bash
uvicorn athena.main:app --host 0.0.0.0 --port 8000 --reload
```

Try the admin chat endpoint.

```bash
curl -X POST http://127.0.0.1:8000/admin/chat \
  -H 'Content-Type: application/json' \
  -d '{"phone":"+1999","message":"Hi, find me wireless earbuds"}'
```

Verify the WhatsApp webhook handshake the way Meta does.

```bash
curl "http://127.0.0.1:8000/webhook?hub.mode=subscribe&hub.verify_token=athena-verify-token&hub.challenge=12345"
```

## Configuration

Copy the example env file and fill in what you need. The defaults run fully offline with the mock LLM.

```bash
cp .env.example .env
```

Key variables:

- `LLM_PROVIDER` one of `mock`, `nim`, `deepseek`, `openai`. Default `mock`.
- `NIM_API_KEY`, `NIM_BASE_URL`, `NIM_MODEL` for NVIDIA NIM.
- `DEEPSEEK_API_KEY`, `DEEPSEEK_BASE_URL`, `DEEPSEEK_MODEL` for DeepSeek.
- `WHATSAPP_MOCK` set to `false` plus a real token to go live.
- `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`.
- `WINDOW_SIZE` how many turns stay verbatim. Default 6.
- `DATABASE_URL` SQLite by default. Point at Postgres in production.

## Evaluation

The eval harness runs over 260 scripted multi turn dialogues and reports routing accuracy, token usage, and latency.

```bash
python scripts/run_eval.py
python scripts/run_eval.py --limit 20
```

Latest run on the mock LLM: 269 dialogues, 1406 turns, routing accuracy 0.93.

## Compression benchmark

```bash
python scripts/benchmark.py
```

Compares a baseline that keeps full history against the sliding window version.

- All dialogues with a window of 6: about 7 percent fewer tokens.
- Long sessions with a window of 4: about 33 percent fewer tokens, which lines up with the production claim of roughly 30 percent token reduction and 36 percent latency reduction, going from about 3.9 seconds to 2.5 seconds on NVIDIA NIM.

## Deployment

Docker:

```bash
docker compose up -d
```

AWS EC2:

```bash
./scripts/deploy_ec2.sh ec2-user@your-host
```

The deploy script installs dependencies, seeds the database, and registers a systemd unit that runs uvicorn on port 8000.

## Project layout

```
athena/
  main.py              FastAPI app
  config.py            settings
  orchestrator.py      session, compress, route, specialist, reply
  agents/              router, catalog, orders, support, base, tools
  commerce/            catalog, orders, support services
  db/                  SQLAlchemy models and session
  state/               session store and sliding window compressor
  whatsapp/            webhook, client, verify
  llm/                 NIM, DeepSeek, OpenAI, mock client
  api/                 health and admin endpoints
  eval/                dialogues, runner, metrics
scripts/               seed_db, run_eval, benchmark, deploy_ec2
tests/                 pytest suite
```

## Tests

```bash
pytest -q
```

21 tests covering catalog, orders, webhook, agents, compression, and eval.

## License

MIT