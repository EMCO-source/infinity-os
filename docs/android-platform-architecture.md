# Android Cloud Platform: Architecture

Status: design, 2026-12-01. CAVEAT: the current gateway internals (/storage/gw/gw.py, scwd watchdog config) were NOT re-verified when this was written. Descriptions of them come from earlier notes: an HTTP `/in` plus WebSocket `/inws` input gateway on a persistent adb shell, a `scwd` watchdog container that restarts the scrcpy server, one redroid device. Treat those as assumptions to check before step 3.

## 1. Goals
- Users open the site, log in, and get an Android session in the browser.
- One session maps to exactly one device at a time. Sessions are isolated.
- A device can be a redroid container today or a real stock phone later. The rest of the system must not care.
- Real devices attach through an adb host over a private tunnel.
- Banking-grade apps are supported only on real certified devices (see requirements doc). No spoofing anywhere.

## 2. Components

```
Browser (panel, ws-scrcpy client)
   |  HTTPS, session cookie
Panel/API  --- auth (existing login: email+password, email code, passkey)
   |
Session Router  <----> Device Registry (SQLite or JSON file, later Postgres)
   |                         ^
   |  per-session token      | heartbeats, health
Gateway (gw.py)         Watchdog (generalized scwd)
   |  adb over TCP                 |
Device Adapter  ------------------+
   |-- RedroidAdapter  (docker, adb on 127.0.0.1:port)
   |-- PhysicalAdapter (adb host: tcp via WireGuard/Tailscale, serial)
```

## 3. Device abstraction
A device is a config entry:

```json
{ "id": "dev-redroid-1", "kind": "redroid", "adb": "127.0.0.1:5555",
  "stream": {"scrcpy_port": 8886}, "labels": ["emulated"], "state": "free" }
{ "id": "dev-pixel-1", "kind": "physical", "adb": "10.8.0.12:5555",
  "serial": "XXXX", "labels": ["certified","android15"], "state": "free" }
```

Adapter interface (the only code that knows the kind):
- `connect()`, `is_alive()`, `shell(cmd)`, `input(event)`, `screenshot()`
- `reset()`: redroid = recreate data volume; physical = remove user apps and accounts, reboot (factory reset only by operator).
- `stream_endpoint()`: where ws-scrcpy attaches.

The gateway takes its target from the registry entry bound to the session, not from a constant. A single-device install is a registry with one entry, so behavior stays the same.

## 4. Sessions and routing
- Login yields a user id. The router creates a session record `{session_id, user_id, device_id, created, last_seen}`.
- Allocation: pick the first `free` device matching requested labels (for example `certified`), mark it `leased`, return a signed short-lived token. The gateway and stream endpoints verify the token and the device binding. A user can never address another device id directly.
- Release on logout or idle timeout (default 15 min, configurable). Release triggers `reset()` then state `free`. Data is never carried between users.
- Persistence for returning users (saved state) is a later option: per-user redroid data volume, or none on physical devices.
- Queueing: if no device is free, return a queue position. No overbooking.

### Finding: Google registration is per device (2026-12-01)
A clone of the live redroid /data did not carry Google's Play services registration. gsf, gms and vending booted and Play Store 54.4.11 installed with the same signature as live, yet the Play Integrity checker returned PLAY_STORE_NOT_FOUND, so no verdict. Conclusion: registration is not portable across clones. This supports one device per session and a device registry, and means every newly attached device, virtual or physical, needs its own Google registration step before it is marked free. The registry should track a `registered` flag per device.

## 5. Pooling
Registry holds all devices with `state` in `free | leased | resetting | unhealthy | disabled`. Operator can disable a device. Pools are label filters, for example `emulated` (free tier, any apps) and `certified` (paid tier, real phones). The two have different capacity and price.

## 6. Watchdog generalization
Today: one container restarts the scrcpy server. New: one loop over the registry.
- Per device: check adb alive, check scrcpy server port, check screen frame age.
- On failure: restart the scrcpy server, then reconnect adb, then mark `unhealthy` and alert after N tries. Never restart a device that is `leased` without logging the session impact.
- Writes health and last-check time back to the registry. Rate-limited restarts (backoff).

## 7. Physical device node
- Host: small Linux box (mini PC or Raspberry Pi 5 class) with powered USB hub, runs `adb` server and the tunnel client.
- Tunnel: WireGuard from node to the GCP VM. adb is exposed only on the tunnel interface, never on the public internet.
- Phones: stock firmware, bootloader locked, developer options and USB debugging on, adb authorized to the host key. Screen stays on while charging. Security patches kept current.
- Because the phone has a real SIM slot or none, SMS or carrier features are a separate decision (not covered here).

## 8. Scaling model (estimates, to be measured in the POC)
- Redroid: bounded by CPU, RAM, and disk of the VM. Rule of thumb to test: one container needs roughly 1 to 2 vCPU and 2 to 3 GB RAM when active. The current VM size and 78% disk use limit it to a few containers. Measure before promising numbers. UNVERIFIED.
- Physical: one adb host handles roughly 10 to 20 phones per hub by USB bandwidth. Shard by adb host; the registry already holds the host.
- Shard the router when one VM's CPU for encoding streams is the limit. Streams are the main cost, not adb.
- State store moves from file to Postgres when more than one router instance exists.

## 9. Security
- Per-session signed token, bound to user and device, short expiry.
- Gateway rejects input for a device not bound to the caller's session.
- Tunnel-only adb, no public adb port, secrets in a vault, none in the repo.
- Audit log of session start/stop per device.
- No component modifies device identity, location, or attestation.

## 10. Build order
1. Registry file + adapter interface; gateway reads its target from it (single redroid entry, no behavior change).
2. Router with token binding for two redroid devices.
3. Generalized watchdog.
4. Physical adapter and tunnel when hardware exists.
