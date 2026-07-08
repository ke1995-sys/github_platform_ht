"""Prototype mitmproxy embedding for TestHub recording."""
import asyncio
import os
import ssl
import sys
import threading
import time
import urllib.request

from mitmproxy import http
from mitmproxy.options import Options
from mitmproxy.tools.dump import DumpMaster

PORT = 17900
CONF_DIR = os.path.join(os.path.dirname(__file__), '_mitm_test_conf')


class RecordingAddon:
    def __init__(self):
        self.events = []

    def response(self, flow: http.HTTPFlow) -> None:
        resp = flow.response
        if not resp:
            return
        self.events.append({
            'method': flow.request.method,
            'url': flow.request.pretty_url,
            'status': resp.status_code,
        })
        print(f'  captured: {flow.request.method} {flow.request.pretty_url[:80]} -> {resp.status_code}')


class MitmRecordingServer:
    def __init__(self, port: int, confdir: str):
        self.port = port
        self.confdir = confdir
        self.addon = RecordingAddon()
        self._thread = None
        self._loop = None
        self._master = None

    def start(self):
        os.makedirs(self.confdir, exist_ok=True)
        ready = threading.Event()

        def run():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)

            async def main():
                opts = Options(
                    listen_host='127.0.0.1',
                    listen_port=self.port,
                    confdir=self.confdir,
                    ssl_insecure=True,
                )
                self._master = DumpMaster(opts, with_termlog=False, with_dumper=False)
                self._master.addons.add(self.addon)

                async def mark_ready():
                    await asyncio.sleep(0.5)
                    ready.set()

                asyncio.create_task(mark_ready())
                await self._master.run()

            try:
                self._loop.run_until_complete(main())
            finally:
                self._loop.close()

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        if not ready.wait(timeout=10):
            raise RuntimeError('mitmproxy failed to start')

    def stop(self):
        if self._master and self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._master.shutdown)
        if self._thread:
            self._thread.join(timeout=5)


if __name__ == '__main__':
    server = MitmRecordingServer(PORT, CONF_DIR)
    server.start()
    ca = os.path.join(CONF_DIR, 'mitmproxy-ca-cert.pem')
    print(f'Proxy 127.0.0.1:{PORT}, CA: {ca}')

    ctx = ssl.create_default_context()
    ctx.load_verify_locations(cafile=ca)
    proxy_handler = urllib.request.ProxyHandler({'https': f'127.0.0.1:{PORT}', 'http': f'127.0.0.1:{PORT}'})
    opener = urllib.request.build_opener(proxy_handler, urllib.request.HTTPSHandler(context=ctx))

    url = 'https://586.laifuyun.com/'
    print(f'Fetching {url} ...')
    try:
        resp = opener.open(url, timeout=30)
        body = resp.read()
        print(f'Status {resp.status}, body len={len(body)}')
    except Exception as exc:
        print(f'Fetch error: {exc}')

    time.sleep(1)
    print(f'Total captured: {len(server.addon.events)}')
    server.stop()
