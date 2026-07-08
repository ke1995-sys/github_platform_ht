"""
本地 HTTP(S) 录制代理：基于 mitmproxy，浏览器走代理后自动写入 ApiRecordedEvent。
"""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
import socket
import threading
import time
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlparse

from django.db import close_old_connections
from mitmproxy import http
from mitmproxy.options import Options
from mitmproxy.tools.dump import DumpMaster

from .models import ApiRecordedEvent, ApiRecordingSession
from .proxy_certs import get_mitm_confdir, sync_mitmproxy_confdir_from_testhub_ca
from .recorder_service import build_recorded_event_fields, should_capture_url

logger = logging.getLogger(__name__)

STATIC_SKIP_HEADERS = {'content-length', 'host', 'connection', 'proxy-connection', 'transfer-encoding'}
DEFAULT_PROXY_HOST = '127.0.0.1'


def find_free_port(
    start: int = 17888,
    host: str = DEFAULT_PROXY_HOST,
    preferred: Optional[int] = None,
) -> int:
    if preferred is not None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, preferred))
                return preferred
            except OSError:
                pass
    for port in range(start, start + 300):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, port))
                return port
            except OSError:
                continue
    raise RuntimeError('无法找到可用端口启动录制代理')


def _parse_proxy_notes(session: ApiRecordingSession) -> dict:
    if not session.notes:
        return {}
    try:
        return json.loads(session.notes)
    except (json.JSONDecodeError, TypeError):
        return {}


def _save_proxy_notes(session: ApiRecordingSession, proxy_info: dict) -> None:
    notes = _parse_proxy_notes(session)
    notes['proxy'] = proxy_info
    session.notes = json.dumps(notes, ensure_ascii=False)
    session.save(update_fields=['notes', 'updated_at'])


def _url_matches_base(url: str, base_url: str) -> bool:
    base = (base_url or '').strip().rstrip('/')
    if not base:
        return True
    if not url.startswith('http'):
        return True
    try:
        url_host = urlparse(url).netloc.lower().split(':')[0]
        base_host = urlparse(base).netloc.lower().split(':')[0]
        if url_host == base_host:
            return True
        if url_host.endswith('.' + base_host) or base_host.endswith('.' + url_host):
            return True
        url_parts = url_host.split('.')
        base_parts = base_host.split('.')
        if len(url_parts) >= 2 and len(base_parts) >= 2:
            if '.'.join(url_parts[-2:]) == '.'.join(base_parts[-2:]):
                return True
        return False
    except Exception:
        return True


def append_recorded_event(session_id: int, event: dict) -> bool:
    close_old_connections()
    url = (event.get('url') or '').strip()
    if not should_capture_url(url):
        return False

    try:
        session = ApiRecordingSession.objects.get(id=session_id, status='recording')
    except ApiRecordingSession.DoesNotExist:
        return False

    if not _url_matches_base(url, session.base_url):
        return False

    order = session.events.count() + 1
    fields = build_recorded_event_fields(event)
    ApiRecordedEvent.objects.create(
        session=session,
        order=order,
        **fields,
    )
    session.event_count = order
    session.save(update_fields=['event_count', 'updated_at'])
    return True


def _parse_body(content_type: str, body: bytes) -> dict:
    if not body:
        return {'type': 'none', 'data': {}}
    text = body.decode('utf-8', errors='replace')
    if 'json' in (content_type or '').lower():
        try:
            return {'type': 'json', 'data': json.loads(text)}
        except json.JSONDecodeError:
            pass
    return {'type': 'raw', 'data': text}


def _flow_to_event(flow: http.HTTPFlow) -> dict:
    req = flow.request
    resp = flow.response
    content_type = req.headers.get('content-type', '')
    body_bytes = req.content or b''

    headers = []
    for key, value in req.headers.items():
        if key.lower() in STATIC_SKIP_HEADERS:
            continue
        headers.append({'key': key, 'value': value, 'enabled': True})

    params = dict(req.query.items()) if req.query else {}

    duration_ms = None
    if req.timestamp_start and resp and resp.timestamp_end:
        duration_ms = int((resp.timestamp_end - req.timestamp_start) * 1000)

    status_code = None
    response_body = ''
    if resp:
        status_code = resp.status_code
        try:
            response_body = resp.get_text(strict=False)[:8000]
        except Exception:
            response_body = (resp.content or b'')[:8000].decode('utf-8', errors='replace')

    return {
        'method': req.method,
        'url': req.pretty_url,
        'headers': headers,
        'params': params,
        'body': _parse_body(content_type, body_bytes),
        'status_code': status_code,
        'response_body': response_body,
        'duration_ms': duration_ms,
    }


def ensure_mitm_ca_cert() -> Path:
    """同步 TestHub 根证书到 mitmproxy，并返回供下载的 CA 路径。"""
    return sync_mitmproxy_confdir_from_testhub_ca()


class _MitmRecordingAddon:
    def __init__(self, session_id: int):
        self.session_id = session_id

    def response(self, flow: http.HTTPFlow) -> None:
        try:
            event = _flow_to_event(flow)
            session_id = self.session_id
            threading.Thread(
                target=append_recorded_event,
                args=(session_id, event),
                daemon=True,
            ).start()
        except Exception as exc:
            logger.warning('录制事件写入失败: %s', exc, exc_info=True)


class MitmRecordingProxyServer:
    """在后台线程运行 mitmproxy，完整支持 HTTPS / HTTP2 / WebSocket 转发。"""

    def __init__(self, session_id: int, port: int, base_url: str = '', confdir: Optional[Path] = None):
        self.session_id = session_id
        self.port = port
        self.base_url = base_url
        self.confdir = confdir or get_mitm_confdir()
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._master: Optional[DumpMaster] = None
        self._ready = threading.Event()

    def start(self, wait_ready: bool = True) -> None:
        self.confdir.mkdir(parents=True, exist_ok=True)

        def run() -> None:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)

            async def main() -> None:
                opts = Options(
                    listen_host=DEFAULT_PROXY_HOST,
                    listen_port=self.port,
                    confdir=str(self.confdir),
                    ssl_insecure=True,
                )
                self._master = DumpMaster(opts, with_termlog=False, with_dumper=False)
                self._master.addons.add(_MitmRecordingAddon(self.session_id))

                async def mark_ready() -> None:
                    await asyncio.sleep(0.4)
                    self._ready.set()

                asyncio.create_task(mark_ready())
                await self._master.run()

            try:
                self._loop.run_until_complete(main())
            finally:
                try:
                    pending = asyncio.all_tasks(self._loop)
                    for task in pending:
                        task.cancel()
                    if pending:
                        self._loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                except Exception:
                    pass
                self._loop.close()

        self._thread = threading.Thread(target=run, daemon=True, name=f'mitm-recording-{self.session_id}')
        self._thread.start()
        if wait_ready and not self._ready.wait(timeout=15):
            raise RuntimeError('mitmproxy 录制代理启动超时')

    def stop(self) -> None:
        if self._master and self._loop and self._loop.is_running():
            try:
                self._loop.call_soon_threadsafe(self._master.shutdown)
            except Exception as exc:
                logger.debug('停止 mitmproxy 异常: %s', exc)
        if self._thread:
            self._thread.join(timeout=8)
            self._thread = None
        self._master = None
        self._loop = None


class ProxyRecorderManager:
    _lock = threading.RLock()
    _servers: Dict[int, MitmRecordingProxyServer] = {}

    @classmethod
    def _stop_locked(cls, session_id: int) -> None:
        server = cls._servers.pop(session_id, None)
        if server:
            server.stop()

    @classmethod
    def start_for_session(cls, session: ApiRecordingSession, preferred_port: Optional[int] = None) -> dict:
        with cls._lock:
            cls._stop_locked(session.id)
            ensure_mitm_ca_cert()
            notes = _parse_proxy_notes(session)
            saved_port = (notes.get('proxy') or {}).get('port')
            port = find_free_port(preferred=preferred_port or saved_port)
            token = secrets.token_urlsafe(24)
            server = MitmRecordingProxyServer(session.id, port, session.base_url or '')
            server.start()
            cls._servers[session.id] = server
            proxy_info = {
                'enabled': True,
                'active': True,
                'host': DEFAULT_PROXY_HOST,
                'port': port,
                'token': token,
                'engine': 'mitmproxy',
            }
            _save_proxy_notes(session, proxy_info)
            logger.info('mitmproxy 录制代理已启动 session=%s port=%s', session.id, port)
            return {
                'enabled': True,
                'active': True,
                'host': DEFAULT_PROXY_HOST,
                'port': port,
                'address': f'{DEFAULT_PROXY_HOST}:{port}',
                'ca_cert_url': '/api-testing/recording-sessions/proxy_ca_cert/',
                'engine': 'mitmproxy',
            }

    @classmethod
    def pause_for_session(cls, session_id: int) -> None:
        """停止 mitmproxy，释放端口；会话保持 paused，便于恢复时复用端口。"""
        with cls._lock:
            cls._stop_locked(session_id)
        try:
            session = ApiRecordingSession.objects.get(id=session_id)
            notes = _parse_proxy_notes(session)
            proxy = notes.get('proxy') or {}
            if proxy:
                proxy['enabled'] = False
                proxy['active'] = False
                notes['proxy'] = proxy
                session.notes = json.dumps(notes, ensure_ascii=False)
                session.save(update_fields=['notes', 'updated_at'])
        except ApiRecordingSession.DoesNotExist:
            pass
        logger.info('mitmproxy 录制代理已暂停 session=%s', session_id)

    @classmethod
    def resume_for_session(cls, session: ApiRecordingSession) -> dict:
        notes = _parse_proxy_notes(session)
        preferred_port = (notes.get('proxy') or {}).get('port')
        return cls.start_for_session(session, preferred_port=preferred_port)

    @classmethod
    def is_running(cls, session_id: int) -> bool:
        with cls._lock:
            return session_id in cls._servers

    @classmethod
    def stop_for_session(cls, session_id: int, persist_notes: bool = True) -> None:
        with cls._lock:
            cls._stop_locked(session_id)
        if persist_notes:
            try:
                session = ApiRecordingSession.objects.get(id=session_id)
                notes = _parse_proxy_notes(session)
                if 'proxy' in notes:
                    notes['proxy']['enabled'] = False
                    notes['proxy']['active'] = False
                    session.notes = json.dumps(notes, ensure_ascii=False)
                    session.save(update_fields=['notes', 'updated_at'])
            except ApiRecordingSession.DoesNotExist:
                pass

    @classmethod
    def get_proxy_info(cls, session: ApiRecordingSession) -> Optional[dict]:
        notes = _parse_proxy_notes(session)
        proxy = notes.get('proxy') or {}
        host = proxy.get('host', DEFAULT_PROXY_HOST)
        with cls._lock:
            running = session.id in cls._servers
            port = cls._servers[session.id].port if running else proxy.get('port')

        if running:
            return {
                'enabled': True,
                'active': True,
                'host': host,
                'port': port,
                'address': f'{host}:{port}',
                'ca_cert_url': '/api-testing/recording-sessions/proxy_ca_cert/',
                'engine': proxy.get('engine', 'mitmproxy'),
            }

        if not port:
            return None

        return {
            'enabled': False,
            'active': False,
            'host': host,
            'port': port,
            'address': f'{host}:{port}',
            'ca_cert_url': '/api-testing/recording-sessions/proxy_ca_cert/',
            'engine': proxy.get('engine', 'mitmproxy'),
            'paused': session.status == 'paused',
        }
