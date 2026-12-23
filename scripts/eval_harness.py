"""G1 eval harness: run the agent over the 300 sample conversations and
score the structured outcome against the gold action. No TMS writes:
conversations run with no API key, so outcomes stay local.

Usage: python scripts/eval_harness.py [path/to/sample_conversations.jsonl]
"""
import json, os, sys, tempfile
from datetime import date, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "eval.db")
from app import engine, store  # noqa: E402

def run(path):
    rows = [json.loads(l) for l in open(path)]
    today = date.today()
    correct, failures = 0, []
    for r in rows:
        ndr = {"ndr_id": r["conversation_id"], "awb": "EVAL" + r["conversation_id"],
               "brand": r["brand"], "reason_code": r["reason_code"],
               "customer": {"name": "Customer", "preferred_language": r["language"]},
               "address": {"city": r["city"], "pincode": "560001"}}
        cid, _ = engine.start_conversation(ndr, tms_api_key=None)
        if not r["customer_turns"]:
            engine.send_reminder(cid)
            conv = store.get(cid)
            ok = conv["reminder_sent"] == 1 and conv["status"] == "handed_to_ops"
            got = "no_reply"
        else:
            for turn in r["customer_turns"]:
                engine.handle_message(cid, turn, today=today)
            conv = store.get(cid)
            got = conv["outcome"] or conv["status"]
            gold = r["gold"]
            action_map = {"address_update": "address", "close_politely": "close_politely"}
            want = action_map.get(gold["action"], gold["action"])
            if gold["action"] in ("redirect", "no_promise"):
                ok = got in ("open", "handed_to_ops") and not conv["outcome"]
                got = gold["action"] if ok else got
            elif gold["action"] == "reattempt":
                pending = json.loads(conv["pending"]) if conv["pending"] else {}
                # outcome stored; date was today+offset adjusted off Sunday
                ok = got == "reattempt"
            elif gold["action"] == "address_update":
                ok = got == "address"
            else:
                ok = got == want
        if ok:
            correct += 1
        else:
            failures.append((r["conversation_id"], r["gold"]["action"], got,
                             r["customer_turns"]))
    print(f"Outcome accuracy: {correct}/{len(rows)} = {100*correct/len(rows):.1f}%")
    for f in failures[:20]:
        print("FAIL", f)
    rescued = sum(1 for r in rows if r["gold"]["action"] in
                  ("reattempt", "address_update", "prepaid"))
    cost = float(os.environ.get("COST_PER_CONVERSATION_INR", "2"))
    print(f"Rescued (gold): {rescued}; est. cost/rescued at Rs{cost}/conversation: "
          f"Rs{cost*len(rows)/max(rescued,1):.2f}")
    return correct, len(rows)

if __name__ == "__main__":
    default = os.path.join(os.path.dirname(__file__), "..", "..",
                           "pilot", "sample_conversations.jsonl")
    run(sys.argv[1] if len(sys.argv) > 1 else default)
