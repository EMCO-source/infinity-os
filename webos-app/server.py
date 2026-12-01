#!/usr/bin/env python3
"""INFINITY OS backend: open registration, login, per-user state store. Stdlib only."""
import json, os, hashlib, hmac, secrets, time, re, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
USERS_F = os.path.join(DATA, "users.json")
STATE_F = os.path.join(DATA, "state.json")
TOKENS_F = os.path.join(DATA, "tokens.json")
LOCK = threading.Lock()
HITS = {}

os.makedirs(DATA, exist_ok=True)
for f in (USERS_F, STATE_F, TOKENS_F):
    if not os.path.exists(f):
        json.dump({}, open(f, "w"))

def load(f): return json.load(open(f))
def save(f, d):
    json.dump(d, open(f + ".tmp", "w"), indent=1); os.replace(f + ".tmp", f)

def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()

def limited(ip, key, n, per):
    now = time.time(); k = (ip, key)
    HITS[k] = [t for t in HITS.get(k, []) if now - t < per]
    if len(HITS[k]) >= n: return True
    HITS[k].append(now); return False

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def ip(self): return self.headers.get("CF-Connecting-IP") or self.client_address[0]

    def _send(self, code, body, ctype="application/json"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def _user(self):
        tok = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        return load(TOKENS_F).get(tok)

    def do_GET(self):
        u = self._user()
        if self.path == "/api/me":
            return self._send(200, json.dumps({"user": u})) if u else self._send(401, '{"error":"unauthorized"}')
        if self.path == "/api/state":
            if not u: return self._send(401, '{"error":"unauthorized"}')
            return self._send(200, json.dumps(load(STATE_F).get(u, {})))
        return self._send(404, '{"error":"not found"}')

    def do_POST(self):
        ln = int(self.headers.get("Content-Length", 0))
        if ln > 1_000_000: return self._send(413, '{"error":"too large"}')
        try: body = json.loads(self.rfile.read(ln) or b"{}")
        except Exception: return self._send(400, '{"error":"bad json"}')
        with LOCK:
            if self.path == "/api/register":
                if limited(self.ip(), "reg", 5, 3600): return self._send(429, '{"error":"too many attempts"}')
                name = str(body.get("username", "")).strip().lower()
                pw = str(body.get("password", ""))
                if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", name) or len(pw) < 8:
                    return self._send(400, '{"error":"email and password (8+) required"}')
                users = load(USERS_F)
                if name in users: return self._send(409, '{"error":"exists"}')
                salt = secrets.token_hex(8)
                users[name] = {"salt": salt, "hash": hash_pw(pw, salt), "created": int(time.time())}
                save(USERS_F, users)
                return self._login(name)
            if self.path == "/api/login":
                if limited(self.ip(), "login", 10, 300): return self._send(429, '{"error":"too many attempts"}')
                name = str(body.get("username", "")).strip().lower()
                rec = load(USERS_F).get(name) or load(USERS_F).get(body.get("username", ""))
                if rec and hmac.compare_digest(hash_pw(str(body.get("password", "")), rec["salt"]), rec["hash"]):
                    return self._login(name if name in load(USERS_F) else body["username"])
                return self._send(401, '{"error":"bad credentials"}')
            if self.path == "/api/state":
                u = self._user()
                if not u: return self._send(401, '{"error":"unauthorized"}')
                st = load(STATE_F)
                st[u] = {"data": body.get("data", {}), "updated": int(time.time())}
                save(STATE_F, st)
                return self._send(200, '{"ok":true}')
        return self._send(404, '{"error":"not found"}')

    def _login(self, name):
        tok = secrets.token_hex(24)
        tokens = load(TOKENS_F); tokens[tok] = name; save(TOKENS_F, tokens)
        return self._send(200, json.dumps({"token": tok, "user": name}))

if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8055), H).serve_forever()
