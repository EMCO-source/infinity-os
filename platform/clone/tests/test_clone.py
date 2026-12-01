import sys, os, json, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import clone as C

class FakeAndroid:
    """Mini Android: users, current user, per-user package installs, fw.max_users limit."""
    def __init__(self, pkgs=("com.good.app",), nolauncher=()):
        self.users = {0}; self.cur = 0; self.max_users = 1; self.next = 10
        self.inst = {p: {0} for p in pkgs}; self.nolauncher = set(nolauncher)
        self.log = []; self.switch_delay = 0; self._pending = None
    def run(self, cmd):
        self.log.append(cmd)
        if self._pending is not None and cmd.startswith("am get-current-user"):
            if self.switch_delay > 0: self.switch_delay -= 1
            else: self.cur, self._pending = self._pending, None
        if cmd.startswith("setprop fw.max_users "): self.max_users = int(cmd.split()[-1]); return ""
        if cmd == "pm list users": return "Users:\n" + "".join("\tUserInfo{%d:x:c13} running\n" % u for u in sorted(self.users))
        if cmd.startswith("pm create-user "):
            if len(self.users) >= self.max_users: return "Error: couldn't create User.\n"
            n = self.next; self.next += 1; self.users.add(n); return "Success: created user id %d\n" % n
        if cmd == "am get-current-user": return "%d\n" % self.cur
        if cmd.startswith("am switch-user "):
            n = int(cmd.split()[-1])
            if n in self.users:
                if self.switch_delay: self._pending = n
                else: self.cur = n
            return ""
        if cmd.startswith("am start-user "): return "Success: user started\n"
        if cmd.startswith("pm path --user "):
            _, _, _, u, p = cmd.split(); return "package:/data/app/%s/base.apk\n" % p if int(u) in self.inst.get(p, ()) else ""
        if cmd.startswith("cmd package install-existing --user "):
            u, p = int(cmd.split()[-2]), cmd.split()[-1]
            if p in self.inst and u in self.users: self.inst[p].add(u)
            return "Package %s installed for user: %d\n" % (p, u)
        if cmd.startswith("cmd package resolve-activity"):
            p = cmd.split()[-1]
            return "  %s/.Main\n" % p if p in self.inst and p not in self.nolauncher else "No activity found\n"
        if cmd.startswith("am start --user "):
            self.started = (int(cmd.split()[3]), cmd.split()[-1]); return "Starting: Intent\n"
        return ""

def mk(fa=None, max_clones=3):
    fa = fa or FakeAndroid(); d = tempfile.mkdtemp()
    return fa, C.Clones(fa.run, os.path.join(d, "clones.json"), max_clones=max_clones, sleep=lambda s: None)

def test_first_clone_creates_user_and_starts_there():
    fa, c = mk()
    assert c.launch("com.good.app", "c1") == "started"
    assert fa.max_users == 4                       # fw.max_users set before create
    reg = c.list(); n = reg["c1"]["user"]
    assert n >= 10 and fa.cur == n and fa.started == (n, "com.good.app/.Main")
    assert n in fa.inst["com.good.app"] and reg["c1"]["pkg"] == "com.good.app"

def test_second_launch_reuses_user():
    fa, c = mk(); c.launch("com.good.app", "c1"); n = c.list()["c1"]["user"]
    assert c.launch("com.good.app", "c1") == "started"
    assert c.list()["c1"]["user"] == n and len(fa.users) == 2
    assert sum(1 for l in fa.log if l.startswith("pm create-user")) == 1

def test_two_clones_two_users():
    fa, c = mk(); c.launch("com.good.app", "a"); c.launch("com.good.app", "b")
    r = c.list(); assert r["a"]["user"] != r["b"]["user"]

def test_limit():
    fa, c = mk(max_clones=2)
    assert c.launch("com.good.app", "a") == "started" and c.launch("com.good.app", "b") == "started"
    assert c.launch("com.good.app", "c") == "clone_limit" and len(fa.users) == 3
    assert c.launch("com.good.app", "a") == "started"      # existing clones keep working

def test_not_installed_creates_nothing():
    fa, c = mk(); assert c.launch("com.nope.app", "a") == "not_installed"
    assert fa.users == {0} and c.list() == {}

def test_validation_blocks_shell_injection():
    fa, c = mk(); n = len(fa.log)
    for p, i in [("com.a.b;id", "x"), ("com.good.app", "x;id"), ("com.good.app", ""), ("com.good.app", "a b"), ("x", "a"), (None, "a"), ("com.good.app", None), ("com.good.app", "a" * 41)]:
        assert c.launch(p, i) in ("invalid_package", "invalid_clone"), (p, i)
    assert len(fa.log) == n

def test_removed_user_is_recreated():
    fa, c = mk(); c.launch("com.good.app", "a"); n = c.list()["a"]["user"]
    fa.users.discard(n); fa.cur = 0
    assert c.launch("com.good.app", "a") == "started"
    assert c.list()["a"]["user"] != n

def test_switch_waits_then_times_out():
    fa, c = mk(); fa.switch_delay = 3
    assert c.launch("com.good.app", "a") == "started"
    fa2, c2 = mk(); fa2.switch_delay = 99
    assert c2.launch("com.good.app", "a") == "switch_failed"

def test_ensure_owner_switches_back_only_when_needed():
    fa, c = mk(); c.launch("com.good.app", "a"); assert fa.cur >= 10
    assert c.ensure_owner() and fa.cur == 0
    n = len(fa.log); assert c.ensure_owner(); assert not any(l.startswith("am switch-user") for l in fa.log[n:])

def test_never_uses_user_below_10_or_removes_users():
    fa, c = mk(); c.launch("com.good.app", "a"); c.ensure_owner()
    for l in fa.log:
        assert "remove-user" not in l and "pm clear" not in l and "uninstall" not in l
        if "--user" in l: assert int(l.split("--user")[1].split()[0]) in (0, 10), l   # 0 only for the read-only pm path check

def test_clone_id_bound_to_one_package():
    fa = FakeAndroid(pkgs=("com.good.app", "com.other.app")); fa2, c = mk(fa)
    c.launch("com.good.app", "a"); assert c.launch("com.other.app", "a") == "failed"

def test_no_launcher():
    fa, c = mk(FakeAndroid(nolauncher=("com.good.app",))); assert c.launch("com.good.app", "a") == "no_launcher"

def test_corrupt_registry_file_is_survivable():
    fa, c = mk(); open(c.path, "w").write("{not json"); assert c.launch("com.good.app", "a") == "started"

if __name__ == "__main__":
    n = 0
    for k, v in list(globals().items()):
        if k.startswith("test_"): v(); n += 1; print("ok", k)
    print(n, "passed")
