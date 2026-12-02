#!/bin/sh
# cloudflared tunnel over HTTP/2 (QUIC stalled large responses). TOKEN comes from the Cloudflare tunnel config; not stored here.
: "${TUNNEL_TOKEN:?set TUNNEL_TOKEN}"
docker rm -f cf >/dev/null 2>&1 || true
docker run -d --name cf --network host --restart unless-stopped cloudflare/cloudflared:latest tunnel --no-autoupdate --protocol http2 run --token "$TUNNEL_TOKEN"
