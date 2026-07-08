"""录制代理 PAC 脚本：仅将业务域名流量导向本地 mitmproxy，其余直连。"""
from __future__ import annotations

from typing import List
from urllib.parse import urlparse


def extract_pac_domains(base_url: str) -> List[str]:
    """从基础 URL 提取需走代理的主机名及 dnsDomainIs 后缀。"""
    base = (base_url or '').strip()
    if not base:
        return []
    if not base.startswith('http'):
        base = f'https://{base}'
    try:
        host = urlparse(base).netloc.lower().split(':')[0]
    except Exception:
        return []
    if not host:
        return []

    domains = [host]
    parts = host.split('.')
    if len(parts) >= 2:
        root = '.'.join(parts[-2:])
        suffix = f'.{root}'
        if suffix not in domains:
            domains.append(suffix)
    return domains


def build_pac_script(proxy_host: str, proxy_port: int, base_url: str) -> str:
    proxy_host = (proxy_host or '127.0.0.1').strip()
    proxy_port = int(proxy_port or 17888)
    proxy_spec = f'PROXY {proxy_host}:{proxy_port}'

    domains = extract_pac_domains(base_url)
    if not domains:
        return f"""function FindProxyForURL(url, host) {{
  return "{proxy_spec}";
}}
"""

    checks = []
    for item in domains:
        if item.startswith('.'):
            checks.append(f'    dnsDomainIs(host, "{item}")')
        else:
            checks.append(f'host === "{item}"')

    condition = '\n     || '.join(checks)
    return f"""function FindProxyForURL(url, host) {{
  host = host.toLowerCase();
  if ({condition}) {{
    return "{proxy_spec}";
  }}
  return "DIRECT";
}}
"""
