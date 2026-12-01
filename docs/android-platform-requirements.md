# Android Cloud Platform: Official Requirements

Status: research, 2026-12-01. Every claim has a source URL. Anything marked UNVERIFIED was not confirmed on an official page.

## 1. Play Integrity device verdicts

Source: https://developer.android.com/google/play/integrity/verdicts (fetched 2026-12-01)

| Label | What it means (official wording, condensed) |
|---|---|
| MEETS_DEVICE_INTEGRITY | Genuine, certified Android device. On Android 13+, hardware-backed proof that the bootloader is locked and the OS is a certified manufacturer image. Not met by devices with signs of attack (API hooking), compromise (root), or "not running on a physical device (such as an emulator that does not pass Google Play integrity checks)". |
| MEETS_BASIC_INTEGRITY (optional label) | Passes basic system integrity. Bootloader may be unlocked, device may be uncertified. On Android 13+ it only requires that the attestation root of trust comes from Google. |
| MEETS_STRONG_INTEGRITY (optional label) | Certified device with a recent security update. On Android 13+: needs DEVICE integrity plus security updates within the last year for all partitions (OS and vendor). On Android 12 and lower: only hardware-backed boot integrity. |
| MEETS_VIRTUAL_INTEGRITY | Only for apps released to Google Play Games for PC: an Android emulator with Google Play services that passes system integrity checks. Not a general verdict. |

Other facts from the same page:
- On Android 13+, BASIC and STRONG labels are only returned if the requesting app is licensed (installed or updated by Google Play).
- Testing advice: make sure the factory ROM is installed and the bootloader is locked.
- Each app developer decides which label to require. See https://developer.android.com/google/play/integrity/overview for the tiered enforcement guidance.

Measured result on our current redroid container (agent test, 2026-12-01, Play Integrity API Checker app): BASIC fail, DEVICE fail, STRONG fail. This is our own test, not an official source.

## 2. GMS certification and why virtual instances cannot be certified

- Android compatibility means adhering to the Compatibility Definition Document (CDD) and passing the Compatibility Test Suite (CTS). Compatible devices may then license Google Mobile Services. Source: https://source.android.com/docs/compatibility/overview
- GMS is not part of AOSP and "is only available through a license with Google". Source: https://www.android.com/gms/
- The CDD is at https://source.android.com/docs/compatibility/cdd . Partner licensing docs sit behind a partner login: https://docs.partner.android.com/gms (content not readable without sign-in, UNVERIFIED in detail).
- Inference (ours, not an official statement): the license is granted to a device maker for a specific hardware build. A container sharing a host kernel has no hardware-backed key attestation and no locked-bootloader chain, so it cannot meet the DEVICE verdict wording above. Redroid with a manually copied GApps tree is not a licensed GMS build.
- Clousd states for its own virtual phones that it does not claim device certification and that apps requiring a certified physical device may not run: https://clousd.com/solutions/security/ (reported by earlier research).

## 3. Fintech app requirements (published)

### Cash App
- Terms of Service, eligibility: user "must be a resident of the United States, at least 18 years", and must register an account. Source: https://cash.app/us/en/legal/tos
- ToS: on first use of a new device Cash App may require extra authentication, and if the account cannot be verified the user may be required to set up a new account. Source: same ToS page (section on communications and devices).
- Android version: the Cash App help pages found only state OS requirements for specific features (Tap to Pay: Android 10+ with NFC, https://cash.app/help/us/en-US/90139-set-up-tap-to-pay-on-android). A general device or root policy page was not found. UNVERIFIED: whether Cash App checks Play Integrity, and at which level. Third-party sites say it blocks rooted devices and emulators; those are not official.
- Cash App Mobile (carrier plan) needs an eSIM-capable, carrier-unlocked phone: https://cash.app/help/us/en-US/90172-get-started-with-cash-app-mobile (only relevant to that plan).

### Chime
- Opening an account needs: valid SSN, US mobile number, age 18+, US citizen or legal resident, US address. Source: https://help.chime.com/how-do-i-open-a-chime-account-bafa327e and https://www.chime.com/faq/
- Device requirements: the only published system-requirements article found is for iOS 14+ (https://help.chime.com/ios-system-requirements-for-the-chime-mobile-app-23041057). An Android requirements or integrity policy was not found. UNVERIFIED.
- Fingerprint login needs a phone with a fingerprint sensor: https://help.chime.com/how-do-i-add-fingerprint-capabilities-for-android-4acef8c8

## 4. What this means for the platform (design consequences)

1. Acceptance for financial apps is: the app's own published rules are met on a real, certified, unmodified device. Redroid is never expected to meet them.
2. Account eligibility is separate from device integrity. Both apps require US residency of the account holder. A cloud phone does not change who is eligible. Each end user must be eligible on their own account and accept the app's terms.
3. Physical-device nodes must keep factory firmware, locked bootloader, and a security patch level within the last year (for STRONG on Android 13+). Phone model choice must consider the vendor's patch support end date.
4. We do not modify, hide, or spoof device identity, location, or attestation. Doing so is outside the platform scope.
5. Clousd's own acceptable-use policy prohibits circumventing device-integrity checks (reported by earlier research, https://clousd.com/ ); our terms should say the same.

## 5. Open items (UNVERIFIED)
- Whether Cash App and Chime require any specific Play Integrity level. Only an in-app test on real hardware settles this, or a statement from the vendors.
- Whether a hosted real phone (remote user, other country IP) triggers account risk checks. Both apps' terms allow them to require extra verification.
