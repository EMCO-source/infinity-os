#!/bin/sh
docker rm -f cf >/dev/null 2>&1 || true
docker rename cf-old-quic cf
docker update --restart=unless-stopped cf >/dev/null
docker start cf
