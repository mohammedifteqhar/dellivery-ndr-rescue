# Architecture

## Diagram
```
TMS sandbox ──poll (paginated, throttled)──┐
     ▲                                     ▼
     │ idempotent write-back        Conversation engine
     │ (verify-by-reading)          (state machine, confirm-first)
     │                                     │
Customer ◀── WhatsApp-style web chat ──────┤
Ops desk ◀── Ops console (/ops) ───────────┘
                    │
                 SQLite (conversations, messages, timeline)
Eval tests ── POST /api/eval/conversations[/{id}/messages] (ENABLE_EVAL=1)
```

## Components
- `app/agent.py` — deterministic multilingual agent: language detection
  (English / Hinglish / Hindi script / Tamil), templates per failure reason,
  parsers for day, slot, address, landmark, pincode, prepaid, refusal,
  abuse, discount requests, off-topic and STOP. No external LLM, so no
  customer PII leaves the service and behaviour is reproducible.
- `app/engine.py` — conversation state machine. A structured outcome is
  always confirmed back to the customer before write-back (STOP opt-out is
  immediate). Partial outcomes (day without slot, bad pincode, missing
  landmark) ask one follow-up question. One reminder, then ops handoff.
  Human takeover stops auto-replies (STOP still honoured).
- `app/tms.py` — TMS client: client-side rate limiting under 30 req/min,
  retries with exponential backoff on 429 (Retry-After) and 5xx, pagination,
  deterministic `Idempotency-Key` = hash(AWB + action + payload). After a
  lost response it reads the shipment back and checks status/timeline
  before retrying with the same key, so a successful write is never doubled.
- `app/store.py` — SQLite persistence and PII masking for logs/timeline.
- `app/main.py` — FastAPI routes: chat UI `/`, ops console `/ops`, health,
  demo chat, ops APIs, TMS poll + webhook receiver, eval hooks.

## Data model
- `conversations`: id, AWB, NDR id, brand, reason, language, city, customer
  name, status (open/resolved/rto/opted_out/closed/handed_to_ops), pending
  outcome (JSON), outcome, takeover flag, reminder flag, timestamps.
- `messages`: conversation id, sender (agent/customer/ops), text, time.
- `timeline`: AWB, conversation id, event, masked detail, time — the
  per-shipment audit trail (started, write-backs, reminder, takeover).

## Trade-offs
- **Rules over LLM**: predictable, free, private, testable on the 300 samples
  (100% outcome accuracy). Cost: unusual phrasing falls back to a polite
  redirect + ops handoff instead of free-form understanding. An LLM could
  later classify only PII-masked intent, behind the same state machine.
- **Confirm before write**: one extra customer turn, but prevents wrong
  reschedules (the walkthrough scenario) and matches the sample gold flow.
- **Polling over webhooks**: webhooks drop events; polling is the source of
  truth, webhook endpoint kept as a hint.
- **SQLite**: zero-config on Render free tier; data resets on redeploy.
  Postgres is the production step; the store layer isolates that change.
- **Sunday handling**: never book Sunday; propose next working day inside
  the +3-day window and confirm again with the customer.

## Safety
PII masked in logs (phone, keys); no phone/address sent to any third-party
AI; agent never promises refunds, discounts or free delivery; STOP writes
opt-out immediately and the customer is never messaged again; abuse closes
politely with no write-back; exactly one reminder.
