"""
录制代理：本地 CA 与按域名签发的 MITM 证书（用于 HTTPS 抓包）
"""
import datetime
import os
from pathlib import Path

from django.conf import settings
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def get_proxy_cert_dir() -> Path:
    cert_dir = Path(settings.MEDIA_ROOT) / 'recording_proxy'
    cert_dir.mkdir(parents=True, exist_ok=True)
    return cert_dir


def get_mitm_confdir() -> Path:
    """mitmproxy 配置与 CA 证书目录。"""
    cert_dir = get_proxy_cert_dir() / 'mitmproxy'
    cert_dir.mkdir(parents=True, exist_ok=True)
    return cert_dir


def get_mitm_ca_cert_path() -> Path:
    """供下载安装的 CA 证书（TestHub 统一根证书）。"""
    ca_cert_path, _ = ensure_ca_certificate()
    return ca_cert_path


def sync_mitmproxy_confdir_from_testhub_ca() -> Path:
    """让 mitmproxy 使用 TestHub 根证书签发站点证书，与用户安装的 CA 一致。"""
    from mitmproxy.certs import DEFAULT_DHPARAM

    confdir = get_mitm_confdir()
    ca_cert_path, ca_key_path = ensure_ca_certificate()
    key_pem = ca_key_path.read_bytes()
    cert_pem = ca_cert_path.read_bytes()

    (confdir / 'mitmproxy-ca.pem').write_bytes(key_pem + cert_pem)
    (confdir / 'mitmproxy-ca-cert.pem').write_bytes(cert_pem)
    (confdir / 'mitmproxy-ca-cert.cer').write_bytes(cert_pem)

    dhparam = confdir / 'mitmproxy-dhparam.pem'
    if not dhparam.exists():
        dhparam.write_bytes(DEFAULT_DHPARAM)

    return ca_cert_path


def ensure_ca_certificate() -> tuple[Path, Path]:
    """返回 (ca_cert_path, ca_key_path)，不存在则生成。"""
    cert_dir = get_proxy_cert_dir()
    ca_cert_path = cert_dir / 'TestHub-Recording-CA.crt'
    ca_key_path = cert_dir / 'TestHub-Recording-CA.key'
    if ca_cert_path.exists() and ca_key_path.exists():
        return ca_cert_path, ca_key_path

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, 'CN'),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, 'TestHub Recording Proxy'),
        x509.NameAttribute(NameOID.COMMON_NAME, 'TestHub Recording CA'),
    ])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.utcnow())
        .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(key, hashes.SHA256())
    )
    ca_cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    ca_key_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    return ca_cert_path, ca_key_path


def get_host_certificate(hostname: str) -> tuple[str, str]:
    """为指定域名生成/缓存 MITM 证书，返回 (cert_pem_path, key_pem_path)。"""
    cert_dir = get_proxy_cert_dir() / 'hosts'
    cert_dir.mkdir(parents=True, exist_ok=True)
    safe_name = hostname.replace(':', '_').replace('*', 'x')
    cert_path = cert_dir / f'{safe_name}.crt'
    key_path = cert_dir / f'{safe_name}.key'
    if cert_path.exists() and key_path.exists():
        return str(cert_path), str(key_path)

    ca_cert_path, ca_key_path = ensure_ca_certificate()
    ca_cert = x509.load_pem_x509_certificate(ca_cert_path.read_bytes())
    ca_key = serialization.load_pem_private_key(ca_key_path.read_bytes(), password=None)

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(ca_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.utcnow())
        .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=825))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(hostname)]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    return str(cert_path), str(key_path)
