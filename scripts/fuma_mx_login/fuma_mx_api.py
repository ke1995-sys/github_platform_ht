#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""孚盟 MX: RSA 加密 pass -> 两步登录 -> 邮件查询。运行前见 README.md"""

from __future__ import annotations

import argparse
import json
import sys
import time
from base64 import b64encode
from copy import deepcopy
from pathlib import Path
from typing import Any

import requests
from Crypto.Cipher import PKCS1_v1_5
from Crypto.PublicKey import RSA

GATEWAY_BASE = "https://586-gateway-pub.laifuyun.com"
SITE_BASE = "https://586.laifuyun.com"

PUBLIC_KEYS = {
    "test": """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAi9mrFc9ojs804ETHu53gztQjgH2y3eBvKhi7wnz1r+Q35Jw4kwtEb1K1FhDT6fNbRA7Ma1Lif/yKYB3ml6ligR3hcNTqTnmU+V65H2t4D1wV545dBnR5RjEu8TDzBZVowVbfG1gn8vJF9j9eYgiaMU0kLeqW/ZkebXeyAJgeqfTeoYmyb7fGz2jhUlhsCTt/uOMzJDGGJ4X307Mr2P1jG/MKvjE/RkwS5c9GgGHICIpb3+bwSOxWmxiNiWx21QgRT+6QmC5fx+8PsYVMoqquJeplQmZXh/qIvSDKVd/A+GU85HglSMqJ0dh+O8tJUGXBjZDS0LJPnKY8FtS5Cp6X3wIDAQAB
-----END PUBLIC KEY-----""",
    "prod": """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAgjscrgaXqoJEwNI9M+DSrvHv2FhatriV65ZyX6O5xTDHga82E6USDSoVtPoWisGUZUAu4adOvkKukjGdTXBlCYO9TbTmedQ6b80VrSobdxPgwFnTz6KTv21oVzAVkhl6yroFkNu+L9LdRVUoh2SdsYcd8dkaCTWYTdBKsasf5qZ6v58FTJqtlbtmT6SoTmYTBHFBuiYNamsgdALz5MhraOTrGjciusIseMnL/UxWqaIFVtCB0CFVMkrNvjtMdh8LqYUWzhZK9wQ3k9n55Afo3dk96hU05BfNhuekRiE01ZKSM030S8zG2nkcMN19SxBioUIJgCL0igVdrYjy78zLNwIDAQAB
-----END PUBLIC KEY-----""",
}

DEFAULT_CONFIG: dict[str, Any] = {
    "username": "zhichunlin",
    "password": "",
    "runtime": "test",
    "company_cid": 2007177,
    "client_ip": "58.34.129.106",
    "mail_detail": {"m_id": 3872515, "type": "details"},
    "mail_search": {
        "subject": "自动化",
        "is_directory": 0,
        "mail_address": "test@ali.fmx.im",
        "sticky_flag": "0,1",
    },
}


def load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        print(f"请先复制 config.example.json 为 {path.name} 并填写 password")
        sys.exit(1)
    cfg = deepcopy(DEFAULT_CONFIG)
    cfg.update(json.loads(path.read_text(encoding="utf-8")))
    if not cfg.get("password"):
        print("请在 config.json 里填写 password")
        sys.exit(1)
    return cfg


def encrypt_pass(plain_password: str, runtime: str = "test") -> str:
    public_key = PUBLIC_KEYS.get(runtime)
    if not public_key:
        raise ValueError(f"runtime 只能是 test/prod: {runtime}")
    cipher = PKCS1_v1_5.new(RSA.import_key(public_key))
    encrypted = cipher.encrypt(plain_password.encode("utf-8"))
    if not encrypted:
        raise RuntimeError("RSA 加密失败")
    return b64encode(encrypted).decode("ascii")


def login_meta(client_ip: str) -> dict[str, Any]:
    return {
        "refer": "logon", "event_source": "MX", "operating_terminal": "pc_网页端",
        "languageForMX5": "zh-cn", "isV5": True, "isV5AndNewMail": True,
        "_filterCompanyId": "", "isNewArchCompany": True, "agent": "Chrome",
        "agentVersion": "149.0.0.0", "device": "pc", "os": "Windows10",
        "platform": "pc", "IP": client_ip,
    }


def mail_common_params(company_cid: int) -> dict[str, str]:
    return {
        "_@#time": str(int(time.time() * 1000)), "event_source": "MX",
        "operating_terminal": "pc_网页端", "languageForMX5": "zh-cn",
        "isV5": "true", "isV5AndNewMail": "true",
        "_filterCompanyId": str(company_cid), "isNewArchCompany": "true",
        "tokenPutInHeaderTemporary": "true",
    }


def json_headers(access_token: str | None = None) -> dict[str, str]:
    h = {
        "Content-Type": "application/json;charset=UTF-8",
        "Accept": "application/json, text/plain, */*",
        "Origin": SITE_BASE, "Referer": f"{SITE_BASE}/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/149.0.0.0 Safari/537.36",
    }
    if access_token:
        h["accesstoken"] = access_token
    return h


def pick_company_code(companies: list[dict], company_cid: int) -> str:
    for item in companies:
        if item.get("cId") == company_cid:
            return item["code"]
    raise ValueError(f"未找到 cId={company_cid}，可选: {[c.get('cId') for c in companies]}")


class FumaMXClient:
    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.session = requests.Session()
        self.access_token: str | None = None

    def login(self) -> str:
        enc = encrypt_pass(self.cfg["password"], self.cfg.get("runtime", "test"))
        print(f"[1/3] pass 已加密，长度 {len(enc)}")
        meta = login_meta(self.cfg.get("client_ip", "127.0.0.1"))
        auth = self.session.post(
            f"{GATEWAY_BASE}/auth-server/login/auth",
            headers=json_headers(), json={"user": self.cfg["username"], "pass": enc, **meta}, timeout=30,
        ).json()
        if str(auth.get("code")) != "0":
            raise RuntimeError(f"auth 失败: {auth}")
        tmp = auth["data"]["accessToken"]["value"]
        code = pick_company_code(auth["data"]["companies"], int(self.cfg["company_cid"]))
        print(f"[2/3] auth 成功，临时 token={tmp}")
        tok = self.session.post(
            f"{GATEWAY_BASE}/auth-server/login/codeForToken",
            headers=json_headers(),
            json={"code": code, "user": self.cfg["username"], "pass": enc,
                  "individualAccessToken": tmp, **meta},
            timeout=30,
        ).json()
        if str(tok.get("code")) != "0":
            raise RuntimeError(f"codeForToken 失败: {tok}")
        self.access_token = tok["data"]["value"]
        print(f"[3/3] 登录成功，token={self.access_token}")
        return self.access_token

    def get_mail_detail(self) -> dict[str, Any]:
        d = self.cfg.get("mail_detail", {})
        p = {"mId": d.get("m_id", 3872515), "type": d.get("type", "details"),
             **mail_common_params(int(self.cfg["company_cid"]))}
        r = self.session.get(f"{SITE_BASE}/pcapi/mailServer/getMailCurrent",
                             headers=json_headers(self.access_token), params=p, timeout=30)
        r.raise_for_status()
        return r.json()

    def search_mails(self) -> dict[str, Any]:
        s = self.cfg.get("mail_search", {})
        p = {"subject": s.get("subject", ""), "isDirectory": s.get("is_directory", 0),
             "mailAddress": s.get("mail_address", ""), "stickyFlag": s.get("sticky_flag", "0,1"),
             **mail_common_params(int(self.cfg["company_cid"]))}
        r = self.session.get(f"{SITE_BASE}/pcapi/mailServer/mail-server/mails/search",
                             headers=json_headers(self.access_token), params=p, timeout=30)
        r.raise_for_status()
        return r.json()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=str(Path(__file__).with_name("config.json")))
    p.add_argument("--search-only", action="store_true")
    p.add_argument("--detail-only", action="store_true")
    a = p.parse_args()
    c = FumaMXClient(load_config(Path(a.config)))
    c.login()
    if not a.search_only:
        print("\n===== 邮件详情 =====\n", json.dumps(c.get_mail_detail(), ensure_ascii=False, indent=2)[:4000])
    if not a.detail_only:
        print("\n===== 邮件搜索 =====\n", json.dumps(c.search_mails(), ensure_ascii=False, indent=2)[:4000])


if __name__ == "__main__":
    main()
