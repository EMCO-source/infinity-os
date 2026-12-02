p='/storage/gw/gw.py'
s=open(p).read()
a='''            if tq:  # move the token out of the URL: set cookie, redirect to the clean URL
                s.send_response(302);s.send_header("Location","/launch?"+urllib.parse.urlencode({k:v for k,v in (("pkg",pkg),("clone",cid),("url",url),("json",g("json"))) if v}))
                if ck: s.send_header("Set-Cookie",ck)
                s.send_header("Cache-Control","no-store");s.end_headers();return
'''
assert a in s
s=s.replace(a,'')
b='''s.send_header("Location","/" if st in ("started","unverified") else'''
assert b in s
s=s.replace(b,'''s.send_header("Location",("/?t="+tq if (tq and ck) else "/") if st in ("started","unverified") else''')
c='''            s.send_response(302);s.send_header("Cache-Control","no-store")
            s.send_header("Location",("/?t='''
assert c in s
s=s.replace(c,'''            s.send_response(302);s.send_header("Cache-Control","no-store")
            if ck: s.send_header("Set-Cookie",ck)
            s.send_header("Location",("/?t=''')
open(p,'w').write(s)
