import urllib.request,subprocess,time,os,json,re
DRY=os.environ.get("DRY")=="1"
M="http://127.0.0.1:20241"
def get(u,t=4):
    try:
        r=urllib.request.urlopen(u,timeout=t);return r.status,r.read().decode()
    except urllib.error.HTTPError as e: return e.code,""
    except Exception: return 0,""
def log(*a): print(time.strftime("%F %T"),*a,flush=True)
def cf_state():
    st,b=get(M+"/ready")
    ok=st==200
    try: rc=json.loads(b).get("readyConnections",0)
    except Exception: rc=0
    err=0
    s2,m=get(M+"/metrics")
    x=re.search(r"^cloudflared_tunnel_request_errors (\d+)",m,re.M)
    if x: err=int(x.group(1))
    return ok and rc>=1,rc,err
class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
_op=urllib.request.build_opener(NoRedir)
def public_check():
    """small 302 check + large (~700KB) probe download through the tunnel. -> (ok, detail)"""
    res=[]
    for url,want in (("https://panel.infinityos.de5.net/?raw=1&t=",302),("https://panel.infinityos.de5.net/_probe.bin",200)):
        t=time.time();n=0
        try:
            r=_op.open(urllib.request.Request(url,headers={"User-Agent":"curl/8.5.0"}),timeout=8);code=r.status
            while True:
                c=r.read(65536)
                if not c: break
                n+=len(c)
        except urllib.error.HTTPError as e: code=e.code
        except Exception: code=0
        d=time.time()-t
        res.append((code==want and d<=5 and (want==302 or n>600000),"%s %s %dB %.1fs"%(url.rsplit("/",1)[-1][:12],code,n,d)))
    return all(x[0] for x in res),"; ".join(x[1] for x in res)
def origin_ok():
    st,_=get("http://127.0.0.1:8080/auth",3);return st in(200,204,301,302,401,403)
pbad=0;bad=0;last_restart=0;last_err=None;errhist=[]
log("tunwd started dry=%s"%DRY)
while True:
    ok,rc,err=cf_state()
    now=time.time()
    errhist=[(t,e) for t,e in errhist if now-t<180]+[(now,err)]
    burst=err-errhist[0][1]
    reason=None
    pok,pd=public_check()
    if not pok: pbad+=1
    else: pbad=0
    if not ok: reason="tunnel not ready (readyConnections=%d)"%rc
    elif burst>=5: reason="%d tunnel request errors in 3 min"%burst
    elif pbad>=2: reason="public check degraded x%d (%s)"%(pbad,pd)
    bad=bad+1 if reason else 0
    if reason and (bad>=3 or (pbad>=2 and reason.startswith('public') and bad>=2)) and origin_ok() and now-last_restart>300:
        log("restarting cf:",reason)
        if not DRY: log(subprocess.run(["docker","restart","cf"],capture_output=True,text=True,timeout=90).stdout.strip())
        last_restart=now;bad=0;pbad=0;errhist=[]
    elif reason: log("unhealthy (%d):"%bad,reason,"origin_ok=%s"%origin_ok())
    time.sleep(20)
