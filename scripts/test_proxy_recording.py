"""Quick test: proxy recorder captures HTTPS via CONNECT."""
import os
import ssl
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django
django.setup()

from apps.api_testing.models import ApiRecordingSession, ApiRecordedEvent, ApiProject
from apps.api_testing.proxy_recorder import ProxyRecorderManager, find_free_port
from apps.api_testing.proxy_certs import ensure_ca_certificate
from django.contrib.auth import get_user_model

User = get_user_model()
user = User.objects.first()
project = ApiProject.objects.first()
if not user or not project:
    print('Need at least one user and ApiProject')
    sys.exit(1)

session = ApiRecordingSession.objects.create(
    project=project,
    name='proxy-test',
    base_url='https://586.laifuyun.com/',
    status='recording',
    created_by=user,
)
ca_cert_path, _ = ensure_ca_certificate()
proxy_info = ProxyRecorderManager.start_for_session(session)
port = proxy_info['port']
print(f'Proxy started on 127.0.0.1:{port}, session={session.id}')

proxy_handler = urllib.request.ProxyHandler({'https': f'127.0.0.1:{port}', 'http': f'127.0.0.1:{port}'})
ctx = ssl.create_default_context()
ctx.load_verify_locations(cafile=str(ca_cert_path))
opener = urllib.request.build_opener(proxy_handler, urllib.request.HTTPSHandler(context=ctx))

url = 'https://586.laifuyun.com/'
print(f'Fetching {url} through proxy...')
try:
    resp = opener.open(url, timeout=30)
    print(f'Status: {resp.status}, len={len(resp.read())}')
except Exception as e:
    print(f'Fetch error: {e}')

time.sleep(1)
session.refresh_from_db()
count = session.events.count()
print(f'Events captured: {count}')
for ev in session.events.all()[:10]:
    print(f'  {ev.order} {ev.method} {ev.url[:80]} -> {ev.status_code}')

ProxyRecorderManager.stop_for_session(session.id)
session.status = 'stopped'
session.save(update_fields=['status'])
