import sys, re, base64, http.client, urllib.parse
base = sys.argv[1].rstrip('/')
u = urllib.parse.urlparse(base)

def req(method, cookie=None, captcha='x'):
    c = http.client.HTTPConnection(u.hostname, u.port)
    h = {}
    body = None
    if cookie:
        h['Cookie'] = 'captcha=' + cookie
    if method == 'POST':
        body = urllib.parse.urlencode({'username': 'u', 'captcha': captcha})
        h['Content-Type'] = 'application/x-www-form-urlencoded'
    c.request(method, '/', body, h)
    r = c.getresponse()
    data = r.read().decode(errors='replace')
    hdr = r.getheader('Set-Cookie') or ''
    c.close()
    return r.status, data, hdr

def padding_ok(iv, block):
    st, data, _ = req('POST', base64.b64encode(iv + block).decode())
    return not (st == 200 and 'Invalid padding' in data)

_, _, sc = req('GET')
cookie = re.search(r'captcha=("?)([^";]+)\1', sc).group(2)
raw = base64.b64decode(cookie)
blocks = [raw[i:i + 16] for i in range(0, len(raw), 16)]
plain = b''
for prev, cur in zip(blocks, blocks[1:]):
    inter = bytearray(16)
    for pos in range(15, -1, -1):
        pad = 16 - pos
        found = False
        for g in range(256):
            iv = bytearray(16)
            for j in range(pos + 1, 16):
                iv[j] = inter[j] ^ pad
            iv[pos] = g
            if padding_ok(bytes(iv), cur):
                if pos == 15:  # rule out a longer accidental padding
                    iv[14] ^= 1
                    if not padding_ok(bytes(iv), cur):
                        continue
                inter[pos] = g ^ pad
                found = True
                break
        if not found:
            print('oracle failed'); sys.exit(1)
    plain += bytes(a ^ b for a, b in zip(inter, prev))
text = plain[:-plain[-1]].decode()
st, data, _ = req('POST', cookie, text)
m = re.search(r'FLAG\{[^}]+\}', data)
print(m.group(0) if m else (text, st, data)); sys.exit(0 if m else 1)
