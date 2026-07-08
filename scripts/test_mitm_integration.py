"""Integration test: mitmproxy recording via Django."""
import os
import ssl
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django
django.setup()

from apps.api_testing.models import ApiRecordingSession, ApiProject
from apps.api_testing.proxy_recorder import ProxyRecorderManager, ensure_mitm_ca_cert
from django.contrib.auth import get_user_model

User = get_user_model()
user = User.objects.first()
project = ApiProject.objects.first()

session = ApiRecordingSession.objects.create(
    project=project,
    name='mitm-integration-test',
    base_url='https://586.laifuyun.com/',
    status='recording',
    created_by=user,
)
ca = ensure_mitm_ca_cert()
proxy_info = ProxyRecorderManager.start_for_session(session)
port = proxy_info['port']
print(f'mitmproxy on {port}, CA={ca}')

ctx = ssl.create_default_context()
ctx.load_verify_locations(cafile=str(ca))
handler = urllib.request.ProxyHandler({'https': f'127.0.0.1:{port}', 'http': f'127.0.0.1:{port}'})
opener = urllib.request.build_opener(handler, urllib.request.HTTPSHandler(context=ctx))

url = 'https://586.laifuyun.com/pcapi/settingsServer/loginPage/customization?domain=586'
print('Fetching API-like URL...')
resp = opener.open(url, timeout=30)
print(f'Status {resp.status}, len={len(resp.read())}')

time.sleep(0.5)
session.refresh_from_db()
print(f'Events: {session.events.count()}')
for ev in session.events.all()[:5]:
    print(f'  {ev.method} {ev.url[:90]} -> {ev.status_code}')

ProxyRecorderManager.stop_for_session(session.id)
