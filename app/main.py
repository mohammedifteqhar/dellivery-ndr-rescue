"""Dellivery NDR Rescue - FastAPI app.
Customer WhatsApp-style chat at /, ops console at /ops,
eval hooks (ENABLE_EVAL=1) exactly as specified in the brief."""
import json, logging, os
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from . import engine, store
from .tms import TMSClient

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("main")
app = FastAPI(title="Dellivery NDR Rescue")

DEMO_NDRS = [
    {"ndr_id": "DEMO1", "awb": "DLVDEMO1001", "brand": "Bewakoof",
     "reason_code": "CUSTOMER_NOT_REACHABLE",
     "customer": {"name": "Asha Verma", "preferred_language": "hinglish"},
     "address": {"line1": "12, MG Road", "city": "Bengaluru", "pincode": "560001"}},
    {"ndr_id": "DEMO2", "awb": "DLVDEMO1002", "brand": "Plum",
     "reason_code": "ADDRESS_ISSUE",
     "customer": {"name": "Ravi Kumar", "preferred_language": "en"},
     "address": {"line1": "Sector 21", "city": "Delhi", "pincode": "110016"}},
    {"ndr_id": "DEMO3", "awb": "DLVDEMO1003", "brand": "boAt",
     "reason_code": "COD_NOT_READY",
     "customer": {"name": "Meena S", "preferred_language": "ta"},
     "address": {"line1": "4, Anna Nagar", "city": "Chennai", "pincode": "600020"}},
]

@app.get("/health")
def health():
    return {"status": "ok", "service": "dellivery-ndr-rescue"}

# ---------------------------------------------------------------- eval hooks
def _eval_enabled():
    return os.environ.get("ENABLE_EVAL") == "1"

@app.post("/api/eval/conversations")
async def eval_start(req: Request):
    if not _eval_enabled():
        return JSONResponse({"error": "eval disabled"}, status_code=404)
    body = await req.json()
    awb, key = body.get("awb"), body.get("tms_api_key")
    if not awb or not key:
        return JSONResponse({"error": "awb and tms_api_key required"}, status_code=400)
    client = TMSClient(key)
    ndr = client.get_ndr_by_awb(awb)
    if not ndr:
        return JSONResponse({"error": "NDR not found for awb"}, status_code=404)
    cid, msgs = engine.start_conversation(ndr, tms_api_key=key)
    return {"conversation_id": cid, "messages": [{"text": m} for m in msgs]}

@app.post("/api/eval/conversations/{cid}/messages")
async def eval_message(cid: str, req: Request):
    if not _eval_enabled():
        return JSONResponse({"error": "eval disabled"}, status_code=404)
    body = await req.json()
    if not store.get(cid):
        return JSONResponse({"error": "conversation not found"}, status_code=404)
    replies = engine.handle_message(cid, body.get("text", ""))
    return {"messages": [{"text": m} for m in replies]}

# ---------------------------------------------------------------- demo chat
@app.post("/api/demo/start")
async def demo_start(req: Request):
    body = await req.json()
    ndr = next((n for n in DEMO_NDRS if n["awb"] == body.get("awb")), DEMO_NDRS[0])
    key = os.environ.get("TMS_API_KEY") if body.get("use_tms") else None
    cid, msgs = engine.start_conversation(ndr, tms_api_key=key)
    return {"conversation_id": cid, "messages": msgs}

@app.post("/api/chat/{cid}/messages")
async def chat_message(cid: str, req: Request):
    body = await req.json()
    return {"messages": engine.handle_message(cid, body.get("text", ""))}

# ---------------------------------------------------------------- ops console
@app.get("/api/ops/conversations")
def ops_list(status: str = None, reason: str = None, language: str = None, q: str = None):
    return {"conversations": store.list_conversations(status, reason, language, q),
            "metrics": store.metrics()}

@app.get("/api/ops/conversations/{cid}")
def ops_detail(cid: str):
    conv = store.get(cid)
    if not conv:
        return JSONResponse({"error": "not found"}, status_code=404)
    conv.pop("tms_api_key", None)
    return {"conversation": conv, "messages": store.messages(cid),
            "timeline": store.timeline(conv["awb"])}

@app.post("/api/ops/conversations/{cid}/takeover")
async def ops_takeover(cid: str, req: Request):
    body = await req.json()
    store.update(cid, takeover=1 if body.get("takeover", True) else 0,
                 status="handed_to_ops" if body.get("takeover", True) else "open")
    conv = store.get(cid)
    store.add_timeline(conv["awb"], cid, "human_takeover", body.get("takeover", True))
    return {"ok": True}

@app.post("/api/ops/conversations/{cid}/reply")
async def ops_reply(cid: str, req: Request):
    body = await req.json()
    store.add_message(cid, "ops", body.get("text", ""))
    return {"ok": True}

@app.post("/api/ops/conversations/{cid}/reminder")
def ops_reminder(cid: str):
    return {"messages": engine.send_reminder(cid)}

@app.post("/api/ops/poll")
def ops_poll():
    """Poll TMS for open NDRs (webhooks drop events) and start conversations."""
    key = os.environ.get("TMS_API_KEY")
    if not key:
        return JSONResponse({"error": "TMS_API_KEY not set"}, status_code=400)
    ndrs = TMSClient(key).list_ndr("open", max_pages=2)
    started = 0
    for ndr in ndrs:
        if not store.find_open_by_awb(ndr["awb"]):
            engine.start_conversation(ndr, tms_api_key=key)
            started += 1
    return {"polled": len(ndrs), "started": started}

@app.post("/api/webhooks/tms")
async def tms_webhook(req: Request):
    body = await req.json()
    log.info("webhook event: %s", store.mask(json.dumps(body))[:200])
    return {"ok": True}

# ---------------------------------------------------------------- pages
CHAT_HTML = """<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Dellivery delivery help</title><style>
body{font-family:system-ui;margin:0;background:#e5ddd5}
header{background:#075e54;color:#fff;padding:14px 18px;font-weight:600}
#chat{max-width:560px;margin:0 auto;padding:16px;display:flex;flex-direction:column;gap:8px;min-height:70vh}
.b{padding:10px 14px;border-radius:10px;max-width:82%;white-space:pre-wrap}
.agent{background:#fff;align-self:flex-start}.customer{background:#dcf8c6;align-self:flex-end}
form{max-width:560px;margin:0 auto;display:flex;gap:8px;padding:12px}
input{flex:1;padding:12px;border:0;border-radius:20px}button{background:#075e54;color:#fff;border:0;border-radius:20px;padding:12px 18px}
select{max-width:560px;margin:12px auto 0;display:block;padding:10px;border-radius:8px;width:92%}
</style></head><body><header>Dellivery · delivery help</header>
<select id=demo><option value=DLVDEMO1001>Demo: courier could not reach (Hinglish)</option>
<option value=DLVDEMO1002>Demo: address issue (English)</option>
<option value=DLVDEMO1003>Demo: cash not ready (Tamil)</option></select>
<div id=chat></div>
<form id=f><input id=t placeholder="Type a message" autocomplete=off><button>Send</button></form>
<script>
let cid=null;const chat=document.getElementById('chat');
function add(t,who){const d=document.createElement('div');d.className='b '+who;d.textContent=t;chat.appendChild(d);scrollTo(0,1e9)}
async function start(){chat.innerHTML='';const r=await fetch('/api/demo/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({awb:document.getElementById('demo').value})});const d=await r.json();cid=d.conversation_id;d.messages.forEach(m=>add(m,'agent'))}
document.getElementById('demo').onchange=start;start();
document.getElementById('f').onsubmit=async e=>{e.preventDefault();const t=document.getElementById('t');if(!t.value)return;add(t.value,'customer');const v=t.value;t.value='';const r=await fetch('/api/chat/'+cid+'/messages',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:v})});const d=await r.json();d.messages.forEach(m=>add(m,'agent'))};
</script></body></html>"""

OPS_HTML = """<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Dellivery ops console</title><style>
body{font-family:system-ui;margin:20px;background:#f6f7f9}h1{font-size:20px}
.cards{display:flex;gap:12px;flex-wrap:wrap}.card{background:#fff;padding:14px 18px;border-radius:10px;min-width:130px}
.card b{font-size:22px;display:block}table{width:100%;background:#fff;border-collapse:collapse;margin-top:16px}
td,th{padding:9px;border-bottom:1px solid #eee;text-align:left;font-size:14px}tr{cursor:pointer}
select,input{padding:8px;margin-right:8px}#detail{background:#fff;border-radius:10px;padding:16px;margin-top:16px;white-space:pre-wrap}
button{background:#075e54;color:#fff;border:0;border-radius:8px;padding:8px 14px;margin-right:8px}
</style></head><body><h1>Dellivery NDR ops console</h1>
<div class=cards id=metrics></div>
<p><select id=status><option value="">All statuses</option><option>open</option><option>resolved</option>
<option>rto</option><option>opted_out</option><option>closed</option><option>handed_to_ops</option></select>
<select id=reason><option value="">All reasons</option><option>CUSTOMER_NOT_REACHABLE</option>
<option>ADDRESS_ISSUE</option><option>CUSTOMER_REFUSED</option><option>COD_NOT_READY</option>
<option>FUTURE_DELIVERY_REQUESTED</option></select>
<input id=q placeholder="Search AWB / brand / name"><button onclick=load()>Filter</button>
<button onclick=poll()>Poll TMS for NDRs</button></p>
<table><thead><tr><th>AWB</th><th>Brand</th><th>Customer</th><th>Reason</th><th>Lang</th>
<th>Status</th><th>Outcome</th></tr></thead><tbody id=rows></tbody></table>
<div id=detail>Select a conversation.</div>
<script>
async function load(){const p=new URLSearchParams({status:status.value,reason:reason.value,q:q.value});
const d=await(await fetch('/api/ops/conversations?'+p)).json();const m=d.metrics;
metrics.innerHTML=[['Contacted',m.contacted],['Resolved',m.resolved],['Rescued',m.rescued],
['Rescued %',m.rescued_pct],['Median resolve (min)',m.median_time_to_resolve_min??'-'],
['₹ / rescued',m.cost_per_rescued_inr??'-'],['Open',m.open],['With ops',m.handed_to_ops]]
.map(x=>`<div class=card><b>${x[1]}</b>${x[0]}</div>`).join('');
rows.innerHTML=d.conversations.map(c=>`<tr onclick="show('${c.id}')"><td>${c.awb}</td><td>${c.brand||''}</td>
<td>${c.customer_name||''}</td><td>${c.reason_code||''}</td><td>${c.language}</td><td>${c.status}</td>
<td>${c.outcome||''}</td></tr>`).join('')||'<tr><td colspan=7>No conversations yet. Start a demo chat at / or poll the TMS.</td></tr>'}
async function show(id){const d=await(await fetch('/api/ops/conversations/'+id)).json();
detail.innerHTML='<b>'+d.conversation.awb+'</b> · '+d.conversation.status+
' <button onclick="takeover(\\''+id+'\\')">Human takeover</button>'+
'<button onclick="reminder(\\''+id+'\\')">Send one reminder</button>\\n\\n'+
d.messages.map(m=>m.sender+': '+m.text).join('\\n')+'\\n\\nTimeline:\\n'+
d.timeline.map(t=>new Date(t.at*1000).toLocaleString()+' · '+t.event+' '+(t.detail||'')).join('\\n')}
async function takeover(id){await fetch('/api/ops/conversations/'+id+'/takeover',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});load();show(id)}
async function reminder(id){await fetch('/api/ops/conversations/'+id+'/reminder',{method:'POST'});load();show(id)}
async function poll(){const r=await fetch('/api/ops/poll',{method:'POST'});alert(JSON.stringify(await r.json()));load()}
load();setInterval(load,15000);
</script></body></html>"""

@app.get("/", response_class=HTMLResponse)
def chat_page():
    return CHAT_HTML

@app.get("/ops", response_class=HTMLResponse)
def ops_page():
    return OPS_HTML
