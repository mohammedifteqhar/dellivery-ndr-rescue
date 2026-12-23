"""TMS sandbox client: retries, backoff, rate limiting, pagination,
idempotent write-backs with verify-by-reading after a lost response."""
import hashlib, json, logging, os, threading, time
import httpx

log = logging.getLogger("tms")
BASE = os.environ.get("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net")

class TMSClient:
    def __init__(self, api_key, base=BASE):
        self.key = api_key
        self.base = base.rstrip("/")
        self._lock = threading.Lock()
        self._last = 0.0          # rate limit: stay under 30 req/min per key
        self._min_gap = 2.1       # ~28/min worst case

    def _throttle(self):
        with self._lock:
            wait = self._min_gap - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()

    def request(self, method, path, body=None, idempotency_key=None, retries=4):
        """Returns (status, json). Retries 429 (Retry-After) and 5xx/network
        with exponential backoff. Writes always carry an Idempotency-Key."""
        delay = 0.6
        last = (0, {})
        for attempt in range(retries + 1):
            self._throttle()
            headers = {"Authorization": f"Bearer {self.key}",
                       "Content-Type": "application/json"}
            if idempotency_key:
                headers["Idempotency-Key"] = idempotency_key
            try:
                with httpx.Client(timeout=20) as c:
                    r = c.request(method, self.base + path, json=body, headers=headers)
                try:
                    data = r.json()
                except Exception:
                    data = {"raw": r.text[:300]}
                last = (r.status_code, data)
                if r.status_code == 429:
                    wait = float(r.headers.get("Retry-After", delay))
                    log.warning("TMS 429 on %s, waiting %.1fs", path, wait)
                    time.sleep(min(wait, 30)); continue
                if r.status_code >= 500 and attempt < retries:
                    log.warning("TMS %s on %s attempt %d", r.status_code, path, attempt)
                    time.sleep(delay); delay *= 2; continue
                return last
            except httpx.HTTPError as e:
                last = (0, {"error": type(e).__name__})
                if attempt < retries:
                    time.sleep(delay); delay *= 2; continue
        return last

    # ------------------------------------------------------------- reads
    def get_ndr_by_awb(self, awb):
        status, data = self.request("GET", f"/v1/ndr?awb={awb}")
        rows = data.get("data") or []
        return rows[0] if status == 200 and rows else None

    def list_ndr(self, status_filter="open", max_pages=4, per_page=50):
        """Paginated poll (webhooks drop events, so polling is the source)."""
        out, page = [], 1
        while page <= max_pages:
            status, data = self.request(
                "GET", f"/v1/ndr?status={status_filter}&page={page}&per_page={per_page}")
            if status != 200:
                break
            out.extend(data.get("data") or [])
            if not data.get("next_page"):
                break
            page = data["next_page"]
        return out

    def get_shipment(self, awb):
        status, data = self.request("GET", f"/v1/shipments/{awb}")
        return data if status == 200 else None

    def pincode_serviceable(self, pincode):
        status, data = self.request("GET", f"/v1/pincodes/{pincode}")
        if status != 200:
            return None          # unknown: do not block the customer
        return bool(data.get("serviceable"))

    # ------------------------------------------------------------ writes
    @staticmethod
    def idem_key(awb, action, payload):
        raw = awb + "|" + action + "|" + json.dumps(payload, sort_keys=True)
        return "ndr-" + hashlib.sha256(raw.encode()).hexdigest()[:32]

    def write(self, awb, action, payload):
        """Idempotent write-back. If the response is lost (network/5xx after
        retries), read the shipment back and check its timeline/status
        before deciding: a write that succeeded must never be repeated
        with a new key, and the same key makes a retry safe anyway."""
        path = {"reattempt": "reattempt", "address": "address",
                "prepaid": "payment-mode", "rto": "rto", "opt_out": "opt-out"}[action]
        key = self.idem_key(awb, action, payload)
        status, data = self.request("POST", f"/v1/shipments/{awb}/{path}",
                                    body=payload, idempotency_key=key)
        if 200 <= status < 300:
            return True, data
        if status == 0 or status >= 500:
            # response may have been lost after a successful write: verify
            ship = self.get_shipment(awb)
            if ship and self._already_applied(ship, action, payload):
                log.info("write %s for %s verified by read-back", action, awb)
                return True, {"verified_by_readback": True, "shipment": ship}
            # one more try with the SAME idempotency key (server dedupes)
            status, data = self.request("POST", f"/v1/shipments/{awb}/{path}",
                                        body=payload, idempotency_key=key)
            if 200 <= status < 300:
                return True, data
            ship = self.get_shipment(awb)
            if ship and self._already_applied(ship, action, payload):
                return True, {"verified_by_readback": True, "shipment": ship}
        return False, data

    @staticmethod
    def _already_applied(ship, action, payload):
        timeline = ship.get("timeline") or []
        events = " ".join(str(e.get("event", "")) + " " + str(e.get("detail", ""))
                          for e in timeline).upper()
        if action == "reattempt":
            nxt = ship.get("next_attempt") or {}
            if nxt.get("date") == payload.get("date") and nxt.get("slot") == payload.get("slot"):
                return True
            return "REATTEMPT" in events or "RESCHEDULE" in events
        if action == "address":
            addr = ship.get("address") or {}
            return (str(addr.get("pincode")) == str(payload.get("pincode"))
                    and payload.get("line1", "")[:12].lower() in str(addr.get("line1", "")).lower())
        if action == "prepaid":
            return str(ship.get("payment_mode", "")).lower().startswith("prepaid")
        if action == "rto":
            return "RTO" in str(ship.get("status", "")).upper() or "RTO" in events
        if action == "opt_out":
            return bool(ship.get("opted_out"))
        return False
