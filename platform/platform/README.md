# platform/: device registry, session router, watchdog

Stdlib-only Python 3. Not yet deployed. Tested locally against a fake adb (tests/fake_adb.sh).

## Files
- registry.py: JSON device registry with file lock and atomic writes. States: free, leased, resetting, unhealthy, disabled.
- adapters.py: AdbDevice, RedroidDevice, PhysicalDevice. adb binary comes from env ADB. A physical phone is just a registry entry with kind "physical".
- router.py: acquire/release sessions, HMAC-signed tokens bound to session, user and device, idle expiry.
- watchdog.py: one loop over all devices. Checks adb and the stream port, restarts the stream with backoff, marks unhealthy after 3 tries.
- gw_target.py: helper for gw.py to get its adb endpoint from a session token instead of a constant.
- devices.example.json: two redroid entries.

## Run the tests (no VM impact)
    chmod +x tests/fake_adb.sh
    python3 tests/test_platform.py

## Deploy steps for the VM agent (do NOT do this to the live system without the owner's go)
1. Copy platform/ to /storage/platform/ (new directory, nothing overwritten). `cp devices.example.json /storage/gw/devices.json`, edit to the one real redroid entry only (adb endpoint, scrcpy port). Keep state "free".
2. Dry run, no restart: `REGISTRY=/storage/gw/devices.json python3 -c "import watchdog,registry; print(watchdog.Watchdog(registry.Registry('/storage/gw/devices.json')).run_once())"`. Expect {"dev-redroid-1": "ok"}. Without STREAM_RESTART_CMD it never restarts anything.
3. Make a copy of gw.py (gw_new.py). Replace the hardcoded adb endpoint with `target_for_request(self.headers)` from gw_target.py (needs env GW_SECRET and REGISTRY). Run it on a spare port and test with a token from `Router.acquire`.
4. Only after the owner agrees: one verified restart to swap gw.py. Keep the old file as gw_old.py for rollback.
5. Replace the scwd watchdog with watchdog.py only after the dry run matches scwd's behavior. Set STREAM_RESTART_CMD to the same command scwd uses.
Assumption flagged: gw.py internals were not read when this code was written, so step 3 needs a human read of gw.py first.

## Reset behavior
Release never recreates a container and never factory-resets a phone. Redroid reset runs only commands listed in the entry's reset_cmds. Physical reset clears third-party app data except keep_packages.
