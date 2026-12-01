# Real app clones (one Android user per clone tile)

Status: code and tests only. NOT deployed. Deploy goes through main and the VM-ops agent.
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
- `clone.py`: logic (`Clones`), pure, takes a `run(cmd)` shell function. Tests: `python3 tests/test_clone.py` (13 pass, use a fake Android with users, current-user switching and the fw.max_users limit).
- `gw/gw.clone.py`: live gw.py with /launch AND clone support. `gw/gw-launch-clone-full.diff` = live file -> this (apply instead of the launch diff). `gw/gw-clone-on-top-of-launch.diff` = if launch diff is already applied. Apply with `patch gw.py < file.diff` (explicit file name, header names are ignored).
- `client/home.html`, `client/android.html` (+ `.diff` vs the launch versions): Clone creates `cloneId`, launch passes `&clone=`, notice for the clone limit. These include the delete (مسح) and launch-notice changes, so they REPLACE the files in platform/launch/client.

## Behavior and statuses
`GET /launch?pkg=<pkg>&clone=<id>` -> started | not_installed | clone_limit | switch_failed | no_launcher | failed. Redirects like the launch route (started -> `/`; others -> app home with `?notice=`).
- clone limit: `GW_MAX_CLONES` (default 3 extra users; `fw.max_users` is set to 4 = user 0 + 3). Existing clones keep working at the limit.
- registry: `/storage/gw/clones.json` (`GW_CLONES`): `{clone_id: {pkg, user, created}}`, atomic writes. Android keeps the users across reboots; if a user was removed the clone gets a fresh user (old data is gone).
- boot: `fw.max_users` is re-applied at gateway start AND before every clone launch, so an Android reboot cannot break it. No watchdog change needed (optional extra: add the same setprop to scwd).
- one clone id belongs to one package. Different clone tiles = different users (cap 3 total).
- Deleting a clone tile (مسح) removes the tile only; the Android user and its data stay (so re-cloning is a new user, and the old one still counts toward the cap). To free a slot see rollback.

## Safety
- Package and clone ids are validated by regex; nothing user-controlled reaches the shell otherwise.
- No command touches users below 10; user 0 data is never modified (`pm path --user 0` is a read-only check). The code never removes a user, clears data or uninstalls.
- If `clone.py` is missing or fails to import, `CL=None`: normal tiles work as before, clone launches return `clone_unavailable`.
- Switching users changes what the stream shows for everyone using this single device. That is fine for one owner on one device; for several people on one device this feature must not be used (it matches the single-device setup today).

## Deploy (each step reversible; gwpy restart needs the owner's approval)
1. Back up `/storage/gw/gw.py`, `nginx.conf`, and note `pm list users` output.
2. Copy `clone.py` next to `gw.py` in `/storage/gw/` (the gwpy container must see that directory and be able to write `clones.json` there: VM-ops to confirm, UNVERIFIED).
3. Apply `gw/gw-launch-clone-full.diff` (or the on-top diff if launch is already applied). Apply the nginx diff from platform/launch if not done yet. Restart gwpy, `nginx -t`, reload gwng.
4. Check on the VM, direct to 8081: `curl -s '127.0.0.1:8081/launch?pkg=<installed pkg>&clone=test1&json=1'` -> started; `pm list users` shows a new user; run it again -> no new user; launch without `clone` -> screen returns to user 0.
5. Ship client files, test one Clone tile end to end.
6. Verify the command forms on the device (VM-ops, read-only first): `pm create-user`, `am get-current-user`, `am switch-user N`, `cmd package install-existing --user N <pkg>`, `cmd package resolve-activity --brief --user N -c android.intent.category.LAUNCHER <pkg>`, `am start --user N -n <component>`. My tests use a simulator written from the VM-ops notes and Android's documented pm/am commands, not the real device.
Rollback: restore gw.py (+ remove clone.py) and the client files; delete `/storage/gw/clones.json`. To drop clone users: `adb shell pm remove-user N` for each N in clones.json (deletes that clone's data; ask first), `am switch-user 0` if needed.

## Not built / open
- Per-clone IP: not built (see the earlier feasibility note: redroid VPN support unproven, free distinct IPs not available; per-container egress is the only credible route).
- Play sign-in inside a clone and whether each target app runs in a secondary user: untested.
- If the same package is not installed for user 0, clone refuses (`not_installed`).
