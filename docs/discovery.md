# Discovery note: Dellivery NDR Rescue (M1)

## Users
- **Customers** who missed a COD delivery: unreachable, wrong address, cash
  not ready, refused, or asked to come later. They reply in English, Hinglish
  (Roman Hindi, north), Hindi script (older customers in UP/Bihar) and Tamil.
  Some are angry or abusive; some say they never ordered.
- **NDR desk (40 people, Gurugram)**: today calls from a spreadsheet, reaches
  ~35%, usually after the shipment is already marked for return.
- **Ops head / brands**: care about RTO rate and cost; brands leave over RTOs.
- **Couriers**: penalised if a re-attempt is double-booked.

## Today's process and pain
18% of COD shipments fail the first attempt (NDR). Manual calling is slow,
late and language-limited. Each RTO costs the brand ₹150–200 in two-way
freight. The TMS is legacy: 30 requests/minute, paginated, random 500s,
webhooks that drop events, and writes that can succeed while the response
is lost.

## Success metrics
- RTO rate on pilot brands: **31% → below 24%** in 4 weeks.
- Re-attempt success rate: **above 70%**.
- Median time to resolve: **under 2 hours**; first contact within 30 minutes
  of the failed attempt.
- Contact rate vs today's 35% phone reach; rescued % of contacted NDRs.
- Cost per rescued shipment: target **under ₹10** (finance story threshold).

## Scope (pilot)
1. Poll TMS NDR feed (webhook as a hint only), start a WhatsApp-style chat in
   the customer's language, per failure reason.
2. Collect a structured outcome: new slot (today to +3 days, no Sunday,
   morning/afternoon/evening), corrected address with landmark + 6-digit
   pincode checked for serviceability, switch to prepaid, or confirmed RTO.
3. Confirm the outcome back to the customer before any write-back.
4. Idempotent TMS write-backs with retries/backoff and verify-by-reading;
   per-shipment timeline.
5. Ops console: live list + filters, conversation view, human takeover,
   metrics (contacted, resolved, rescued %, time to resolve, ₹/rescued).
6. Safety: PII masked in logs, no third-party LLM sees phone/address, never
   promise refunds/discounts/free delivery, STOP = immediate opt-out, one
   reminder only, then hand to ops; close politely on abuse.

## Non-scope
Real WhatsApp Business API onboarding, voice calls (bonus only), payment
collection itself (TMS sends the link), courier routing, brand billing,
changing TMS data model, promising delivery guarantees.

## Risks and mitigations
- **Double-booked re-attempt** → deterministic Idempotency-Key per
  AWB+action+payload; after a lost response, read the shipment timeline
  before any retry.
- **TMS rate limit / 500s** → client-side throttle under 30/min, honour
  Retry-After, exponential backoff, pagination.
- **Wrong pincode** (very common) → reject non-6-digit pincodes, check
  serviceability endpoint before writing, ask the customer to correct.
- **Language/abuse/refusal edge cases** → deterministic multilingual agent
  tested on the 300 sample conversations; abuse closes politely with no
  write-back; insisted refusal becomes RTO, never argue.
- **Legal/brand promises** → no refund/discount language anywhere; STOP
  honoured immediately and permanently; PII masked in logs.
- **Sunday / out-of-window slots** → never booked; agent proposes the next
  working day inside the +3-day window and confirms again.

## Week 1 of a real rollout: what I would measure
Contact rate within 30 minutes, reply rate by language and reason, rescued %
by reason, re-attempt success, RTO rate vs control brands, median resolve
time, write-back failure/duplicate rate, opt-out and abuse rates, human
takeover rate, and ₹ cost per rescued shipment.
