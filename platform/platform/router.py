"""Session router: lease a free device to a user, signed token, release, idle expiry."""
import base64, hashlib, hmac, json, os, time, secrets

class NoDeviceFree(Exception):
    pass

class Router:
    def __init__(self, registry, secret, ttl=3600, idle=900, now=time.time):
        self.reg, self.secret, self.ttl, self.idle, self.now = registry, secret.encode(), ttl, idle, now

    # --- tokens: base64(json).hexsig, bound to session, user and device
    def _sign(self, payload):
        raw = base64.urlsafe_b64encode(json.dumps(payload, sort_keys=True).encode()).decode()
        sig = hmac.new(self.secret, raw.encode(), hashlib.sha256).hexdigest()
        return raw + "." + sig

    def verify(self, token):
        """Return payload if valid and the session is still active, else None."""
        try:
            raw, sig = token.rsplit(".", 1)
            good = hmac.new(self.secret, raw.encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, good):
                return None
            p = json.loads(base64.urlsafe_b64decode(raw))
        except Exception:
            return None
        if p["exp"] < self.now():
            return None
        s = self.reg.sessions().get(p["sid"])
        if not s or s["device_id"] != p["dev"] or s["user"] != p["user"]:
            return None
        return p

    def acquire(self, user, labels=()):
        labels = set(labels)
        def fn(d):
            # one active session per user: return it
            for sid, s in d["sessions"].items():
                if s["user"] == user:
                    return sid, s["device_id"]
            for dev in d["devices"]:
                if dev["state"] == "free" and labels <= set(dev.get("labels", [])):
                    sid = secrets.token_hex(8)
                    dev["state"] = "leased"
                    d["sessions"][sid] = {"user": user, "device_id": dev["id"],
                        "created": self.now(), "last_seen": self.now()}
                    return sid, dev["id"]
            raise NoDeviceFree()
        sid, dev = self.reg.update(fn)
        tok = self._sign({"sid": sid, "user": user, "dev": dev, "exp": self.now() + self.ttl})
        return {"session_id": sid, "device_id": dev, "token": tok}

    def touch(self, token):
        p = self.verify(token)
        if not p:
            return False
        def fn(d):
            d["sessions"][p["sid"]]["last_seen"] = self.now()
        self.reg.update(fn)
        return True

    def release(self, sid, reset=None):
        """Release a session. reset(dev_entry) is called before the device returns to the pool."""
        def take(d):
            s = d["sessions"].pop(sid, None)
            if not s:
                return None
            for dev in d["devices"]:
                if dev["id"] == s["device_id"]:
                    dev["state"] = "resetting"
                    return dict(dev)
        dev = self.reg.update(take)
        if dev is None:
            return False
        ok = True
        if reset:
            try:
                ok = bool(reset(dev))
            except Exception:
                ok = False
        self.reg.set_state(dev["id"], "free" if ok else "unhealthy")
        return True

    def expire_idle(self, reset=None):
        t = self.now()
        stale = [sid for sid, s in self.reg.sessions().items() if t - s["last_seen"] > self.idle]
        for sid in stale:
            self.release(sid, reset)
        return stale
