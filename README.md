# Dellivery NDR Rescue

**Live demo:** https://dellivery-ndr-rescue-gbvm.onrender.com  
**Ops console:** https://dellivery-ndr-rescue-gbvm.onrender.com/ops  
**Health check:** https://dellivery-ndr-rescue-gbvm.onrender.com/health

AI agent that rescues failed cash-on-delivery deliveries through a WhatsApp-style customer chat.

When a COD parcel cannot be delivered, Dellivery contacts the customer in English, Hinglish, Hindi or Tamil, understands the problem, confirms the solution with the customer, and only then updates the transport management system.

Built for **India AI Open Round 2, Forward Deployed Engineer Build**.

## Problem

Failed COD deliveries create return-to-origin shipments, extra logistics cost and lost sales. Many failures are fixable: customer was unreachable, address was incomplete, cash was not ready, customer wanted another slot, or customer refused the order.

Dellivery turns each failed delivery into a guided conversation and a structured operational outcome.

## What it does

- Receives failed-delivery events from the TMS
- Chats with the customer in English, Hinglish, Hindi or Tamil
- Understands unreachable customer, address issue, cash not ready, future delivery request and refusal
- Confirms the proposed fix before writing anything back
- Writes the final outcome to the TMS:
  - Re-attempt in a new delivery slot
  - Corrected address
  - Switch from COD to prepaid
  - Confirmed return to origin
  - STOP opt-out
- Gives the operations team a live console with filters, conversation history, timeline, human takeover and rescued-delivery metrics

## Safety by design

- Customer confirmation is required before operational write-back
- STOP opt-out is respected immediately
- Phone numbers and private details are masked in operational views
- No refund, discount or delivery promise is made without system confirmation
- TMS writes use idempotency keys to prevent duplicate updates
- Lost TMS responses are verified by reading the shipment again before retrying
- Unclear or abusive conversations can be handed to a human operator

## Architecture

```text
TMS NDR event
      |
      v
Conversation engine
      |
      +--> Language and intent detection
      +--> Customer confirmation
      +--> Structured outcome
      |
      v
Idempotent TMS write-back
      |
      v
Ops console, timeline and metrics
