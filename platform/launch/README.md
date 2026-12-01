# Launch route: one click on an app tile opens that app in the stream

Status: code and tests only. NOT deployed. Deploy waits for the owner's restart window.

## What changed (gw.py, against the live 104-line file, kept as gw/gw.orig.py)
`gw/gw-launch.diff` (apply: `patch gw.py < gw-launch.diff`; revert: `patch -R`, or restore the backup). Full copy: `gw/gw.patched.py`.
- `GET /launch?pkg=<id>`: validates the package id, checks `pm path` (installed), resolves the launcher activity, runs `am start -n`, never raises (TimeoutExpired is caught, returns failed).
  - started -> 302 `/` (stream, no query, so refresh does not relaunch)
  - not installed -> 302 `https://app.infinityos.de5.net/home.html?notice=not_installed&pkg=...`
  - no launcher / failed -> 302 same with `notice=cannot_open`
  - invalid package -> 400. Add `&json=1` to get `{"status": ...}` for testing.
- Token: `/launch?...&t=TOKEN` sets the existing `inf_t` cookie and 302s to the same URL without `t`.
- `emulator-5554` was in 3 call sites: now one `TARGET` (env `GW_ADB`, default unchanged).
- `GW_LEGACY_LAUNCH` (default `1`): the old `GET /?pkg=` launch stays ON so nothing breaks when this is deployed first. Set `0` after the client change to stop launch-on-refresh.

## Client (static files for app.infinityos.de5.net)
- `client/android.html`: pkg set -> redirect to `panel.../launch?pkg=..&t=..`; no pkg -> stream as before.
- `client/home.html`: shows a toast for `?notice=...` after a failed launch and cleans the URL.
(diffs: `client/*.diff`)

## Deploy order (each step reversible)
1. Back up `/storage/gw/gw.py`. Apply gw-launch.diff. Restart gwpy only (needs owner approval). Check: `curl -s '127.0.0.1:8081/launch?pkg=com.android.chrome&json=1'` on the VM (behind no auth it returns the status only if nginx is bypassed: direct to 8081) shows started.
2. nginx (gwng, live /storage/gw/nginx.conf, confirmed by VM-ops): auth_request is per location and `/launch` is NOT covered (it would fall to the catch-all and reach the stream server unauthenticated, and never reach gw.py). Apply `nginx/nginx-launch.diff` (one line: `location = /launch { auth_request /_auth; proxy_pass http://127.0.0.1:8081; add_header Cache-Control no-store always; }`), then `nginx -t` and reload gwng. Do this BEFORE step 1's restart is relied on, and test /launch without a cookie returns the login 302. Revert: `patch -R`. Not syntax-checked here (no nginx binary in my sandbox): run `nginx -t` on the VM.
3. Ship the two client files. Test one tile end to end (installed app, then a not-installed one).
4. Set `GW_LEGACY_LAUNCH=0`, restart gwpy again.
Rollback: revert nginx diff, restore the backed up gw.py (and old client files); the old `/?pkg=` path works at every step.

## Tested
Patched gw.py ran against a fake `docker` (adb stub) on ports 18081/18082: started, not installed, no launcher, injection id (400), token to cookie + clean redirect, json mode, legacy on (root still launches) and off (root does not launch). Not tested against a real device or nginx.

## Not done
Registry/router routing (`platform/gw_target.py`) is not wired: with one device it adds a dependency and a failure mode. `TARGET` is the single place to change when the router is added.
