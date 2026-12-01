"""Real app clones for the stream gateway: one extra Android user per clone tile.

Isolation: each clone tile gets its own Android user (separate /data/user/N, separate accounts).
Only one user is on screen at a time, so launching a clone switches to its user first,
and launching a normal tile switches back to user 0 (ensure_owner).

Pure logic: `run(cmd) -> str` runs one device shell command (adb shell <cmd>) and returns stdout.
State: a JSON file {clone_id: {"pkg","user","created"}} written atomically.
Safety: user ids < 10 are never used by any command here, user 0 data is never touched,
nothing here removes a user (rollback is manual, see README), package/clone ids are validated,
clone count is capped (GW_MAX_CLONES, default 3)."""
import json, os, re, threading, time

PKG_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")
CID_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")
COMP_RE = re.compile(r"[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+")
MAX_USERS_PROP = 4          # user 0 + 3 clones
FIRST_CLONE_USER = 10       # Android secondary users start at 10; never touch below

class Clones:
    def __init__(self, run, path, max_clones=None, sleep=time.sleep, now=None):
        self.run, self.path, self.sleep = run, path, sleep
        self.max_clones = int(max_clones if max_clones is not None else os.environ.get("GW_MAX_CLONES", "3"))
        self.now = now or (lambda: time.strftime("%Y-%m-%dT%H:%M:%S"))
        self.lock = threading.RLock()

    # ---- registry file
    def _load(self):
        try:
            with open(self.path) as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, d):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(d, f, indent=1, sort_keys=True)
        os.replace(tmp, self.path)

    # ---- device helpers
    def set_max_users(self):
        """Not persistent across Android boots: call at gateway start and before every clone launch."""
        self.run("setprop fw.max_users %d" % MAX_USERS_PROP)

    def users(self):
        return {int(m) for m in re.findall(r"UserInfo\{(\d+):", self.run("pm list users"))}

    def current_user(self):
        m = re.search(r"\d+", self.run("am get-current-user"))
        return int(m.group()) if m else None

    def _switch(self, n, tries=15):
        if self.current_user() == n:
            return True
        self.run("am switch-user %d" % n)
        for _ in range(tries):
            if self.current_user() == n:
                return True
            self.sleep(1)
        return False

    def ensure_owner(self):
        """Back to user 0 before a normal tile launch. True if user 0 is on screen."""
        with self.lock:
            cur = self.current_user()
            if cur in (None, 0):
                return True
            return self._switch(0)

    def _create_user(self, cid):
        out = self.run("pm create-user clone-%s" % cid[:12])
        m = re.search(r"created user id (\d+)", out)
        n = int(m.group(1)) if m else None
        return n if n is not None and n >= FIRST_CLONE_USER else None

    # ---- main entry
    def launch(self, pkg, cid):
        if not isinstance(pkg, str) or len(pkg) > 200 or not PKG_RE.fullmatch(pkg):
            return "invalid_package"
        if not isinstance(cid, str) or not CID_RE.fullmatch(cid):
            return "invalid_clone"
        with self.lock:
            try:
                return self._launch(pkg, cid)
            except Exception:
                return "failed"

    def _launch(self, pkg, cid):
        # package must exist for the owner (user 0): clones copy the install, not the data
        if not any(l.strip().startswith("package:") for l in self.run("pm path --user 0 " + pkg).splitlines()):
            return "not_installed"
        self.set_max_users()
        reg = self._load()
        ent = reg.get(cid)
        live = self.users()
        if ent and ent.get("user") in live and ent["user"] >= FIRST_CLONE_USER:
            n = ent["user"]
        else:
            if not ent and len(reg) >= self.max_clones:
                return "clone_limit"
            n = self._create_user(cid)
            if n is None:
                return "failed"
            reg[cid] = {"pkg": pkg, "user": n, "created": self.now()}
            self._save(reg)
        if reg[cid].get("pkg") != pkg:
            return "failed"          # a clone id belongs to one package
        self.run("am start-user %d" % n)
        if not any(l.strip().startswith("package:") for l in self.run("pm path --user %d %s" % (n, pkg)).splitlines()):
            self.run("cmd package install-existing --user %d %s" % (n, pkg))
            if not any(l.strip().startswith("package:") for l in self.run("pm path --user %d %s" % (n, pkg)).splitlines()):
                return "failed"
        if not self._switch(n):
            return "switch_failed"
        out = self.run("cmd package resolve-activity --brief --user %d -c android.intent.category.LAUNCHER %s" % (n, pkg))
        comp = next((l for l in reversed([x.strip() for x in out.splitlines()]) if COMP_RE.fullmatch(l)), None)
        if not comp:
            return "no_launcher"
        low = self.run("am start --user %d -n %s" % (n, comp)).lower()
        return "failed" if ("error" in low or "does not exist" in low or "exception" in low) else "started"

    def list(self):
        return self._load()
