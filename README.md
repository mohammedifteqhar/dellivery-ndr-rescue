# Dellivery NDR Rescue

AI agent that rescues failed COD deliveries (NDRs) on a WhatsApp-style chat
in the customer's language (English, Hinglish, Hindi, Tamil), fixes the
problem (new slot, corrected address, switch to prepaid, or confirmed
return), writes the outcome back to the TMS idempotently, and gives the ops
desk a live console with human takeover and rescued-% metrics.

Built for India AI Open Round 2 (Forward Deployed Engineer · Build).

## Run locally
```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env        # fill TMS_API_KEY (see below)
set -a; source .env; set +a
.venv/bin/uvicorn app.main:app --reload --port 8000
```
- Customer chat (demo): http://localhost:8000/
- Ops console: http://localhost:8000/ops
- Health: http://localhost:8000/health

Get a TMS sandbox key:
```bash
curl -X POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants \
  -H 'Content-Type: application/json' -d '{"name":"your-name"}'
```

## Test logins
No login is needed for the demo. The chat page has three demo shipments
(Hinglish unreachable, English address issue, Tamil cash-not-ready).
Ops console is open in this pilot build; add auth before real customer data.

## Eval hooks (ENABLE_EVAL=1)
- `POST /api/eval/conversations` with `{"awb", "tms_api_key"}` →
  `{"conversation_id", "messages": [{"text"}]}`
- `POST /api/eval/conversations/{id}/messages` with `{"text"}` →
  `{"messages": [{"text"}]}` after acting, including TMS write-back.

## Tests and eval harness
```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest tests -q
.venv/bin/python scripts/eval_harness.py   # 300 sample conversations
```
Eval harness result: **300/300 outcome accuracy**, est. ₹3.28 per rescued
shipment at ₹2 per conversation (configurable via
`COST_PER_CONVERSATION_INR`).

## Feature status
- [x] M1 Discovery note: `docs/discovery.md`
- [x] M2 TMS client: retries/backoff, rate limiting, pagination, idempotent
      write-backs with verify-by-reading after lost responses
- [x] M3 Multilingual conversation agent, confirm-first structured outcomes,
      one reminder, polite close on refusal/abuse
- [x] M4 Write-back (re-attempt, address, prepaid, RTO, opt-out) + timeline
- [x] M5 Ops console: filters, conversation view, human takeover, metrics
- [x] M6 Safety: PII masking, no refund/discount promises, STOP opt-out
- [x] G1 Eval harness on 300 samples + ₹ cost per rescued shipment
- [x] G2 Per-brand config structure (`BRAND_CONFIG` in `app/engine.py`)
- [x] Bonus: pincode serviceability check before address write-back;
      Hindi and Tamil script replies
- [ ] Bonus not done: outbound voice calls

## Deploy (Render)
`render.yaml` is included. Set `TMS_API_KEY` in the Render dashboard,
keep `ENABLE_EVAL=1`, deploy, then verify `/health`, `/` and `/ops`
in an incognito window. Live link must stay up until 31 Jan 2027.

## AI usage log
- Deterministic rule-based agent at runtime: no external LLM, no customer
  PII sent to any AI service.
- AI coding assistant used during development for scaffolding, parser
  patterns from the pilot sample conversations, tests and docs. All flows
  reviewed and tested locally (pytest + 300-sample eval harness + live TMS
  sandbox end-to-end).
