import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import clone as C

class FakeAndroid:
    """Mini Android with the quirks seen on the real device:
    users + names, fw.max_users limit, switch ignored if within 5s of the previous one,
    app start lost if issued within 3s of a switch, window focus tracking, fake clock."""
    def __init__(self, pkgs=("com.good.app",), nolauncher=()):
        self.users = {0: "Owner"}; self.cur = 0; self.max_users = 1; self.next = 10
        self.inst = {p: {0} for p in pkgs}; self.nolauncher = set(nolauncher)
        self.log = []; self.t = 1000.0; self.last_switch = None; self.focus = "com.android.launcher3"
        self.ignore_all_switch = False
    def advance(self, s): self.t += s
    def run(self, cmd):
        self.log.append(cmd)
        if cmd.startswith("setprop fw.max_users "): self.max_users = int(cmd.split()[-1]); return ""
        if cmd == "pm list users":
            return "Users:\n" + "".join("\tUserInfo{%d:%s:c13} running\n" % (u, n) for u, n in sorted(self.users.items()))
        if cmd.startswith("pm create-user "):
            if len(self.users) >= self.max_users: return "Error: couldn't create User.\n"
            n = self.next; self.next += 1; self.users[n] = cmd.split(" ", 2)[2]; return "Success: created user id %d\n" % n
        if cmd == "am get-current-user": return "%d\n" % self.cur
        if cmd.startswith("am switch-user "):
            n = int(cmd.split()[-1])
            recent = self.last_switch is not None and self.t - self.last_switch < 5
            if n in self.users and not recent and not self.ignore_all_switch:
                self.cur = n; self.last_switch = self.t; self.focus = None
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
        if cmd == "input keyevent 3":
            if self.last_switch is None or self.t - self.last_switch >= 3: self.focus = "com.android.launcher3"
            return ""
        if cmd.startswith("am start --user "):
            u = int(cmd.split()[3]); p = cmd.split()[-1].split("/")[0]
            lost = self.last_switch is not None and self.t - self.last_switch < 3
            if not lost and u == self.cur: self.focus = p
            return "Starting: Intent\n"
        if cmd.startswith("dumpsys window"):
            return "  mCurrentFocus=Window{1 u%d %s/.Main}\n" % (self.cur, self.focus) if self.focus else "  mCurrentFocus=null\n"
        return ""

def mk(fa=None, max_clones=3):
    fa = fa or FakeAndroid()
    return fa, C.Clones(fa.run, max_clones=max_clones, sleep=fa.advance, clock=lambda: fa.t)

def clones(fa): return {n: u for u, n in fa.users.items() if n.startswith("clone-")}

def test_first_clone_creates_named_user_and_gets_focus():
    fa, c = mk()
    assert c.launch("com.good.app", "c1") == "started"
    assert fa.max_users == 4 and fa.cur >= 10 and fa.focus == "com.good.app"
    assert "clone-c1" in clones(fa) and fa.cur in fa.inst["com.good.app"]

def test_registry_is_the_android_user_list_survives_new_gateway():
    fa, c = mk(); c.launch("com.good.app", "c1"); u = fa.cur
    c2 = C.Clones(fa.run, sleep=fa.advance, clock=lambda: fa.t)     # new gateway process, no file
    assert c2.launch("com.good.app", "c1") == "started" and fa.cur == u and len(fa.users) == 2

def test_two_clones_two_users_back_to_back_switch_settles():
    fa, c = mk(); assert c.launch("com.good.app", "a") == "started"
    assert c.launch("com.good.app", "b") == "started"        # switch right after another: needs the settle wait
    assert len(fa.users) == 3 and fa.cur >= 11

def test_limit():
    fa, c = mk(max_clones=2)
    assert c.launch("com.good.app", "a") == "started" and c.launch("com.good.app", "b") == "started"
    assert c.launch("com.good.app", "c") == "clone_limit" and len(fa.users) == 3
    assert c.launch("com.good.app", "a") == "started"

def test_not_installed_creates_nothing():
    fa, c = mk(); assert c.launch("com.nope.app", "a") == "not_installed" and len(fa.users) == 1

def test_validation_blocks_shell_injection():
    fa, c = mk(); n = len(fa.log)
    for p, i in [("com.a.b;id", "x"), ("com.good.app", "x;id"), ("com.good.app", ""), ("com.good.app", "a b"), ("x", "a"), (None, "a"), ("com.good.app", None), ("com.good.app", "a" * 41)]:
        assert c.launch(p, i) in ("invalid_package", "invalid_clone"), (p, i)
    assert len(fa.log) == n

def test_switch_gives_up_if_android_never_switches():
    fa, c = mk(); fa.ignore_all_switch = True
    assert c.launch("com.good.app", "a") == "switch_failed"

def test_back_to_owner_then_normal_start_is_not_lost():
    fa, c = mk(); c.launch("com.good.app", "a"); assert fa.cur >= 10
    assert c.ensure_owner() and fa.cur == 0
    assert fa.focus == "com.android.launcher3"               # HOME pressed after the switch
    fa.run("am start --user 0 -n com.good.app/.Main")        # what gw does next
    assert fa.focus == "com.good.app"

def test_lost_start_is_retried_and_reported():
    fa, c = mk(); c.launch("com.good.app", "a"); c.ensure_owner()
    fa.last_switch = fa.t                                      # start inside the transition window gets lost
    start = "am start --user 0 -n com.good.app/.Main"; fa.run(start)
    assert fa.focus != "com.good.app"
    assert c.verify("com.good.app", start) == "started"       # retry after the window works

def test_unverified_when_app_never_takes_focus():
    fa, c = mk(); fa.focus = "x.y"
    assert c.verify("com.good.app", "true") == "unverified"

def test_ensure_owner_noop_when_already_user0():
    fa, c = mk(); n = len(fa.log); assert c.ensure_owner() and not any(l.startswith(("am switch", "input")) for l in fa.log[n:])

def test_never_below_10_or_destructive():
    fa, c = mk(); c.launch("com.good.app", "a"); c.ensure_owner()
    for l in fa.log:
        assert not any(w in l for w in ("remove-user", "pm clear", "uninstall"))
        if "install-existing" in l or l.startswith("am start --user"): assert int(l.split("--user")[1].split()[0]) >= 10

def test_no_launcher():
    fa, c = mk(FakeAndroid(nolauncher=("com.good.app",))); assert c.launch("com.good.app", "a") == "no_launcher"

if __name__ == "__main__":
    n = 0
    for k, v in list(globals().items()):
        if k.startswith("test_"): v(); n += 1; print("ok", k)
    print(n, "passed")
