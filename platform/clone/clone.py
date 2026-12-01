"""Real app clones for the stream gateway: one extra Android user per clone tile.

Isolation: each clone tile gets its own Android user (separate /data/user/N, separate accounts).
Only one user is on screen at a time, so launching a clone switches to its user first,
and launching a normal tile switches back to user 0 (ensure_owner).

No state file: the clone registry IS the Android user list. A clone user is named "clone-<cloneId>",
so clones survive gateway restarts, container recreates and Android reboots (Android keeps users).

Pure logic: `run(cmd) -> str` runs one device shell command (adb shell <cmd>) and returns stdout.
Safety: user ids < 10 are never used by any command, user 0 data is never touched, nothing here removes
a user (rollback is manual, see README), package/clone ids are validated, clone count is capped
(GW_MAX_CLONES, default 3)."""
import os, re, threading, time

PKG_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")
CID_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")
COMP_RE = re.compile(r"[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+")
MAX_USERS_PROP = 4          # user 0 + 3 clones
FIRST_CLONE_USER = 10       # secondary users start at 10; never touch below
SETTLE_BETWEEN_SWITCHES = 5 # seconds: a switch right after another one is ignored by Android (seen on the device)

class Clones:
    def __init__(self, run, max_clones=None, sleep=time.sleep, clock=time.time):
        self.run, self.sleep, self.clock = run, sleep, clock
        self.max_clones = int(max_clones if max_clones is not None else os.environ.get("GW_MAX_CLONES", "3"))
        self.lock = threading.RLock()
        self._last_switch = None

    # ---- device helpers
    def set_max_users(self):
        """Not persistent across Android boots: call at gateway start and before every clone launch."""
        self.run("setprop fw.max_users %d" % MAX_USERS_PROP)

    def clone_users(self):
        """{clone_id: user_id} for users named clone-<id> (the registry)."""
        out = self.run("pm list users")
        return {m.group(2): int(m.group(1)) for m in re.finditer(r"UserInfo\{(\d+):clone-([A-Za-z0-9_-]+):", out)
                if int(m.group(1)) >= FIRST_CLONE_USER}

    def current_user(self):
        m = re.search(r"\d+", self.run("am get-current-user"))
        return int(m.group()) if m else None

    def _switch(self, n, attempts=8):
        """Switch the screen to user n. Android ignores a switch that follows another within a few seconds,
        so wait out the settle window first and re-issue the switch until it takes."""
        if self.current_user() == n:
            return True
        if self._last_switch is not None:
            wait = SETTLE_BETWEEN_SWITCHES - (self.clock() - self._last_switch)
            if wait > 0:
                self.sleep(wait)
        for _ in range(attempts):
            self.run("am switch-user %d" % n)
            for _ in range(4):
                self.sleep(1)
                if self.current_user() == n:
                    self._last_switch = self.clock()
                    self.sleep(2)           # transition animation, focus is null until it ends
                    return True
        return False

    def ensure_owner(self):
        """Back to user 0 before a normal tile launch. True if user 0 is on screen.
        After a real switch, press HOME so the launcher has focus before the app start."""
        with self.lock:
            cur = self.current_user()
            if cur in (None, 0):
                return True
            ok = self._switch(0)
            if ok:
                self.run("input keyevent 3")
                self.sleep(1)
            return ok

    def focused(self, pkg):
        return pkg in self.run("dumpsys window | grep mCurrentFocus")

    def verify(self, pkg, restart_cmd, polls=4):
        """started if the package has window focus; one restart if the first start was lost; else unverified."""
        for attempt in (0, 1):
            for _ in range(polls):
                if self.focused(pkg):
                    return "started"
                self.sleep(1)
            if attempt == 0:
                self.run(restart_cmd)
        return "unverified"

    def _create_user(self, cid):
        out = self.run("pm create-user clone-%s" % cid)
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

    def _has(self, n, pkg):
        return any(l.strip().startswith("package:") for l in self.run("pm path --user %d %s" % (n, pkg)).splitlines())

    def _launch(self, pkg, cid):
        # package must exist for the owner (user 0): clones copy the install, not the data
        if not self._has(0, pkg):
            return "not_installed"
        self.set_max_users()
        users = self.clone_users()
        n = users.get(cid)
        if n is None:
            if len(users) >= self.max_clones:
                return "clone_limit"
            n = self._create_user(cid)
            if n is None:
                return "failed"
        self.run("am start-user %d" % n)
        if not self._has(n, pkg):
            self.run("cmd package install-existing --user %d %s" % (n, pkg))
            if not self._has(n, pkg):
                return "failed"
        if not self._switch(n):
            return "switch_failed"
        out = self.run("cmd package resolve-activity --brief --user %d -c android.intent.category.LAUNCHER %s" % (n, pkg))
        comp = next((l for l in reversed([x.strip() for x in out.splitlines()]) if COMP_RE.fullmatch(l)), None)
        if not comp:
            return "no_launcher"
        start = "am start --user %d -n %s" % (n, comp)
        low = self.run(start).lower()
        if "error" in low or "does not exist" in low or "exception" in low:
            return "failed"
        return self.verify(pkg, start)
