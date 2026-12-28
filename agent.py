#!/usr/bin/env python3
"""VOIDWEAR Ops — personal agent for a solo clothing brand.
Runs anywhere (Fly Sprite target). Stdlib only.
Connector: discovers Sprites gateway (GET https://api.sprites.dev/v1/gateway/list)
and uses Tavily/Box through it when attached; falls back to local logic.
No API keys are read from env or disk."""
import json, os, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

STATE_FILE = os.path.join(os.path.dirname(__file__), "state.json")
DEFAULT = {"votes": {"midnight": 0, "velvet": 0, "funeral": 0, "saintless": 0},
           "tasks": [], "vendors": []}

def load():
    try:
        with open(STATE_FILE) as f: return json.load(f)
    except Exception:
        return json.loads(json.dumps(DEFAULT))

def save(s):
    with open(STATE_FILE, "w") as f: json.dump(s, f, indent=2)

def hpp(fabric, print_cost, trims, qty, wastage_pct=5):
    """Per-piece HPP estimate in IDR."""
    base = fabric + print_cost + trims
    total = base * (1 + wastage_pct / 100)
    return {"per_piece_idr": round(total), "qty": qty,
            "total_idr": round(total * qty),
            "suggested_price_idr": round(total * 2),
            "note": "estimate only; vendor quote + proof sample decide"}

def connector_status():
    """Discover Sprites connectors; never sends Authorization headers."""
    try:
        req = urllib.request.Request("https://api.sprites.dev/v1/gateway/list")
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.load(r)
        return {"gateway": "reachable", "connectors": data}
    except Exception as e:
        return {"gateway": "unavailable (local fallback active)", "detail": type(e).__name__}

def daily_brief(state):
    votes = state["votes"]
    leader = max(votes, key=votes.get) if any(votes.values()) else "no votes yet"
    open_tasks = [t for t in state["tasks"] if not t.get("done")]
    return {"leader": leader, "votes": votes, "open_tasks": open_tasks,
            "next_step": open_tasks[0]["text"] if open_tasks else "collect votes / vendor quotes"}

class H(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query); s = load()
        if u.path == "/": 
            html = b"<h1>VOIDWEAR Ops</h1><p>personal agent: /brief /hpp /connectors</p>"
            self.send_response(200); self.send_header("Content-Type","text/html")
            self.send_header("Content-Length",str(len(html))); self.end_headers(); self.wfile.write(html)
        elif u.path == "/brief": self._json(daily_brief(s))
        elif u.path == "/connectors": self._json(connector_status())
        elif u.path == "/hpp":
            self._json(hpp(int(q.get("fabric",[90000])[0]), int(q.get("print",[40000])[0]),
                           int(q.get("trims",[8000])[0]), int(q.get("qty",[24])[0])))
        else: self._json({"error": "not found"}, 404)
    def do_POST(self):
        s = load(); n = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/vote":
            d = data.get("design")
            if d not in s["votes"]: return self._json({"error": "unknown design"}, 400)
            s["votes"][d] += 1; save(s); self._json(daily_brief(s))
        elif self.path == "/task":
            s["tasks"].append({"text": str(data.get("text",""))[:200], "done": False})
            save(s); self._json(daily_brief(s))
        else: self._json({"error": "not found"}, 404)
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"VOIDWEAR Ops on :{port}")
    HTTPServer(("0.0.0.0", port), H).serve_forever()
