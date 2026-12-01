"""Drop-in helper for gw.py. Replace the hardcoded adb endpoint with:

    from gw_target import target_for_request
    adb_endpoint = target_for_request(headers)   # raises PermissionError if no valid session

Behavior with a single-entry registry is the same as today's hardcoded redroid."""
import os
from registry import Registry
from router import Router

_reg = Registry(os.environ.get("REGISTRY", "/storage/gw/devices.json"))
_router = Router(_reg, os.environ["GW_SECRET"])

def target_for_request(headers):
    tok = headers.get("X-Session-Token", "")
    p = _router.verify(tok)
    if not p:
        raise PermissionError("invalid or expired session")
    _router.touch(tok)
    return _reg.get(p["dev"])["adb"]
