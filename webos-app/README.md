# webos-app

The INFINITY OS web app (login, home screen, store, Android page).

- `server.py`: token login and per-user state store (Python standard library only, runs on 127.0.0.1:8055).
- `web/login.html`, `web/home.html`: login and home screen.
- `web/android.html`: after a login check it opens the streamed Android panel (see ../GATEWAY.md).

User data lives in `data/` and is not committed.
