"""Verify proxy uses TestHub CA matching Windows trust store."""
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
from apps.api_testing.proxy_recorder import ProxyRecorderManager
from apps.api_testing.proxy_certs import sync_mitmproxy_confdir_from_testhub_ca
from django.contrib.auth import get_user_model

User = get_user_model()
user = User.objects.first()
project = ApiProject.objects.first()

sync_mitmproxy_confdir_from_testhub_ca()
session = ApiRecordingSession.objects.create(
    project=project,
    name='cert-sync-test',
    base_url='https://586.laifuyun.com/',
    status='recording',
    created_by=user,
)
proxy = ProxyRecorderManager.start_for_session(session)
port = proxy['port']
print(f'Proxy 127.0.0.1:{port}')
time.sleep(0.5)


def handshake(use_system_store: bool) -> None:
    sock = socket.create_connection(('127.0.0.1', port), timeout=10)
    sock.sendall(b'CONNECT 586.laifuyun.com:443 HTTP/1.1\r\nHost: 586.laifuyun.com:443\r\n\r\n')
    sock.recv(4096)
    ctx = ssl.create_default_context()
    if not use_system_store:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    client = ctx.wrap_socket(sock, server_hostname='586.laifuyun.com')
    cert = client.getpeercert()
    issuer = dict(x[0] for x in cert.get('issuer', ()))
    print(('System store' if use_system_store else 'No verify') + ' OK, Issuer=', issuer)
    client.close()


try:
    handshake(use_system_store=True)
    print('PASS: Windows 已信任的 TestHub CA 与代理一致')
except ssl.SSLCertVerificationError as e:
    print('FAIL system store:', e.verify_message)

ProxyRecorderManager.stop_for_session(session.id)
