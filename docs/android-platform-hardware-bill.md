# Hardware bill: first physical-device node

Status: research, 2026-12-01. No purchases made. Prices come from third-party listing and review sites seen on 2026-11-30/12-01, not from the vendors' own stores, so confirm before buying. Items marked ASSUMPTION are ours.

## Node shopping list (10 phones, 1 adb host)

| Item | Pick | Price | Source / note |
|---|---|---|---|
| Phone (option A, safest) | Google Pixel 9a, new, unlocked, 128GB | $499 list | https://rottenwifi.com/google-pixel-9a-review-still-a-great-phone-under-500-if-discounted-in-2026/ . Pixel 8 and later get 7 years of updates from launch (https://mxmob.com/blog/check-used-pixel-before-buying ), so about 2032. |
| Phone (option B, cheaper) | Google Pixel 8a, renewed | $258 to $300 | https://www.basketprice.com/p/google-pixel-8a-128gb-bay-unlocked-renewed . Updates until about May 2031 per https://www.smarterphone.co/pixel-8a-dumb-phone . Risk: a refurbished unit may not have factory firmware or a locked bootloader. Check before use. |
| Phone (option C) | Samsung Galaxy A16 5G | about $170 to $200 new | https://rottenwifi.com/samsung-galaxy-a16-5g-review-is-it-any-good-in-the-us/ . Updates reported until Oct 2030 (https://www.smarterphone.co/galaxy-a16-5g-dumb-phone , third party). Weaker CPU, less proven for streaming. |
| adb host | Raspberry Pi 5 8GB, or a mini PC | Pi 5 8GB $175 official, $200 on Amazon; mini PC about $339 | https://www.techradar.com/pro/raspberry-pi-5-price-hike-means-the-16gb-model-now-costs-three-times-what-it-did-at-launch-and-of-course-the-global-ram-shortage-is-to-blame , https://www.basketprice.com/p/raspberry-pi-5-8gb-model-sc1112-64-bit-quad-core-arm-cortex , https://homeautocentral.com/beelink-mini-pc-home-assistant/ . Pi prices are inflated by the RAM shortage, so a mini PC is a fair alternative. |
| Powered USB hub | 10-port, 60W (Sabrent HB-B7C3 or similar) | about $50 ASSUMPTION | model named at https://www.laptopbee.com/best-powered-usb-hubs/ ; price not confirmed. Note: 60W for 10 charging phones is tight, use one hub per 5 to 7 phones or a charging-grade hub. |
| Cables, power strip, shelf | 10 short USB-C cables, strip | about $60 ASSUMPTION | |
| Tunnel | WireGuard (free) | $0 | |
| Phone SIM/data | none, Wi-Fi/Ethernet only | $0 | SMS/carrier features are out of scope. |

Verified-on-hardware before any buying: that stock firmware with a locked bootloader returns DEVICE (and STRONG on Android 13+) in the Play Integrity checker. See the requirements doc.

## Monthly cost model

Assumptions (all ASSUMPTION, adjust): 36-month depreciation; one host plus one hub per 10 phones ($50 hub, $200 host); power $0.50 per phone per month; internet $60 per site per month with 5 nodes per site; one cloud relay VM at $100 per month per 25 devices. Real VM pricing and bandwidth were not researched.

| Devices | Phone | Upfront | Monthly | Per device per month |
|---|---|---|---|---|
| 10 | Pixel 9a $499 | $5,240 | $311 | $31.1 |
| 50 | Pixel 9a $499 | $26,200 | $1,013 | $20.3 |
| 100 | Pixel 9a $499 | $52,400 | $2,026 | $20.3 |
| 10 | Pixel 8a renewed $258 | $2,830 | $244 | $24.4 |
| 50 | Pixel 8a renewed $258 | $14,150 | $678 | $13.6 |
| 100 | Pixel 8a renewed $258 | $28,300 | $1,356 | $13.6 |

Reference: Clousd rents a physical phone at $59 per 30 days plus $2.50/GB data (https://clousd.com/pricing/). Our per-device cost is well under that at 50+ devices, before labor, spares, and failures (not modeled).

## Notes
- A smaller start is one phone plus the existing VM as the router: about $499 plus a Pi or an existing PC, to prove the Play Integrity result and the end-to-end flow before scaling.
- Total cost excludes the end user's own account eligibility needs (US residency for Cash App and Chime, see requirements doc).
