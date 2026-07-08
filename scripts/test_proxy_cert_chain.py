"""Verify proxy TLS cert chain for laifuyun.com."""
import os
import socket
import ssl
import sys
import time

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
    name='cert-test',
    base_url='https://586.laifuyun.com/',
    status='recording',
    created_by=user,
)
ca_path = ensure_mitm_ca_cert()
proxy = ProxyRecorderManager.start_for_session(session)
port = proxy['port']
print(f'Proxy: 127.0.0.1:{port}')
print(f'CA file: {ca_path}')
time.sleep(0.5)

# CONNECT tunnel then TLS to see presented cert
sock = socket.create_connection(('127.0.0.1', port), timeout=10)
sock.sendall(b'CONNECT 586.laifuyun.com:443 HTTP/1.1\r\nHost: 586.laifuyun.com:443\r\n\r\n')
resp = sock.recv(4096)
print('CONNECT response:', resp.split(b'\r\n')[0].decode())

ctx_trust = ssl.create_default_context(cafile=str(ca_path))
client = ctx_trust.wrap_socket(sock, server_hostname='586.laifuyun.com')
cert = client.getpeercert()
print('Trusted handshake OK')
print('Subject:', dict(x[0] for x in cert.get('subject', ())))
print('Issuer:', dict(x[0] for x in cert.get('issuer', ())))
client.close()

# Without trusting CA - should fail like browser
try:
    sock2 = socket.create_connection(('127.0.0.1', port), timeout=10)
    sock2.sendall(b'CONNECT 586.laifuyun.com:443 HTTP/1.1\r\nHost: 586.laifuyun.com:443\r\n\r\n')
    sock2.recv(4096)
    ctx_default = ssl.create_default_context()
    ssl.create_default_context().wrap_socket(sock2, server_hostname='586.laifuyun.com')
except ssl.SSLCertVerificationError as e:
    print('Without CA (browser-like): FAIL ->', e.verify_message)
except Exception as e:
    print('Without CA error:', type(e).__name__, e)

ProxyRecorderManager.stop_for_session(session.id)
