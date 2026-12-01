# Free-path memo: banking-grade apps at $0

Date: 2026-12-01. Constraint: no new spending. Legitimate paths only (no spoofing, no hiding, no attestation bypass). Sources are linked; UNVERIFIED means not confirmed on an official page.

## Short answer
No free virtual or hosted path can pass Play Integrity DEVICE. The only $0 route is real hardware someone already owns, kept on stock firmware with a locked bootloader. Everything else can still be built and tested at $0 (gateway, router, watchdog, second redroid), and finance apps stay out of acceptance until a real phone exists.

## (a) Open-source Android distros on resources we already have
Official verdict rules: DEVICE integrity means a genuine certified device; on Android 13+ it needs hardware-backed proof of a locked bootloader and a certified manufacturer image; it fails "when the app is not running on a physical device (such as an emulator that does not pass Google Play integrity checks)". Source: https://developer.android.com/google/play/integrity/verdicts

| Option | Can pass BASIC | DEVICE | STRONG | Evidence |
|---|---|---|---|---|
| redroid (current) | No | No | No | Our own Play Integrity API Checker run on 2026-12-01: all three fail. |
| Waydroid / Android-x86 / Cuttlefish / AOSP emulator | Not expected | No | No | Same rule text above. A third-party write-up says AVD, Genymotion and similar emulators do not pass DEVICE: https://districtdroid.com/blog/play-integrity-api-real-device-vs-emulator-testing/ (third party). Reddit threads show users failing on Waydroid: https://www.reddit.com/r/waydroid/comments/1s6nrti/play_integrity_on_waydroid/ |
| Custom ROMs on a real phone (LineageOS, GrapheneOS) | UNVERIFIED | No for uncertified builds | No | Official text: BASIC allows uncertified devices and unlocked bootloaders, but Google gives "no assurances". Whether a given custom ROM returns BASIC is not stated officially. UNVERIFIED. |

Note: guides exist that claim to pass checks on rooted emulators by modifying them. That is attestation bypass, outside our scope, and not evaluated here.

Verdict: BASIC is the most a non-certified setup could ever get, and finance apps are not documented to accept it. Cash App and Chime publish no required level (UNVERIFIED, see requirements doc).

## (b) Official free programs and free cloud tiers
- GMS licensing is only for Android-compatible devices that pass CDD and CTS and sign a Google license: https://source.android.com/docs/compatibility/overview and https://www.android.com/gms/ . It is a device-maker program, so a hosting platform cannot join it for virtual instances. No free program covers this. Partner terms are behind a login: https://docs.partner.android.com/gms (UNVERIFIED in detail).
- Oracle Always Free Arm (up to 2 OCPUs, 12 GB RAM total, no SLA, idle instances can be reclaimed): runs redroid-style containers at best, which still fails DEVICE. It needs a card for sign-up (a $1 authorization): https://aicon-hub.github.io/posts/oracle-cloud-always-free-arm-server-ampere-a1-step-by-step-guide.html (third party summarizing Oracle docs). The user's prepaid cards were rejected by cloud providers before (memory), so this is likely closed anyway.
- Other free tiers (including GCP, where we already run) give virtual machines, not certified devices. Same result.
Verdict: no free program can host a certified Android.

## (c) A spare stock phone as node zero
What must be true: stock manufacturer firmware, locked bootloader, Google Play certified, Play services working.
- DEVICE: needs the above. On Android 13+ the proof is hardware-backed. For Android 12 and lower the page describes hardware-backed boot proof for STRONG only; exact DEVICE behavior on old Android is UNVERIFIED.
- STRONG on Android 13+: DEVICE plus security patches within the last year for all partitions. On Android 12 and lower there is no patch-age rule. Source: same verdicts page.
- BASIC and STRONG labels only come back for apps installed from Google Play.
Models that still get security updates (Samsung, snapshot Sept 2026): A14, A15, A16, A17, A23 5G, A25, A26, A27, A33 to A37, A54 to A57 (A53 to about spring 2027). Stopped: A12, A13, A22, A32, A51, A52, A52s, A71, A72. Source: https://therepairworks.co.uk/blog/samsung-galaxy-a-security-updates-end-dates (third party citing Samsung's list; check Samsung's own page for the owned model).
Pixels: Pixel 8 and later get 7 years from launch (Google help page cited at https://mxmob.com/blog/check-used-pixel-before-buying ). Pixel 6 is supported through 2026 and Pixel 7 through 2027, with irregular update timing lately: https://www.droid-life.com/2026/10/21/pixel-6-pixel-7-updates-schedule-missing/ .
Practical test before anything else: install "Play Integrity API Checker" from Play on the owned phone, with no changes to it. Result tells us what that exact phone can do. Only phones that show DEVICE (and STRONG if wanted) qualify.
The phone must also have: USB debugging enabled and a USB cable to an adb host (a PC or a spare Linux box we own), and stay powered and on Wi-Fi.

## (d) Hosting the phone in Egypt for the integrity test
- The official verdict page lists device, app, and account fields; none is based on IP or country. So the device-integrity test itself should not depend on where the phone sits. Inference from the documentation, not an explicit statement. UNVERIFIED that Google applies no other regional signals.
- Google Play must work on the phone in Egypt to install the checker and apps. Expected to work, not tested.
- Account eligibility and region are separate. Cash App requires a US resident account holder (https://cash.app/us/en/legal/tos); Chime requires US residency and a US phone number (https://help.chime.com/how-do-i-open-a-chime-account-bafa327e). A phone in Egypt does not change that, and we do not mask location or IP.

## Recommended $0 plan
1. Ask whether anyone has a spare stock Android phone. Run the checker app on it.
2. Meanwhile build and test the device abstraction, session router, watchdog and a second redroid (steps 3 and 4), on copies.
3. If the phone shows DEVICE, attach it as a registry entry over adb and test streaming. Run finance apps only with accounts the user is eligible for, under each app's terms.
