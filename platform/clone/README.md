# Real app clones (one Android user per clone tile)

Status: v2 (fixes from the live device test). Code and tests only. NOT deployed. Deploy goes through main and the VM-ops agent.
v2 is ONE self-contained gw.py: clone.py is inlined by `build_gw.py`, so gwpy (which only bind-mounts /gw.py and /app.html) needs no new mount and no recreate.
Builds on `platform/launch/` (the /launch route and nginx block). Deploy that first, or use the full diff below.

## What "Clone" does now
Before: Clone only duplicated the tile; both tiles opened the same app, same data, same account.
Now: Clone creates a tile with its own `cloneId`. The first time it is launched, the gateway creates a separate Android user
(own `/data/user/N`, own accounts), installs the package for that user from the owner's existing install
(`install-existing`, no APK, no data copied), switches the screen to that user and starts the app there.
Later launches reuse the same user. Launching a normal tile switches back to user 0.
Facts from the VM-ops test on our redroid (Android 12): multi-user works; `fw.max_users` defaults to 1 and `setprop fw.max_users 4`
takes effect without reboot but is not persistent; only one user is on screen at a time (switch ~10 s); a new user has NO Google/Play setup
(Play sign-in per clone is untested; apps that need Play services login may need sign-in inside the clone).

## Files
- `clone.py`: logic (`Clones`), pure, takes a `run(cmd)` shell function. Source for the inlined copy; it is NOT copied to the VM. Tests: `python3 tests/test_clone.py` (13 pass; the fake Android has the quirks seen on the real device: a switch within 5 s of the last one is ignored, an `am start` right after a switch is lost, focus tracking).
- `build_gw.py`: regenerates `gw/gw.clone.py` from `platform/launch/gw/gw.patched.py` + `clone.py`.
- `gw/gw.clone.py`: live gw.py with /launch AND clone support. `gw/gw-launch-clone-full.diff` = live file -> this (apply instead of the launch diff). `gw/gw-clone-on-top-of-launch.diff` = if launch diff is already applied. Apply with `patch gw.py < file.diff` (explicit file name, header names are ignored).
- `client/home.html`, `client/android.html` (+ `.diff` vs the launch versions): Clone creates `cloneId`, launch passes `&clone=`, notice for the clone limit. These include the delete (مسح) and launch-notice changes, so they REPLACE the files in platform/launch/client.

## Behavior and statuses
`GET /launch?pkg=<pkg>&clone=<id>` -> started | unverified | not_installed | clone_limit | switch_failed | no_launcher | failed. Redirects like the launch route (started and unverified -> `/` with no error toast; others -> app home with `?notice=`). With `json=1` the real status is shown.
- `unverified` = the command was sent but `mCurrentFocus` never showed the target package within the poll window (UNVERIFIED that it opened). The gateway restarts the app once before giving up.

## v2 fixes (from the VM-ops device test)
1. Back-to-back `am switch-user` was ignored: `_switch` waits until 5 s have passed since the last switch, re-issues the switch (up to 8 tries, polling `am get-current-user` 4 x 1 s) until it takes, then sleeps 2 s.
2. After switching to user 0 the normal-tile start was lost: `ensure_owner()` switches, sends HOME (`input keyevent 3`), waits 1 s; the start comes after that.
3. Success is verified by `dumpsys window | grep mCurrentFocus` containing the package, with one restart if the first start was lost.
Expect a launch that needs a switch to take roughly 8 to 15 s. The HTTP handler blocks for that long (gw `adb()` has a 20 s timeout per call; nginx proxy_read_timeout default is 60 s).
- clone limit: `GW_MAX_CLONES` (default 3 extra users; `fw.max_users` is set to 4 = user 0 + 3). Existing clones keep working at the limit.
- registry: there is no file. Each clone user is named `clone-<cloneId>` in Android itself and found again from `pm list users`, so it survives gw restarts and reboots with nothing to write. If the user was removed, the clone gets a fresh user (old data is gone).
- boot: `fw.max_users` is re-applied at gateway start AND before every clone launch, so an Android reboot cannot break it. No watchdog change needed (optional extra: add the same setprop to scwd).
- one clone id belongs to one package. Different clone tiles = different users (cap 3 total).
- Deleting a clone tile (مسح) removes the tile only; the Android user and its data stay (so re-cloning is a new user, and the old one still counts toward the cap). To free a slot see rollback.

## Safety
- Package and clone ids are validated by regex; nothing user-controlled reaches the shell otherwise.
- No command touches users below 10; user 0 data is never modified (`pm path --user 0` is a read-only check). The code never removes a user, clears data or uninstalls.
- If the clone setup fails at startup, `CL=None`: normal tiles work as before, clone launches return `clone_unavailable`.
- Switching users changes what the stream shows for everyone using this single device. That is fine for one owner on one device; for several people on one device this feature must not be used (it matches the single-device setup today).

## Deploy (each step reversible; gwpy restart needs the owner's approval)
1. Back up `/storage/gw/gw.py`, `nginx.conf`, and note `pm list users` output.
2. Nothing to copy: `gw/gw.clone.py` is the whole gateway (replace the file gwpy mounts as /gw.py; keep the same path and name).
3. Apply `gw/gw-launch-clone-full.diff` (or the on-top diff if launch is already applied). Apply the nginx diff from platform/launch if not done yet. Restart gwpy, `nginx -t`, reload gwng.
4. Check on the VM, direct to 8081: `curl -s '127.0.0.1:8081/launch?pkg=<installed pkg>&clone=test1&json=1'` -> started; `pm list users` shows a new user; run it again -> no new user; launch without `clone` -> screen returns to user 0.
5. Ship client files, test one Clone tile end to end.
6. Verify the command forms on the device (VM-ops, read-only first): `pm create-user`, `am get-current-user`, `am switch-user N`, `cmd package install-existing --user N <pkg>`, `cmd package resolve-activity --brief --user N -c android.intent.category.LAUNCHER <pkg>`, `am start --user N -n <component>`. My tests use a simulator written from the VM-ops notes and Android's documented pm/am commands, not the real device.
Rollback: restore the backed-up gw.py and the client files. To drop clone users: `adb shell pm list users`, then `pm remove-user N` for each user named `clone-...` (deletes that clone's data; ask first), `am switch-user 0` if needed.
Optional alternative if self-contained is ever not wanted: recreate gwpy with an extra `-v /storage/gw:/storage/gw`. The current docker run flags were not shown to me (UNVERIFIED), so this is not scripted.

## Not built / open
- Per-clone IP: not built (see the earlier feasibility note: redroid VPN support unproven, free distinct IPs not available; per-container egress is the only credible route).
- Play sign-in inside a clone and whether each target app runs in a secondary user: untested.
- If the same package is not installed for user 0, clone refuses (`not_installed`).
