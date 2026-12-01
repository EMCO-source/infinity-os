import re,subprocess,urllib.parse,os,json as _j
TARGET=os.environ.get("GW_ADB","emulator-5554")
LEGACY=os.environ.get("GW_LEGACY_LAUNCH","1")=="1"
APP="https://app.infinityos.de5.net"
PH=int(os.environ.get("GW_PH","8081"));PW=int(os.environ.get("GW_PW","8082"))
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
SZ=[720,1280]
def adb(cmd,t=20):
    return subprocess.run(["docker","exec","ws","adb","-s",TARGET,"shell",cmd],capture_output=True,text=True,timeout=t)
PKG_RE=re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")
COMP_RE=re.compile(r"[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+")
def launch(pkg,cid=""):
    """-> started | not_installed | no_launcher | failed | invalid_package. Never raises."""
    if len(pkg)>200 or not PKG_RE.fullmatch(pkg): return "invalid_package"
    if cid:
        if not CID_RE.fullmatch(cid): return "invalid_clone"
        if CL is None: return "clone_unavailable"
        return CL.launch(pkg,cid)
    try:
        if CL is not None and not CL.ensure_owner(): return "switch_failed"
        if not any(l.strip().startswith("package:") for l in adb("pm path "+pkg).stdout.splitlines()): return "not_installed"
        out=adb("cmd package resolve-activity --brief -c android.intent.category.LAUNCHER "+pkg).stdout
        comp=next((l for l in reversed([x.strip() for x in out.splitlines()]) if COMP_RE.fullmatch(l)),None)
        if not comp: return "no_launcher"
        r=adb("am start -n "+comp);low=(r.stdout+r.stderr).lower()
        return "failed" if ("error" in low or "does not exist" in low or "exception" in low) else "started"
    except Exception: return "failed"
try:
    m=re.search(r"(\d+)x(\d+)",adb("wm size").stdout)
    if m: SZ=[int(m.group(1)),int(m.group(2))]
except Exception: pass
HTML=open("/app.html","rb").read()
import time,urllib.request,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
try:
    import clone as _clone
    CL=_clone.Clones(lambda c:adb(c).stdout,os.environ.get("GW_CLONES","/storage/gw/clones.json"),sleep=time.sleep)
    try: CL.set_max_users()
    except Exception: pass
except Exception: CL=None   # clones disabled; normal launch path unaffected
CID_RE=re.compile(r"[A-Za-z0-9_-]{1,40}")
_ok={}
def valid(t):
    if not t or len(t)>400: return False
    n=time.time()
    if _ok.get(t,0)>n: return True
    try:
        r=urllib.request.urlopen(urllib.request.Request("https://app.infinityos.de5.net/api/me",headers={"Authorization":"Bearer "+t,"User-Agent":"infinity-gw"}),timeout=6)
        if r.status==200:
            _ok[t]=n+60
            if len(_ok)>200: _ok.clear();_ok[t]=n+60
            return True
    except Exception: pass
    return False
class H(BaseHTTPRequestHandler):
    def do_GET(s):
        u=urllib.parse.urlparse(s.path);q=urllib.parse.parse_qs(u.query)
        g=lambda k,dv="":(q.get(k) or [dv])[0]
        if u.path=="/auth":
            o=urllib.parse.parse_qs(urllib.parse.urlparse(s.headers.get("X-Orig","")).query)
            t=(o.get("t") or [""])[0]
            if not t:
                import http.cookies
                try: t=http.cookies.SimpleCookie(s.headers.get("Cookie","")).get("inf_t").value
                except Exception: t=""
            s.send_response(204 if valid(t) else 401);s.end_headers();return
        if u.path=="/in":
            try:
                a=g("a");m={k:g(k) for k in ("a","x","y","x2","y2","d","k") if g(k)}
                handle(m)
            except Exception: pass
            s.send_response(204);s.end_headers();return
        if u.path=="/launch":
            pkg=g("pkg");cid=g("clone");tq=g("t");ck="inf_t=%s; Path=/; Max-Age=43200; Secure; HttpOnly; SameSite=Lax"%tq if tq and re.fullmatch(r"[A-Za-z0-9]{1,200}",tq) else None
            if tq:  # move the token out of the URL: set cookie, redirect to the clean URL
                s.send_response(302);s.send_header("Location","/launch?"+urllib.parse.urlencode({k:v for k,v in (("pkg",pkg),("clone",cid),("json",g("json"))) if v}))
                if ck: s.send_header("Set-Cookie",ck)
                s.send_header("Cache-Control","no-store");s.end_headers();return
            st=launch(pkg,cid)
            if g("json"):
                b=_j.dumps({"status":st}).encode();s.send_response(200);s.send_header("Content-Type","application/json");s.send_header("Cache-Control","no-store");s.end_headers();s.wfile.write(b);return
            if st in ("invalid_package","invalid_clone"): s.send_response(400);s.end_headers();return
            s.send_response(302);s.send_header("Cache-Control","no-store")
            s.send_header("Location","/" if st=="started" else APP+"/home.html?"+urllib.parse.urlencode({"notice":st if st in ("not_installed","clone_limit") else "cannot_open","pkg":pkg}))
            s.end_headers();return
        pkg=g("pkg")
        if LEGACY and re.fullmatch(r"[A-Za-z0-9_.]{1,100}",pkg):
            adb("am start -n $(cmd package resolve-activity --brief -c android.intent.category.LAUNCHER %s | tail -1)"%pkg)
        s.send_response(200);s.send_header("Content-Type","text/html; charset=utf-8");s.send_header("Cache-Control","no-store")
        tq=g("t")
        if tq and re.fullmatch(r"[A-Za-z0-9]{1,200}",tq): s.send_header("Set-Cookie","inf_t=%s; Path=/; Max-Age=43200; Secure; HttpOnly; SameSite=Lax"%tq)
        s.end_headers();s.wfile.write(HTML)
    def log_message(s,*a):pass

import asyncio,base64,hashlib,threading,json as _j
SH=subprocess.Popen(["docker","exec","-i","ws","adb","-s",TARGET,"shell"],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
_lk=threading.Lock()
def _spawn():
    return subprocess.Popen(["docker","exec","-i","ws","adb","-s",TARGET,"shell"],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def sh(c):
    global SH
    with _lk:
        try:
            if SH.poll() is not None: SH=_spawn()
            SH.stdin.write((c+"\n").encode());SH.stdin.flush()
        except Exception:
            try:
                SH=_spawn();SH.stdin.write((c+"\n").encode());SH.stdin.flush()
            except Exception: pass
def handle(m):
    try:
        a=m["a"];X=lambda k:int(float(m.get(k,0))*SZ[0]);Y=lambda k:int(float(m.get(k,0))*SZ[1])
        if a=="tap": sh("input tap %d %d"%(X("x"),Y("y")) if not m.get("d") else "input swipe %d %d %d %d %d"%(X("x"),Y("y"),X("x"),Y("y"),int(m["d"])))
        elif a=="swipe": sh("input swipe %d %d %d %d %d"%(X("x"),Y("y"),X("x2"),Y("y2"),int(m.get("d",200))))
        elif a=="key" and re.fullmatch(r"\d{1,3}",str(m.get("k"))): sh("input keyevent "+str(m["k"]))
    except Exception: pass
async def cli(r,w):
    try:
        h=(await r.readuntil(b"\r\n\r\n")).decode();k=re.search(r"Sec-WebSocket-Key: (.+)\r",h,re.I).group(1).strip()
        acc=base64.b64encode(hashlib.sha1((k+"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        w.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n"%acc).encode());await w.drain()
        async def _pg():
            while True:
                await asyncio.sleep(20)
                w.write(b"\x89\x00");await w.drain()
        pt=asyncio.ensure_future(_pg())
        while True:
            b=await r.readexactly(2);op=b[0]&15;ln=b[1]&127
            if ln==126: ln=int.from_bytes(await r.readexactly(2),"big")
            elif ln==127: ln=int.from_bytes(await r.readexactly(8),"big")
            mk=await r.readexactly(4) if b[1]&128 else b"\0\0\0\0";d=bytearray(await r.readexactly(ln))
            for i in range(ln): d[i]^=mk[i%4]
            if op==8: break
            if op==9: w.write(b"\x8a\x00");continue
            if op==1: handle(_j.loads(d.decode()))
    except Exception: pass
    try: pt.cancel()
    except Exception: pass
    try: w.close()
    except Exception: pass
def runws():
    l=asyncio.new_event_loop();asyncio.set_event_loop(l)
    s=l.run_until_complete(asyncio.start_server(cli,"127.0.0.1",PW));l.run_forever()
threading.Thread(target=runws,daemon=True).start()
ThreadingHTTPServer(("127.0.0.1",PH),H).serve_forever()

