import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import launcher as L

def fake(installed_pkgs, resolved):
    log = []
    def run(cmd):
        log.append(cmd)
        if cmd.startswith("pm path "):
            p = cmd.split()[-1]
            return "package:/data/app/%s/base.apk\r\n" % p if p in installed_pkgs else ""
        if cmd.startswith("cmd package resolve-activity"):
            p = cmd.split()[-1]
            c = resolved.get(p)
            return ("priority=0 preferredOrder=0\r\n  %s\r\n" % c) if c else "No activity found\r\n"
        if cmd.startswith("am start -n "):
            return "Starting: Intent { cmp=%s }\r\n" % cmd.split()[-1]
        return ""
    return run, log

def test_started():
    run, log = fake({"com.android.chrome"}, {"com.android.chrome": "com.android.chrome/com.google.android.apps.chrome.Main"})
    r = L.launch(run, "com.android.chrome")
    assert r["status"] == "started" and r["component"].startswith("com.android.chrome/"), r
    assert any(c.startswith("am start -n com.android.chrome/") for c in log)

def test_not_installed_no_am_start():
    run, log = fake(set(), {})
    assert L.launch(run, "com.squareup.cash")["status"] == "not_installed"
    assert not any(c.startswith("am start") for c in log)

def test_no_launcher():
    run, _ = fake({"com.x.y"}, {})
    assert L.launch(run, "com.x.y")["status"] == "no_launcher"

def test_injection_rejected():
    run, log = fake(set(), {})
    for bad in ["com.a.b; rm -rf /", "a b", "com.a.b\n id", "$(id)", "", None, "x", "com..a", "a" * 300]:
        assert L.launch(run, bad)["status"] == "invalid_package", bad
    assert log == []

def test_failed_start():
    def run(cmd):
        if cmd.startswith("pm path"): return "package:/x\n"
        if cmd.startswith("cmd package"): return "  com.a.b/.Main\n"
        return "Error type 3\nError: Activity class {com.a.b/.Main} does not exist.\n"
    assert L.launch(run, "com.a.b")["status"] == "failed"

def test_adb_runner_builds_argv():
    seen = []
    run = L.adb_runner("adb", "127.0.0.1:5555", lambda a: seen.append(a) or "")
    run("pm path com.a.b")
    assert seen == [["adb", "-s", "127.0.0.1:5555", "shell", "pm path com.a.b"]]

if __name__ == "__main__":
    n = 0
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v(); n += 1; print("ok", k)
    print(n, "passed")
