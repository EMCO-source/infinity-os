"""Generalized watchdog: one loop over the registry. Replaces a single-device scrcpy restarter.
Checks adb liveness and the stream port; restarts the stream with backoff; marks unhealthy after N tries."""
import socket, subprocess, time, sys, os
from registry import Registry
import adapters

def port_open(host, port, timeout=2):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False

class Watchdog:
    def __init__(self, registry, restart_stream=None, max_tries=3, backoff=30, now=time.time):
        self.reg, self.restart_stream = registry, restart_stream
        self.max_tries, self.backoff, self.now = max_tries, backoff, now
        self.fails = {}   # id -> (count, last_try)

    def check(self, entry):
        if entry["state"] == "disabled":
            return "skip"
        dev = adapters.make(entry)
        dev.connect()
        alive = dev.is_alive()
        host, port = dev.stream_endpoint()
        stream_ok = port_open(host, port) if entry.get("stream") else True
        if alive and stream_ok:
            self.fails.pop(entry["id"], None)
            if entry["state"] == "unhealthy":
                self.reg.set_state(entry["id"], "free", last_check=self.now(), health="ok")
            else:
                self.reg.set_state(entry["id"], entry["state"], last_check=self.now(), health="ok")
            return "ok"
        n, last = self.fails.get(entry["id"], (0, 0))
        if self.now() - last < self.backoff * (2 ** n) and n:
            return "backoff"
        n += 1
        self.fails[entry["id"]] = (n, self.now())
        if alive and not stream_ok and self.restart_stream:
            self.restart_stream(entry)           # leased devices: log session impact
            result = "restarted_stream"
        elif alive:
            result = "stream_down"     # adb fine, stream port closed, no restart command configured
        else:
            result = "adb_down"
        if n >= self.max_tries:
            self.reg.set_state(entry["id"], "unhealthy", last_check=self.now(), health=result)
            return "unhealthy"
        self.reg.set_state(entry["id"], entry["state"], last_check=self.now(), health=result)
        return result

    def run_once(self):
        return {d["id"]: self.check(d) for d in self.reg.devices()}

    def loop(self, interval=15):
        while True:
            print(self.run_once(), flush=True)
            time.sleep(interval)

if __name__ == "__main__":
    reg = Registry(os.environ.get("REGISTRY", "devices.json"))
    cmd = os.environ.get("STREAM_RESTART_CMD")   # e.g. "docker restart scrcpy-{id}"; empty = no restart
    def restart(entry):
        if cmd:
            subprocess.run(cmd.format(**entry), shell=True)
    Watchdog(reg, restart if cmd else None).loop()
