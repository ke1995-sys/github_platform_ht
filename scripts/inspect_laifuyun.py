import re
import urllib.request

req = urllib.request.Request('https://586.laifuyun.com/', headers={'User-Agent': 'Mozilla/5.0'})
html = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', 'replace')
urls = set(re.findall(r'https?://[^\s"\'<>]+', html))
hosts = set(re.findall(r'//([a-zA-Z0-9._-]+)', html))
print('sample urls:', list(urls)[:15])
print('hosts in html:', sorted(hosts)[:20])
print('html len', len(html))
