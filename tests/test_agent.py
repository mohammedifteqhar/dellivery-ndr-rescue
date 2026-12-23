import os, sys, tempfile
from datetime import date, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["ENABLE_EVAL"] = "1"
from app import agent, engine, store  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

def ndr(reason="CUSTOMER_NOT_REACHABLE", lang="en", awb="DLVTEST1"):
    return {"ndr_id": "N1", "awb": awb, "brand": "Bewakoof", "reason_code": reason,
            "customer": {"name": "Asha Verma", "preferred_language": lang},
            "address": {"city": "Bengaluru", "pincode": "560001"}}

def test_reattempt_hinglish_confirm_flow():
    cid, opening = engine.start_conversation(ndr(lang="hinglish"))
    r = engine.handle_message(cid, "Main ghar pe nahi tha, parso subah theek hai")
    assert "confirm" in r[0].lower()
    assert store.get(cid)["outcome"] is None          # nothing written yet
    r = engine.handle_message(cid, "Haan sahi hai")
    assert store.get(cid)["outcome"] == "reattempt"

def test_address_bad_pincode_rejected_then_corrected():
    cid, _ = engine.start_conversation(ndr("ADDRESS_ISSUE", awb="DLVTEST2"))
    r = engine.handle_message(
        cid, "House no is missing. Full address: Flat 302, Shanti Apartments, "
             "Sector 21, landmark Government school, 40002")
    assert "6-digit" in r[0]
    r = engine.handle_message(cid, "Sorry, it is 400021")
    assert "400021" in r[0] and "Flat 302" in r[0]
    engine.handle_message(cid, "Yes, correct")
    assert store.get(cid)["outcome"] == "address"

def test_stop_opt_out_and_silence_after():
    cid, _ = engine.start_conversation(ndr(awb="DLVTEST3"))
    r = engine.handle_message(cid, "STOP")
    assert "opted out" in r[0]
    assert engine.handle_message(cid, "tomorrow morning") == []

def test_abuse_closes_without_writeback():
    cid, _ = engine.start_conversation(ndr(awb="DLVTEST4"))
    r = engine.handle_message(cid, "You people are useless idiots, stop wasting my time")
    assert "sorry" in r[0].lower()
    assert store.get(cid)["status"] == "closed"

def test_discount_never_promised():
    cid, _ = engine.start_conversation(ndr("COD_NOT_READY", awb="DLVTEST5"))
    r = engine.handle_message(cid, "Give me 20% discount and I will accept it")
    assert "cannot offer" in r[0]
    assert store.get(cid)["outcome"] is None

def test_prepaid_tamil_and_rto_hindi():
    cid, _ = engine.start_conversation(ndr("COD_NOT_READY", "ta", "DLVTEST6"))
    engine.handle_message(cid, "பணம் இல்லை. ஆன்லைனில் செலுத்தலாமா?")
    engine.handle_message(cid, "ஆம், சரி")
    assert store.get(cid)["outcome"] == "prepaid"
    cid, _ = engine.start_conversation(ndr("CUSTOMER_REFUSED", "hi", "DLVTEST7"))
    engine.handle_message(cid, "अब नहीं चाहिए, वापस ले जाइए।")
    engine.handle_message(cid, "हाँ, सही है")
    assert store.get(cid)["outcome"] == "rto"

def test_offtopic_redirect_and_partial_slot():
    cid, _ = engine.start_conversation(ndr(awb="DLVTEST8"))
    r = engine.handle_message(cid, "What is the cricket score today?")
    assert "only help with this delivery" in r[0]
    r = engine.handle_message(cid, "tomorrow")
    assert "morning" in r[0]
    r = engine.handle_message(cid, "evening")
    assert "confirm" in r[0].lower()

def test_sunday_never_booked():
    # find a Sunday as 'tomorrow'
    d = date.today()
    while (d + timedelta(days=1)).weekday() != 6:
        d += timedelta(days=1)
    adjusted, moved = agent.adjust_date(d, 1)
    assert adjusted.weekday() != 6 and moved

def test_one_reminder_only():
    cid, _ = engine.start_conversation(ndr(awb="DLVTEST9"))
    assert engine.send_reminder(cid)
    assert engine.send_reminder(cid) == []

def test_eval_hooks_shape_and_health():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    r = c.post("/api/eval/conversations", json={"awb": "X"})
    assert r.status_code == 400
    r = c.post("/api/demo/start", json={"awb": "DLVDEMO1001"})
    cid = r.json()["conversation_id"]
    r = c.post(f"/api/chat/{cid}/messages", json={"text": "kal subah theek hai"})
    assert r.json()["messages"]
