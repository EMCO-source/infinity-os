"""Device registry: JSON file, atomic writes, simple file lock. Stdlib only."""
import json, os, time, fcntl, contextlib

STATES = ("free", "leased", "resetting", "unhealthy", "disabled")

@contextlib.contextmanager
def _lock(path):
    with open(path + ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)

class Registry:
    def __init__(self, path):
        self.path = path

    def _read(self):
        with open(self.path) as f:
            return json.load(f)

    def _write(self, data):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, self.path)

    def devices(self):
        return self._read()["devices"]

    def sessions(self):
        return self._read().setdefault("sessions", {})

    def update(self, fn):
        """Run fn(data) under the lock, then save. Returns fn's result."""
        with _lock(self.path):
            data = self._read()
            data.setdefault("sessions", {})
            res = fn(data)
            self._write(data)
            return res

    def set_state(self, dev_id, state, **extra):
        assert state in STATES, state
        def fn(d):
            for dev in d["devices"]:
                if dev["id"] == dev_id:
                    dev["state"] = state
                    dev.update(extra)
                    return True
            raise KeyError(dev_id)
        return self.update(fn)

    def get(self, dev_id):
        for d in self.devices():
            if d["id"] == dev_id:
                return d
        raise KeyError(dev_id)
