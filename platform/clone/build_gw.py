"""Build gw/gw.clone.py: the launch-route gw.py (platform/launch/gw/gw.patched.py) with clone.py inlined,
so gw.py stays a single file (gwpy only bind-mounts /gw.py and /app.html, it cannot see other files).
Usage: python3 build_gw.py <path to gw.patched.py from platform/launch> > gw/gw.clone.py"""
import sys, re
s = open(sys.argv[1]).read()
src = open(__file__.rsplit("/", 1)[0] + "/clone.py").read() if "/" in __file__ else open("clone.py").read()
body = src[src.index("PKG_RE ="):]            # drop the module docstring/imports, keep constants + class
def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)
rep('import time,urllib.request\n', 'import time,urllib.request,threading\n# ---- clones (inlined from platform/clone/clone.py) ----\n' + body +
    '\ntry:\n    CL=Clones(lambda c:adb(c).stdout)\n    try: CL.set_max_users()\n    except Exception: pass\nexcept Exception: CL=None   # clones disabled; normal launch unaffected\n'
    'CID_RE=re.compile(r"[A-Za-z0-9_-]{1,40}")\n# ---- end clones ----\n')
rep('def launch(pkg):', 'def launch(pkg,cid=""):')
rep('''    if len(pkg)>200 or not PKG_RE.fullmatch(pkg): return "invalid_package"
    try:
''', '''    if len(pkg)>200 or not PKG_RE.fullmatch(pkg): return "invalid_package"
    if cid:
        if not CID_RE.fullmatch(cid): return "invalid_clone"
        if CL is None: return "clone_unavailable"
        return CL.launch(pkg,cid)
    try:
        if CL is not None and not CL.ensure_owner(): return "switch_failed"
''')
rep('''        return "failed" if ("error" in low or "does not exist" in low or "exception" in low) else "started"
''', '''        if "error" in low or "does not exist" in low or "exception" in low: return "failed"
        return CL.verify(pkg,"am start -n "+comp) if CL is not None else "started"
''')
rep('pkg=g("pkg");tq=g("t");', 'pkg=g("pkg");cid=g("clone");tq=g("t");')
rep('(("pkg",pkg),("json",g("json")))', '(("pkg",pkg),("clone",cid),("json",g("json")))')
rep('st=launch(pkg)\n', 'st=launch(pkg,cid)\n')
rep('if st=="invalid_package": s.send_response(400)', 'if st in ("invalid_package","invalid_clone"): s.send_response(400)')
rep('s.send_header("Location","/" if st=="started" else', 's.send_header("Location","/" if st in ("started","unverified") else')
rep('{"notice":"not_installed" if st=="not_installed" else "cannot_open","pkg":pkg}', '{"notice":st if st in ("not_installed","clone_limit") else "cannot_open","pkg":pkg}')
sys.stdout.write(s)
