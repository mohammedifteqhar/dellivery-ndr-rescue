"""SQLite persistence: conversations, messages, per-shipment timeline.
PII (phone, full address) is masked in logs; the DB keeps only what ops
needs to run the pilot."""
import json, os, re, sqlite3, threading, time, uuid

DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(__file__), "..", "data", "app.db"))
_lock = threading.Lock()

def _db():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS conversations(
      id TEXT PRIMARY KEY, awb TEXT, ndr_id TEXT, brand TEXT, reason_code TEXT,
      language TEXT, city TEXT, customer_name TEXT, status TEXT,
      pending TEXT, outcome TEXT, tms_api_key TEXT, takeover INTEGER DEFAULT 0,
      reminder_sent INTEGER DEFAULT 0, created_at REAL, updated_at REAL,
      resolved_at REAL);
    CREATE TABLE IF NOT EXISTS messages(
      id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT,
      sender TEXT, text TEXT, at REAL);
    CREATE TABLE IF NOT EXISTS timeline(
      id INTEGER PRIMARY KEY AUTOINCREMENT, awb TEXT, conversation_id TEXT,
      event TEXT, detail TEXT, at REAL);
    """)
    return conn

def mask(text):
    if not text:
        return text
    text = re.sub(r"\b\d{10}\b", "******" + text[-4:] if len(text) >= 4 else "******", str(text))
    text = re.sub(r"(Bearer\s+)\S+", r"\1***", text)
    text = re.sub(r"tms_[A-Za-z0-9]+", "tms_***", text)
    return text

def create_conversation(ndr, language, tms_api_key=None):
    cid = uuid.uuid4().hex[:16]
    now = time.time()
    cust = ndr.get("customer") or {}
    with _lock, _db() as c:
        c.execute("INSERT INTO conversations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (cid, ndr.get("awb"), ndr.get("ndr_id"), ndr.get("brand"),
                   ndr.get("reason_code"), language,
                   (ndr.get("address") or {}).get("city"), cust.get("name"),
                   "open", None, None, tms_api_key, 0, 0, now, now, None))
    add_timeline(ndr.get("awb"), cid, "conversation_started", ndr.get("reason_code"))
    return cid

def get(cid):
    with _db() as c:
        row = c.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
    return dict(row) if row else None

def find_open_by_awb(awb):
    with _db() as c:
        row = c.execute("SELECT * FROM conversations WHERE awb=? ORDER BY created_at DESC",
                        (awb,)).fetchone()
    return dict(row) if row else None

def update(cid, **fields):
    fields["updated_at"] = time.time()
    cols = ", ".join(f"{k}=?" for k in fields)
    with _lock, _db() as c:
        c.execute(f"UPDATE conversations SET {cols} WHERE id=?",
                  (*fields.values(), cid))

def add_message(cid, sender, text):
    with _lock, _db() as c:
        c.execute("INSERT INTO messages(conversation_id,sender,text,at) VALUES (?,?,?,?)",
                  (cid, sender, text, time.time()))

def messages(cid):
    with _db() as c:
        rows = c.execute("SELECT sender,text,at FROM messages WHERE conversation_id=? ORDER BY id",
                         (cid,)).fetchall()
    return [dict(r) for r in rows]

def add_timeline(awb, cid, event, detail=None):
    with _lock, _db() as c:
        c.execute("INSERT INTO timeline(awb,conversation_id,event,detail,at) VALUES (?,?,?,?,?)",
                  (awb, cid, event, mask(str(detail)) if detail else None, time.time()))

def timeline(awb):
    with _db() as c:
        rows = c.execute("SELECT event,detail,at FROM timeline WHERE awb=? ORDER BY id",
                         (awb,)).fetchall()
    return [dict(r) for r in rows]

def list_conversations(status=None, reason=None, language=None, q=None, limit=200):
    sql, args = "SELECT * FROM conversations WHERE 1=1", []
    if status:
        sql += " AND status=?"; args.append(status)
    if reason:
        sql += " AND reason_code=?"; args.append(reason)
    if language:
        sql += " AND language=?"; args.append(language)
    if q:
        sql += " AND (awb LIKE ? OR brand LIKE ? OR customer_name LIKE ?)"
        args += [f"%{q}%"] * 3
    sql += " ORDER BY updated_at DESC LIMIT ?"; args.append(limit)
    with _db() as c:
        rows = c.execute(sql, args).fetchall()
    out = []
    for r in rows:
        d = dict(r); d.pop("tms_api_key", None); out.append(d)
    return out

def metrics():
    with _db() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM conversations").fetchall()]
    contacted = len(rows)
    resolved = [r for r in rows if r["status"] in ("resolved", "rto", "opted_out", "closed")]
    rescued = [r for r in rows if r["outcome"] in ("reattempt", "address", "prepaid")]
    times = [(r["resolved_at"] - r["created_at"]) / 60 for r in resolved if r["resolved_at"]]
    cost_per = float(os.environ.get("COST_PER_CONVERSATION_INR", "2"))
    return {
        "contacted": contacted,
        "resolved": len(resolved),
        "rescued": len(rescued),
        "rescued_pct": round(100 * len(rescued) / contacted, 1) if contacted else 0,
        "median_time_to_resolve_min": round(sorted(times)[len(times) // 2], 1) if times else None,
        "cost_per_rescued_inr": round(cost_per * contacted / len(rescued), 2) if rescued else None,
        "open": sum(1 for r in rows if r["status"] == "open"),
        "handed_to_ops": sum(1 for r in rows if r["status"] == "handed_to_ops"),
    }
