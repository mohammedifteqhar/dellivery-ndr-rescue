"""Conversation engine: one customer message in, agent replies out.
Write-backs happen only after the customer confirms the structured outcome
(except STOP opt-out, which is immediate)."""
import json, logging, time
from datetime import date
from . import agent, store
from .tms import TMSClient

log = logging.getLogger("engine")

# G2: per-brand config (tone / allowed actions / languages)
BRAND_CONFIG = {
    "default": {"tone": "polite", "languages": ["en", "hinglish", "hi", "ta"],
                "allowed_actions": ["reattempt", "address", "prepaid", "rto", "opt_out"]},
}

def _client(conv):
    return TMSClient(conv["tms_api_key"]) if conv.get("tms_api_key") else None

def start_conversation(ndr, tms_api_key=None):
    lang = (ndr.get("customer") or {}).get("preferred_language") or "en"
    if lang not in agent.LANGS:
        lang = "en"
    cid = store.create_conversation(ndr, lang, tms_api_key)
    text = agent.opening(ndr, lang)
    store.add_message(cid, "agent", text)
    return cid, [text]

def _pending(conv):
    return json.loads(conv["pending"]) if conv.get("pending") else None

def _set_pending(cid, pending):
    store.update(cid, pending=json.dumps(pending) if pending else None)

def _confirm_text(pending, lang, today):
    kind = pending["kind"]
    if kind == "reattempt":
        d = date.fromisoformat(pending["date"])
        offset = (d - today).days
        note = agent.say("sunday_note", lang) if pending.get("moved_for_sunday") else ""
        return note + agent.say("confirm_reattempt", lang,
                                day=agent.DAY_WORDS[lang].get(offset, d.strftime("%A")),
                                date=d.strftime("%d %b"), slot=agent.SLOT_WORDS[lang][pending["slot"]])
    if kind == "address":
        return agent.say("confirm_address", lang, line1=pending["line1"],
                         landmark=pending["landmark"], pincode=pending["pincode"])
    if kind == "prepaid":
        return agent.say("confirm_prepaid", lang)
    if kind == "rto":
        return agent.say("confirm_rto", lang)
    return ""

def _do_write(conv, pending, lang, today):
    """Execute confirmed outcome. Returns reply text."""
    cid, awb, kind = conv["id"], conv["awb"], pending["kind"]
    client = _client(conv)
    if kind == "reattempt":
        payload = {"date": pending["date"], "slot": pending["slot"],
                   "note": "Customer confirmed on chat"}
    elif kind == "address":
        payload = {"line1": pending["line1"], "landmark": pending["landmark"],
                   "city": pending.get("city") or conv.get("city") or "",
                   "pincode": pending["pincode"]}
    elif kind == "prepaid":
        payload = {"mode": "prepaid"}
    elif kind == "rto":
        payload = {"reason": pending.get("reason", "customer_refused")}
    else:
        payload = {}
    ok = True
    if client:
        ok, _ = client.write(awb, kind, payload)
    store.add_timeline(awb, cid, f"writeback_{kind}",
                       "ok" if ok else "failed_handed_to_ops")
    if not ok:
        store.update(cid, status="handed_to_ops", pending=json.dumps(pending))
        return agent.say("write_failed", lang)
    status = {"rto": "rto", "opt_out": "opted_out"}.get(kind, "resolved")
    store.update(cid, status=status, outcome=kind, pending=None, resolved_at=time.time())
    if kind == "reattempt":
        d = date.fromisoformat(pending["date"])
        return agent.say("done_reattempt", lang,
                         day=agent.DAY_WORDS[lang].get((d - today).days, d.strftime("%A")),
                         date=d.strftime("%d %b"), slot=agent.SLOT_WORDS[lang][pending["slot"]])
    if kind == "address":
        return agent.say("done_address", lang, line1=pending["line1"],
                         landmark=pending["landmark"], pincode=pending["pincode"])
    if kind == "prepaid":
        return agent.say("done_prepaid", lang)
    if kind == "rto":
        return agent.say("done_rto", lang)
    return agent.say("opt_out", lang)

def handle_message(cid, text, today=None):
    today = today or date.today()
    conv = store.get(cid)
    if not conv:
        return []
    store.add_message(cid, "customer", text)
    lang = agent.detect_language(text, conv["language"])
    if lang != conv["language"]:
        store.update(cid, language=lang)
    replies = _handle(conv, text.strip(), lang, today)
    for r in replies:
        store.add_message(cid, "agent", r)
    return replies

def _handle(conv, text, lang, today):
    cid = conv["id"]
    if conv["status"] in ("opted_out", "closed", "resolved", "rto"):
        return []                       # never message again after STOP/close
    # STOP first, always, even during human takeover (legal)
    if agent.is_stop(text):
        _set_pending(cid, None)
        return [_do_write(conv, {"kind": "opt_out"}, lang, today)]
    if conv.get("takeover"):
        store.add_timeline(conv["awb"], cid, "customer_message_during_takeover", None)
        return []
    if agent.is_abuse(text):
        store.update(cid, status="closed", outcome="close_politely",
                     pending=None, resolved_at=time.time())
        store.add_timeline(conv["awb"], cid, "closed_abuse", None)
        return [agent.say("abuse_close", lang)]
    if agent.wants_discount(text):
        store.add_timeline(conv["awb"], cid, "discount_request_no_promise", None)
        return [agent.say("no_promise", lang)]

    pending = _pending(conv)

    # --- confirmation of a structured outcome
    if pending and pending.get("awaiting") == "confirm":
        if agent.is_yes(text):
            return [_do_write(conv, pending, lang, today)]
        if agent.is_no(text):
            _set_pending(cid, None)
            return [agent.say("redirect", lang)]
        # otherwise fall through: customer is correcting the outcome

    # --- partial address: waiting for pincode / landmark correction
    if pending and pending.get("awaiting") in ("pincode", "landmark"):
        pin = agent.parse_address(text)
        if pending["awaiting"] == "pincode":
            if pin["pincode"]:
                pending["pincode"] = pin["pincode"]
            else:
                return [agent.say("ask_pincode", lang)]
        else:
            pending["landmark"] = text.strip(" .,")[:60]
        return _finish_address(conv, pending, lang, today)

    # --- partial reattempt: waiting for day or slot
    if pending and pending.get("awaiting") in ("day", "slot"):
        if pending["awaiting"] == "day":
            off = agent.parse_day_offset(text, today)
            if off is None:
                return [agent.say("ask_day", lang)]
            pending["offset"] = off
        else:
            slot = agent.parse_slot(text)
            if not slot:
                return [agent.say("ask_slot", lang)]
            pending["slot"] = slot
        return _finish_reattempt(conv, pending, lang, today)

    # --- fresh intent
    if agent.is_refusal(text):
        pending = {"kind": "rto", "awaiting": "confirm",
                   "reason": "not_ordered" if ("order" in text.lower()
                   or "ऑर्डर" in text or "ஆர்டர்" in text) else "customer_refused"}
        _set_pending(cid, pending)
        return [_confirm_text(pending, lang, today)]
    if agent.wants_prepaid(text):
        pending = {"kind": "prepaid", "awaiting": "confirm"}
        _set_pending(cid, pending)
        return [_confirm_text(pending, lang, today)]
    if agent.looks_like_address(text):
        parsed = agent.parse_address(text)
        pending = {"kind": "address", **parsed}
        pending["city"] = parsed.get("city") or conv.get("city")
        if parsed["bad_pincode"] and not parsed["pincode"]:
            pending["awaiting"] = "pincode"
            _set_pending(cid, pending)
            return [agent.say("ask_pincode", lang)]
        return _finish_address(conv, pending, lang, today)
    off, slot = agent.parse_day_offset(text, today), agent.parse_slot(text)
    if off is not None or slot:
        pending = {"kind": "reattempt", "offset": off, "slot": slot}
        return _finish_reattempt(conv, pending, lang, today)
    if agent.is_offtopic(text):
        return [agent.say("redirect", lang)]
    # greeting / unclear: steer back with the reason-specific options
    return [agent.say("redirect", lang)]

def _finish_reattempt(conv, pending, lang, today):
    cid = conv["id"]
    if pending.get("offset") is None:
        pending["awaiting"] = "day"; _set_pending(cid, pending)
        return [agent.say("ask_day", lang)]
    if not pending.get("slot"):
        pending["awaiting"] = "slot"; _set_pending(cid, pending)
        return [agent.say("ask_slot", lang)]
    d, moved = agent.adjust_date(today, pending["offset"])
    pending.update({"date": d.isoformat(), "moved_for_sunday": moved,
                    "awaiting": "confirm"})
    _set_pending(cid, pending)
    return [_confirm_text(pending, lang, today)]

def _finish_address(conv, pending, lang, today):
    cid = conv["id"]
    if not pending.get("line1"):
        pending["awaiting"] = "address"; _set_pending(cid, None)
        return [agent.say("ask_address", lang)]
    if not pending.get("pincode"):
        pending["awaiting"] = "pincode"; _set_pending(cid, pending)
        return [agent.say("ask_pincode", lang)]
    if not pending.get("landmark"):
        pending["awaiting"] = "landmark"; _set_pending(cid, pending)
        return [agent.say("ask_landmark", lang)]
    client = _client(conv)
    if client:
        serviceable = client.pincode_serviceable(pending["pincode"])
        if serviceable is False:
            pending["awaiting"] = "pincode"
            bad = pending.pop("pincode")
            _set_pending(cid, pending)
            return [agent.say("pincode_unserviceable", lang, pincode=bad)]
    pending["awaiting"] = "confirm"
    _set_pending(cid, pending)
    return [_confirm_text(pending, lang, today)]

def send_reminder(cid):
    """M3: exactly one reminder, then hand to ops."""
    conv = store.get(cid)
    if not conv or conv["status"] != "open" or conv["reminder_sent"]:
        return []
    lang = conv["language"]
    text = agent.say("reminder", lang, brand=conv["brand"] or "your", awb=conv["awb"])
    store.update(cid, reminder_sent=1, status="handed_to_ops")
    store.add_message(cid, "agent", text)
    store.add_timeline(conv["awb"], cid, "reminder_sent_then_ops", None)
    return [text]
