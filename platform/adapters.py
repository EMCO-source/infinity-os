"""Device adapters. The only code that knows what kind of device it talks to.
adb binary is configurable (ADB env var) so tests can use a fake."""
import os, shlex, subprocess

ADB = os.environ.get("ADB", "adb")

def _adb_cmd():
    # ADB may be "adb" or "sh /path/fake_adb.sh" (no exec bit needed)
    return shlex.split(ADB)

def _clean(s):
    return (s or "").replace("\r", "").strip()

def _run(args, timeout=15):
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    return p.returncode, _clean(p.stdout), _clean(p.stderr)

class AdbDevice:
    kind = "generic"
    def __init__(self, entry):
        self.entry = entry
        self.endpoint = entry["adb"]          # host:port or serial

    def adb(self, *args, timeout=15):
        return _run([*_adb_cmd(), "-s", self.endpoint, *args], timeout)

    def connect(self):
        if ":" in self.endpoint:
            return _run([*_adb_cmd(), "connect", self.endpoint])[0] == 0
        return True

    def is_alive(self):
        try:
            rc, out, _ = self.adb("shell", "echo", "ok", timeout=8)
            return rc == 0 and "ok" in out.splitlines()
        except Exception:
            return False

    def shell(self, cmd):
        return self.adb("shell", cmd)

    def tap(self, x, y):
        return self.adb("shell", "input", "tap", str(x), str(y))

    def screenshot(self, path):
        rc, _, _ = self.adb("exec-out", "screencap", "-p")
        return rc == 0

    def stream_endpoint(self):
        s = self.entry.get("stream", {})
        return s.get("host", "127.0.0.1"), s.get("scrcpy_port", 8886)

    def reset(self):
        raise NotImplementedError

class RedroidDevice(AdbDevice):
    kind = "redroid"
    def reset(self):
        # Recreating the container wipes the Google-services layer (seen 2026-12-01).
        # Safe reset: clear user apps' data only, never recreate.
        cmds = self.entry.get("reset_cmds") or ["pm list packages -3"]
        for c in cmds:
            self.shell(c)
        return True

class PhysicalDevice(AdbDevice):
    kind = "physical"
    def reset(self):
        # Never factory-reset automatically. Clear third-party app data, then go home.
        rc, out, _ = self.shell("pm list packages -3")
        for line in out.splitlines():
            pkg = line.replace("package:", "").strip()
            if pkg and pkg not in self.entry.get("keep_packages", []):
                self.shell("pm clear " + pkg)
        self.shell("input keyevent KEYCODE_HOME")
        return True

KINDS = {"redroid": RedroidDevice, "physical": PhysicalDevice}

def make(entry):
    return KINDS.get(entry["kind"], AdbDevice)(entry)
