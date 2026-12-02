#!/bin/sh
docker rm -f tunwd >/dev/null 2>&1 || true
docker run -d --name tunwd --network host --restart unless-stopped -v /root/tunwd.py:/tunwd.py:ro -v /var/run/docker.sock:/var/run/docker.sock -v /usr/bin/docker:/usr/bin/docker:ro python:3-slim python3 -u /tunwd.py
