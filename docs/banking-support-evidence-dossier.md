# Evidence dossier: banking-app support on a cloud Android platform

Status: OPEN research requirement. Written 2026-12-01 from verified sources. Pending tests are marked PENDING. Nothing here assumes the requirement can be met.

## 1. Architectures studied and status

| Architecture | Status | Basis |
|---|---|---|
| redroid container (current) | Tested, fails | Our run of Play Integrity API Checker: BASIC, DEVICE, STRONG all fail (2026-12-01). Only empirical result so far. |
| Waydroid, Android-x86 | Theory only | Same verdict rules; community reports of failure (https://www.reddit.com/r/waydroid/comments/1s6nrti/play_integrity_on_waydroid/ ). Not tested by us. |
| Cuttlefish (Google's virtual device) | UNTESTABLE on our host: needs KVM, and our VM has no /dev/kvm or vmx/svm flags | Official docs: virtual device for testing, runs on Linux x86/ARM64 and cloud, needs KVM: https://source.android.com/docs/devices/cuttlefish , https://source.android.com/docs/devices/cuttlefish/get-started |
| Official Android SDK emulator, Google Play image | PENDING test (section 5) | https://developer.android.com/studio/run/managing-avds |
| Google Play Games on PC emulator | Not applicable | The only environment Google lists for MEETS_VIRTUAL_INTEGRITY, and only for games: https://developer.android.com/games/playgames/integrity |
| Real stock phone (USB/adb host, tunnel) | Not tested, no hardware yet | The route the verdict text describes: genuine certified device. Needs an owned spare phone at $0. |
| Third-party real-device clouds (e.g. Clousd physical phones) | Not tested by us | Vendor says apps still apply their own rules: https://clousd.com/ (earlier research). |

## 2. Empirical vs theoretical
- Empirical: one test. redroid with GApps copied in, Play Integrity API Checker app, all three levels red. No other stack has been tested.
- Theoretical: everything else in this document, including why other virtual stacks are expected to fail. Expectations are not results.

## 3. Official requirements the current server cannot meet
| Requirement | Source |
|---|---|
| DEVICE: genuine certified device; on Android 13+ hardware-backed proof of locked bootloader and certified image; not an emulator that fails integrity checks | https://developer.android.com/google/play/integrity/verdicts |
| STRONG: DEVICE plus all-partition security patches within the last year (Android 13+) | same page |
| BASIC and STRONG labels only returned to apps installed from Play | same page |
| The container shares the host kernel and has no hardware key attestation of its own (inference, not an official statement) | none; inference |
| US-resident account holder (Cash App) | https://cash.app/us/en/legal/tos |
| US citizen/legal resident, SSN, US phone (Chime) | https://help.chime.com/how-do-i-open-a-chime-account-bafa327e |
Not found officially: which Play Integrity level Cash App or Chime enforce. UNVERIFIED.

## 4. Certification and support landscape for cloud Android
- GMS is not part of AOSP and is licensed by Google: https://www.android.com/gms/
- Licensed devices first become Android-compatible (CDD and CTS): https://source.android.com/docs/compatibility/overview
- The license vehicle is the Mobile Application Distribution Agreement (MADA) between Google and device makers (OEMs). Described in court and regulator records: https://www.judgments.fedcourt.gov.au/judgments/Judgments/fca/single/2025/2025fca0901 , https://assets.publishing.service.gov.uk/media/68f8b869ec6267c615ed8f7a/Annex_C_-_Google_OEMs_agreements.pdf . These are secondary sources, not Google's own page.
- Partner program docs are login-gated: https://docs.partner.android.com/gms . Whether any program exists for cloud platforms to certify virtual instances: none found in public official pages. UNVERIFIED, could be answered only by Google partner channels.
- The one official virtual-environment exception: MEETS_VIRTUAL_INTEGRITY for Google Play Games on PC, games only (link in section 1).
- Cuttlefish docs describe testing use, not production certification.

## 5. Additional $0 empirical tests (runbooks for the VM agent)
Host facts (reported by the VM agent, 2026-12-01): no /dev/kvm, no vmx/svm CPU flags, about 5.9 GB RAM free, about 8 GB disk free after cleanup, docker pulls work.

Cuttlefish: NOT runnable here. Official docs say it depends on virtualization (KVM) on the host: https://source.android.com/docs/devices/cuttlefish/get-started and https://android.googlesource.com/device/google/cuttlefish/ . Recorded as untestable, not as failed.

Precondition for every test: the live stack is not touched. Separate directory, ports and container names. Check `df -h /` first and stop if free space is under the test's need.

### Test A: Official Android SDK emulator, Google Play image, x86_64, software emulation (TCG)
Main new data point. Expect very slow boot (many minutes); allow up to 30 minutes.
1. Install command-line tools from https://developer.android.com/studio . `sdkmanager "system-images;android-35;google_apis_playstore;x86_64"` (use a stable API with a Play image; avoid API 37 images before revision 5: https://developer.android.com/studio/run/emulator-troubleshooting ). Needs several GB of disk; if free space is under 8 GB, stop and record "disk".
2. `avdmanager create avd -n itest -k "system-images;android-35;google_apis_playstore;x86_64"`.
3. Run headless without acceleration: `emulator -avd itest -no-window -no-accel -gpu swiftshader_indirect -no-audio`. Without KVM the emulator may refuse to start x86_64 guests with acceleration off; if so record the exact error as the result.
4. When `adb shell getprop sys.boot_completed` returns 1, install Play Integrity API Checker. Playing store login needs a throwaway Google account only; do not use the INFINITY, personal or server accounts. If login is not possible, record that.
5. Record the three verdicts, screenshot, image name. Delete the AVD and images afterward.
Expected (hypothesis only): fails DEVICE. Result: PENDING.

### Test B: second redroid instance (replication)
Same image as the live one, different name, port and data volume. Install the checker and record the three verdicts. Purpose: confirm the first result is not specific to one container. Expected: same failure. Result: PENDING.

### Not runnable without KVM or hardware
Cuttlefish, Waydroid on a KVM-less VPS kernel features (binder), and any real-device test.

### Recording format
Append to docs/banking-support-test-log.md: date, stack, build/image id, KVM yes/no, Play services yes/no, BASIC/DEVICE/STRONG pass or fail, screenshot path, disk used, cleanup done.

## 6. Conclusion so far
Banking-app support is unproven on any virtual stack and the only measured stack failed. A real, certified, unmodified phone is the only configuration the official documents describe as passing DEVICE. Whether Cash App or Chime accept it, and whether a hosted phone is acceptable under their terms, remain open.
