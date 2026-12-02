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
URL_RE=re.compile(r"https://[A-Za-z0-9\-._~:/?#\[\]@!$&()*+,;=%]{1,300}$")
def shq(x):
    return "'"+x.replace("'","'\\''")+"'"
CLIP_JS=r'''const WebSocket=require('/ws-scrcpy/node_modules/ws');
const mode=process.argv[2],txt=process.argv[3]||'';
const w=new WebSocket('ws://127.0.0.1:8000/?action=proxy-adb&remote=tcp%3A8886&udid=emulator-5554');
w.binaryType='nodebuffer';
let done=false;
function fin(c,s){if(done)return;done=true;if(s!==undefined)console.log(s);process.exit(c)}
w.on('open',()=>{
  const sb=Buffer.alloc(1+4+4+1+2*6+1+1+4+4+4);let o=0;
  o=sb.writeUInt8(101,o);o=sb.writeInt32BE(300000,o);o=sb.writeInt32BE(1,o);o=sb.writeInt8(10,o);
  o=sb.writeInt16BE(256,o);o=sb.writeInt16BE(480,o);for(let i=0;i<4;i++)o=sb.writeInt16BE(0,o);
  o=sb.writeInt8(0,o);o=sb.writeInt8(-1,o);o=sb.writeInt32BE(0,o);o=sb.writeInt32BE(0,o);sb.writeInt32BE(0,o);
  setTimeout(()=>w.send(sb),300);
  setTimeout(()=>{
    if(mode==='set'||mode==='paste'){const b=Buffer.from(txt,'utf8');const m=Buffer.alloc(6+b.length);m.writeUInt8(9,0);m.writeUInt8(mode==='paste'?1:0,1);m.writeInt32BE(b.length,2);b.copy(m,6);w.send(m);setTimeout(()=>fin(0,'SET_OK'),600)}
    else w.send(Buffer.from([8]));
  },1500);
});
w.on('message',d=>{
  const magic=Buffer.from('scrcpy_message');
  if(d.length>magic.length&&d.slice(0,magic.length).equals(magic)){
    const t=d.readUInt8(magic.length);
    if(t===0){const l=d.readInt32BE(magic.length+1);fin(0,'CLIP:'+d.slice(magic.length+5,magic.length+5+l).toString('utf8'))}
  } else if(process.env.DBG) console.log('msg',d.length,d.slice(0,24).toString('hex'));
});
w.on('error',e=>fin(1,'ERR '+e.message));
setTimeout(()=>fin(2,'TIMEOUT'),6000);
'''
def clipcall(mode,text=""):
    """device clipboard get/set/paste via the scrcpy control channel (ws container). -> text or None"""
    try:
        r=subprocess.run(["docker","exec","-i","ws","node","-",mode,text],input=CLIP_JS,capture_output=True,text=True,timeout=12)
        o=r.stdout.strip()
        return o[5:] if o.startswith("CLIP:") else (True if o.startswith("SET_OK") else None)
    except Exception: return None
def open_url(url):
    """Open an https URL in Chromium on user 0. -> started | invalid_url | failed. Never raises."""
    if not isinstance(url,str) or not URL_RE.fullmatch(url): return "invalid_url"
    try:
        if CL is not None and not CL.ensure_owner(): return "switch_failed"
        r=adb("am start -a android.intent.action.VIEW -d "+shq(url)+" org.chromium.chrome");low=(r.stdout+r.stderr).lower()
        if "error" in low or "does not exist" in low or "exception" in low: return "failed"
        return "started"
    except Exception: return "failed"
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
        if "error" in low or "does not exist" in low or "exception" in low: return "failed"
        return CL.verify(pkg,"am start -n "+comp) if CL is not None else "started"
    except Exception: return "failed"
try:
    m=re.search(r"(\d+)x(\d+)",adb("wm size").stdout)
    if m: SZ=[int(m.group(1)),int(m.group(2))]
except Exception: pass
HTML=open("/app.html","rb").read()
import time,urllib.request,threading
# ---- clones (inlined from platform/clone/clone.py) ----
PKG_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")
CID_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")
COMP_RE = re.compile(r"[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+")
MAX_USERS_PROP = 4          # user 0 + 3 clones
FIRST_CLONE_USER = 10       # secondary users start at 10; never touch below
SETTLE_BETWEEN_SWITCHES = 5 # seconds: a switch right after another one is ignored by Android (seen on the device)

class Clones:
    def __init__(self, run, max_clones=None, sleep=time.sleep, clock=time.time):
        self.run, self.sleep, self.clock = run, sleep, clock
        self.max_clones = int(max_clones if max_clones is not None else os.environ.get("GW_MAX_CLONES", "3"))
        self.lock = threading.RLock()
        self._last_switch = None

    # ---- device helpers
    def set_max_users(self):
        """Not persistent across Android boots: call at gateway start and before every clone launch."""
        self.run("setprop fw.max_users %d" % MAX_USERS_PROP)

    def clone_users(self):
        """{clone_id: user_id} for users named clone-<id> (the registry)."""
        out = self.run("pm list users")
        return {m.group(2): int(m.group(1)) for m in re.finditer(r"UserInfo\{(\d+):clone-([A-Za-z0-9_-]+):", out)
                if int(m.group(1)) >= FIRST_CLONE_USER}

    def current_user(self):
        m = re.search(r"\d+", self.run("am get-current-user"))
        return int(m.group()) if m else None

    def _switch(self, n, attempts=8):
        """Switch the screen to user n. Android ignores a switch that follows another within a few seconds,
        so wait out the settle window first and re-issue the switch until it takes."""
        if self.current_user() == n:
            return True
        if self._last_switch is not None:
            wait = SETTLE_BETWEEN_SWITCHES - (self.clock() - self._last_switch)
            if wait > 0:
                self.sleep(wait)
        for _ in range(attempts):
            self.run("am switch-user %d" % n)
            for _ in range(4):
                self.sleep(1)
                if self.current_user() == n:
                    self._last_switch = self.clock()
                    self.sleep(2)           # transition animation, focus is null until it ends
                    return True
        return False

    def ensure_owner(self):
        """Back to user 0 before a normal tile launch. True if user 0 is on screen.
        After a real switch, press HOME so the launcher has focus before the app start."""
        with self.lock:
            cur = self.current_user()
            if cur in (None, 0):
                return True
            ok = self._switch(0)
            if ok:
                self.run("input keyevent 3")
                self.sleep(1)
            return ok

    def focused(self, pkg):
        return pkg in self.run("dumpsys window | grep mCurrentFocus")

    def verify(self, pkg, restart_cmd, polls=4):
        """started if the package has window focus; one restart if the first start was lost; else unverified."""
        for attempt in (0, 1):
            for _ in range(polls):
                if self.focused(pkg):
                    return "started"
                self.sleep(1)
            if attempt == 0:
                self.run(restart_cmd)
        return "unverified"

    def _create_user(self, cid):
        out = self.run("pm create-user clone-%s" % cid)
        m = re.search(r"created user id (\d+)", out)
        n = int(m.group(1)) if m else None
        return n if n is not None and n >= FIRST_CLONE_USER else None

    # ---- main entry
    def launch(self, pkg, cid):
        if not isinstance(pkg, str) or len(pkg) > 200 or not PKG_RE.fullmatch(pkg):
            return "invalid_package"
        if not isinstance(cid, str) or not CID_RE.fullmatch(cid):
            return "invalid_clone"
        with self.lock:
            try:
                return self._launch(pkg, cid)
            except Exception:
                return "failed"

    def _has(self, n, pkg):
        return any(l.strip().startswith("package:") for l in self.run("pm path --user %d %s" % (n, pkg)).splitlines())

    def _launch(self, pkg, cid):
        # package must exist for the owner (user 0): clones copy the install, not the data
        if not self._has(0, pkg):
            return "not_installed"
        self.set_max_users()
        users = self.clone_users()
        n = users.get(cid)
        if n is None:
            if len(users) >= self.max_clones:
                return "clone_limit"
            n = self._create_user(cid)
            if n is None:
                return "failed"
        self.run("am start-user %d" % n)
        if not self._has(n, pkg):
            self.run("cmd package install-existing --user %d %s" % (n, pkg))
            if not self._has(n, pkg):
                return "failed"
        if not self._switch(n):
            return "switch_failed"
        out = self.run("cmd package resolve-activity --brief --user %d -c android.intent.category.LAUNCHER %s" % (n, pkg))
        comp = next((l for l in reversed([x.strip() for x in out.splitlines()]) if COMP_RE.fullmatch(l)), None)
        if not comp:
            return "no_launcher"
        start = "am start --user %d -n %s" % (n, comp)
        low = self.run(start).lower()
        if "error" in low or "does not exist" in low or "exception" in low:
            return "failed"
        return self.verify(pkg, start)

try:
    CL=Clones(lambda c:adb(c).stdout)
    try: CL.set_max_users()
    except Exception: pass
except Exception: CL=None   # clones disabled; normal launch unaffected
CID_RE=re.compile(r"[A-Za-z0-9_-]{1,40}")
# ---- end clones ----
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
                a=g("a");m={k:g(k) for k in ("a","x","y","x2","y2","d","k","v") if g(k)}
                if a=="getclip":
                    b=_j.dumps({"t":clipcall("get") or ""}).encode();s.send_response(200);s.send_header("Content-Type","application/json");s.send_header("Cache-Control","no-store");s.end_headers();s.wfile.write(b);return
                handle(m)
            except Exception: pass
            s.send_response(204);s.end_headers();return
        if u.path=="/launch":
            pkg=g("pkg");cid=g("clone");url=g("url");tq=g("t");ck="inf_t=%s; Path=/; Max-Age=43200; Secure; HttpOnly; SameSite=Lax"%tq if tq and re.fullmatch(r"[A-Za-z0-9]{1,200}",tq) else None
            st=open_url(url) if url else launch(pkg,cid)
            if g("json"):
                b=_j.dumps({"status":st}).encode();s.send_response(200);s.send_header("Content-Type","application/json");s.send_header("Cache-Control","no-store");s.end_headers();s.wfile.write(b);return
            if st in ("invalid_package","invalid_clone","invalid_url"): s.send_response(400);s.end_headers();return
            s.send_response(302);s.send_header("Cache-Control","no-store")
            if ck: s.send_header("Set-Cookie",ck)
            s.send_header("Location",("/?t="+tq if (tq and ck) else "/") if st in ("started","unverified") else APP+"/home.html?"+urllib.parse.urlencode({"notice":st if st in ("not_installed","clone_limit") else "cannot_open","pkg":pkg}))
            s.end_headers();return
        pkg=g("pkg")
        if LEGACY and re.fullmatch(r"[A-Za-z0-9_.]{1,100}",pkg):
            adb("am start -n $(cmd package resolve-activity --brief -c android.intent.category.LAUNCHER %s | tail -1)"%pkg)
        s.send_response(200);s.send_header("Content-Type","text/html; charset=utf-8");s.send_header("Cache-Control","no-store")
        tq=g("t")
        if tq and re.fullmatch(r"[A-Za-z0-9]{1,200}",tq): s.send_header("Set-Cookie","inf_t=%s; Path=/; Max-Age=43200; Secure; HttpOnly; SameSite=Lax"%tq)
        s.end_headers()
        try: s.wfile.write(open("/app.html","rb").read())
        except Exception: s.wfile.write(HTML)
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
_mtl=threading.Lock();_mtt=[None]
def _mt(a,x,y):
    sh("input touchscreen motionevent %s %d %d"%({"md":"DOWN","mv":"MOVE","mu":"UP"}[a],x,y))
    with _mtl:
        if _mtt[0]: _mtt[0].cancel()
        _mtt[0]=None
        if a!="mu":
            _mtt[0]=threading.Timer(1.5,lambda:sh("input touchscreen motionevent UP %d %d"%(x,y)));_mtt[0].daemon=True;_mtt[0].start()
def handle(m):
    try:
        a=m["a"];X=lambda k:int(float(m.get(k,0))*SZ[0]);Y=lambda k:int(float(m.get(k,0))*SZ[1])
        if a=="tap": sh("input tap %d %d"%(X("x"),Y("y")) if not m.get("d") else "input swipe %d %d %d %d %d"%(X("x"),Y("y"),X("x"),Y("y"),int(m["d"])))
        elif a=="swipe": sh("input swipe %d %d %d %d %d"%(X("x"),Y("y"),X("x2"),Y("y2"),int(m.get("d",200))))
        elif a=="text":
            v=str(m.get("v",""))
            if 0<len(v)<=4000 and re.fullmatch(r"[\x20-\x7e]+",v): sh("input text "+shq(v.replace(" ","%s")))
            elif 0<len(v)<=4000: threading.Thread(target=clipcall,args=("paste",v),daemon=True).start()
        elif a in ("md","mv","mu"): _mt(a,X("x"),Y("y"))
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

