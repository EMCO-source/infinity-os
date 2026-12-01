# Evidence dossier: banking-app support on a cloud Android platform

Status: OPEN research requirement. Written 2026-12-01 from verified sources. Pending tests are marked PENDING. Nothing here assumes the requirement can be met.

## 1. Architectures studied and status

| Architecture | Status | Basis |
|---|---|---|
| redroid container (current) | Tested, fails | Our run of Play Integrity API Checker: BASIC, DEVICE, STRONG all fail (2026-12-01). Only empirical result so far. |
| Waydroid, Android-x86 | Theory only | Same verdict rules; community reports of failure (https://www.reddit.com/r/waydroid/comments/1s6nrti/play_integrity_on_waydroid/ ). Not tested by us. |
| Cuttlefish (Google's virtual device) | NOT RUNNABLE on our host: needs KVM, and our VM has none | Official docs: virtual device for testing, runs on Linux x86/ARM64 and cloud, needs KVM: https://source.android.com/docs/devices/cuttlefish , https://source.android.com/docs/devices/cuttlefish/get-started |
| Official Android SDK emulator, Google Play image | NOT FEASIBLE on our host (section 5) | https://developer.android.com/studio/run/managing-avds |
| Google Play Games on PC emulator | Not applicable | The only environment Google lists for MEETS_VIRTUAL_INTEGRITY, and only for games: https://developer.android.com/games/playgames/integrity |
| Real stock phone (USB/adb host, tunnel) | Not tested, no hardware yet | The route the verdict text describes: genuine certified device. Needs an owned spare phone at $0. |
| Third-party real-device clouds (e.g. Clousd physical phones) | Not tested by us | Vendor says apps still apply their own rules: https://clousd.com/ (earlier research). |

## 2. Empirical vs theoretical
- Empirical: one valid test. The live redroid with GApps copied in, Play Integrity API Checker app (~14:37 EET), all three levels fail. A second redroid clone was inconclusive (no verdict, checker found no Play Store). No other stack has been tested.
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

## 5. Additional $0 empirical tests: results (2026-12-01)
Host facts (reported by the VM agent): no /dev/kvm and no vmx/svm CPU flags, 4 CPUs shared with the live stream, about 5.9 GB RAM free, disk headroom low, docker pulls work, no java on the host.

| Test | Status | Reason |
|---|---|---|
| Live redroid, Play Integrity API Checker (~14:37 EET) | DONE: BASIC fail, DEVICE fail, STRONG fail | Only empirical integrity result so far. |
| A: official Android SDK emulator, x86_64 Play image | NOT FEASIBLE on this host | No /dev/kvm (software emulation would load the 4 CPUs shared with the live stream), disk headroom under the test threshold, no java on the host, no throwaway Google account available for Play sign-in. Not a failed test, a test not run. |
| B: second redroid from a clone of the live /data | INCONCLUSIVE, not a fail | Restored gsf/gms/vending boot fine and Play Store 54.4.11 installed with the same signature as live, yet the checker returned PLAY_STORE_NOT_FOUND (-2, "Phonesky is not installed"), so no verdict was produced. |
| Cuttlefish | NOT RUNNABLE | Needs KVM per https://source.android.com/docs/devices/cuttlefish/get-started and https://android.googlesource.com/device/google/cuttlefish/ |

Engineering finding from B: a /data clone does not carry Google's per-device Play services registration. Registration is per device, so each new device needs its own registration step. Recorded in the architecture doc.

Still open (PENDING): Test A on a host with KVM, disk, java and a throwaway Google account; Test B redone after a proper Google registration of the second instance (own throwaway account, not the live one); any real-device test. Runbook for A (kept for a suitable host): install command-line tools from https://developer.android.com/studio, `sdkmanager "system-images;android-35;google_apis_playstore;x86_64"` (avoid API 37 images before revision 5: https://developer.android.com/studio/run/emulator-troubleshooting ), create an AVD, run headless, install the checker, record the three verdicts, delete the images.

Recording format for later tests: date, stack, build/image id, KVM yes/no, Play services yes/no, BASIC/DEVICE/STRONG pass or fail or no verdict, screenshot path, cleanup done.

## 6. Conclusion so far
Banking-app support is unproven on any virtual stack and the only measured stack failed. A real, certified, unmodified phone is the only configuration the official documents describe as passing DEVICE. Whether Cash App or Chime accept it, and whether a hosted phone is acceptable under their terms, remain open.
