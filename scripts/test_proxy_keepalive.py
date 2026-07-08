"""Test multiple requests through proxy keep-alive."""
import os
import ssl
import sys
import time
import http.client

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django
django.setup()

from apps.api_testing.models import ApiRecordingSession, ApiProject
from apps.api_testing.proxy_recorder import ProxyRecorderManager
from apps.api_testing.proxy_certs import ensure_ca_certificate
from django.contrib.auth import get_user_model

User = get_user_model()
user = User.objects.first()
project = ApiProject.objects.first()
session = ApiRecordingSession.objects.create(
    project=project,
    name='proxy-keepalive-test',
    base_url='https://586.laifuyun.com/',
    status='recording',
    created_by=user,
)
ca_cert_path, _ = ensure_ca_certificate()
proxy_info = ProxyRecorderManager.start_for_session(session)
port = proxy_info['port']
print(f'Proxy on {port}')

ctx = ssl.create_default_context()
ctx.load_verify_locations(cafile=str(ca_cert_path))

# Two requests on same CONNECT tunnel via proxy
conn = http.client.HTTPSConnection('127.0.0.1', port, context=ctx)
conn.set_tunnel('586.laifuyun.com', 443)
conn.request('GET', '/')
r1 = conn.getresponse()
r1.read()
conn.request('GET', '/?t=2')
r2 = conn.getresponse()
r2.read()
conn.close()

time.sleep(0.5)
print('Events:', session.events.count())
for ev in session.events.all():
    print(f'  {ev.method} {ev.url} -> {ev.status_code}')

ProxyRecorderManager.stop_for_session(session.id)
