import json, os, shutil, sys, tempfile, threading, socket, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
tmp = tempfile.mkdtemp()
os.environ["FAKE_DIR"] = tmp
os.environ["ADB"] = "sh " + os.path.join(os.path.dirname(__file__), "fake_adb.sh")
import adapters; adapters.ADB = os.environ["ADB"]
from registry import Registry
from router import Router, NoDeviceFree
from watchdog import Watchdog

def listener():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(5); return s

class T(unittest.TestCase):
    def setUp(self):
        for f in os.listdir(tmp): os.remove(os.path.join(tmp, f))
        self.s1, self.s2 = listener(), listener()
        data = {"devices": [
          {"id": "a", "kind": "redroid", "adb": "127.0.0.1:5555", "state": "free", "labels": ["emulated"],
           "stream": {"host": "127.0.0.1", "scrcpy_port": self.s1.getsockname()[1]}},
          {"id": "b", "kind": "physical", "adb": "SERIAL2", "state": "free", "labels": ["certified"],
           "keep_packages": ["com.keep.b"], "stream": {"host": "127.0.0.1", "scrcpy_port": self.s2.getsockname()[1]}}],
          "sessions": {}}
        self.path = os.path.join(tmp, "reg.json"); json.dump(data, open(self.path, "w"))
        self.reg = Registry(self.path); self.now = [1000.0]
        self.r = Router(self.reg, "secret", ttl=600, idle=100, now=lambda: self.now[0])
    def tearDown(self): self.s1.close(); self.s2.close()

    def test_two_users_two_devices(self):
        u1 = self.r.acquire("alice"); u2 = self.r.acquire("bob")
        self.assertNotEqual(u1["device_id"], u2["device_id"])
        with self.assertRaises(NoDeviceFree): self.r.acquire("carol")
        self.assertEqual(self.r.acquire("alice")["device_id"], u1["device_id"])  # same session

    def test_labels(self):
        self.assertEqual(self.r.acquire("x", ["certified"])["device_id"], "b")

    def test_token_bound_and_tamper(self):
        t = self.r.acquire("alice")["token"]
        self.assertIsNotNone(self.r.verify(t))
        self.assertIsNone(self.r.verify(t[:-2] + "00"))
        self.assertIsNone(self.r.verify("junk"))

    def test_release_resets_and_frees(self):
        u = self.r.acquire("alice", ["certified"])
        calls = []
        self.r.release(u["session_id"], lambda e: calls.append(e["id"]) or adapters.make(e).reset())
        self.assertEqual(calls, ["b"]); self.assertEqual(self.reg.get("b")["state"], "free")
        self.assertIsNone(self.r.verify(u["token"]))
        log = open(os.path.join(tmp, "SERIAL2.log")).read()
        self.assertIn("pm clear com.example.a", log); self.assertNotIn("pm clear com.keep.b", log)

    def test_expiry(self):
        u = self.r.acquire("alice"); self.now[0] += 500
        self.assertEqual(self.r.expire_idle(), [u["session_id"]])

    def test_expired_token(self):
        t = self.r.acquire("alice")["token"]; self.now[0] += 601
        self.assertIsNone(self.r.verify(t))

    def test_watchdog(self):
        restarted = []
        w = Watchdog(self.reg, restart_stream=lambda e: restarted.append(e["id"]), max_tries=2, backoff=0, now=lambda: self.now[0])
        self.assertEqual(w.run_once(), {"a": "ok", "b": "ok"})
        self.s1.close()                                     # stream for a dies
        self.assertEqual(w.run_once()["a"], "restarted_stream"); self.assertEqual(restarted, ["a"])
        self.assertEqual(w.run_once()["a"], "unhealthy"); self.assertEqual(self.reg.get("a")["state"], "unhealthy")
        w2 = Watchdog(self.reg, restart_stream=None, backoff=0, now=lambda: self.now[0])
        self.reg.set_state("a", "free")
        self.assertEqual(w2.run_once()["a"], "stream_down")
        open(os.path.join(tmp, "SERIAL2.down"), "w").close() # b adb offline
        self.assertEqual(w.run_once()["b"], "adb_down")

class CRLF(unittest.TestCase):
    def test_crlf_output(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "crlf_adb.sh")
        open(p, "w").write("#!/bin/sh\nprintf 'ok\\r\\n'\n")
        adapters.ADB = "sh " + p
        try:
            self.assertTrue(adapters.AdbDevice({"id": "x", "adb": "emulator-5554"}).is_alive())
        finally:
            adapters.ADB = os.environ["ADB"]

if __name__ == "__main__": unittest.main(verbosity=2)
