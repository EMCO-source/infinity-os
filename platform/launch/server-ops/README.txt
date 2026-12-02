Production locations on the VM host (smol machine mach-47a6...), state as of 2026-12-02 04:50 EET
wd.sh            /root/wd.sh, bind-mounted to /wd.sh in container scwd. Re-pushes scrcpy jar, starts server, video probe every ~90s (3 fails kill scrcpy server), reaps CleanUp orphans. Restart: docker restart scwd.
tunwd.py         /root/tunwd.py, runs in container tunwd (run-tunwd.sh). Restarts cf after 3 bad checks (tunnel not ready, request errors, public 302 / 697KB /_probe.bin slow or failing), 5 min cooldown.
nginx.conf       container gwng /etc/nginx/nginx.conf (host network, port 8080). Includes location = /_probe.bin (unauthenticated, proxies ws:8000/bundle.js).
run-cf-http2.sh  how cf runs now (HTTP/2). Needs TUNNEL_TOKEN (not stored). cf-rollback.sh restores the stopped QUIC container cf-old-quic.
cf-rollback.sh   /root/cf-rollback.sh
gw.py, app.html  NOT copied here: take the served ones from /storage/gw (bind-mounted into gwpy as /gw.py and /app.html). gw.py reads app.html on every request; gw.py changes need docker restart gwpy.
Also: [ctl] logging patch removed from ws (index.js restored from index.js.pre-ctl, ws restarted 4:48). Full snapshot incl. container settings: /storage/gw/state-20261202/.
