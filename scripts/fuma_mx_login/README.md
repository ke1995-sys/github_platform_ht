# 孚盟 MX 登录 + 邮件查询（Python）

> 建议把整个 `fuma_mx_login` 文件夹放到桌面使用，与 TestHub 项目无关。

## 功能

1. **RSA 加密** `pass`（与 JMeter / 浏览器 JSEncrypt 一致）
2. **两步登录**：`auth` → `codeForToken`
3. **邮件查询**：
   - 邮件详情：`GET /pcapi/mailServer/getMailCurrent`
   - 邮件高级搜索：`GET /pcapi/mailServer/mail-server/mails/search`

## 安装

```powershell
cd 桌面\fuma_mx_login
pip install -r requirements.txt
copy config.example.json config.json
```

编辑 `config.json`，填写 `password`（明文密码）。

## 运行

```powershell
python fuma_mx_api.py
python fuma_mx_api.py --detail-only
python fuma_mx_api.py --search-only
```

## 配置说明

| 字段 | 说明 |
|------|------|
| username | 登录账号 |
| password | 明文密码（勿提交 Git） |
| runtime | `test`=586 环境，`prod`=生产 |
| company_cid | 企业 ID，默认 `2007177` |
| mail_detail.m_id | 邮件 ID |
| mail_search.subject | 搜索关键词 |

## 成功输出

```text
[1/3] pass 已加密，长度 344
[2/3] auth 成功，临时 token=...
[3/3] 登录成功，token=...
===== 邮件详情 =====
{ "code": "0", ... }
```

## 常见问题

| 现象 | 处理 |
|------|------|
| 4005 密码错误 | 检查 password、runtime=test |
| 找不到企业 | 改 company_cid |
| No module named Crypto | pip install pycryptodome |

## 与 JMeter 对应

| JMeter | Python |
|--------|--------|
| encrypt_login_pass.js | encrypt_pass() |
| 临时登录token | login/auth |
| 选择企业后正式token | codeForToken |
| accesstoken 头 | headers['accesstoken'] |
| 邮件查询单个详情 | get_mail_detail() |
| 邮件高级搜索 | search_mails() |
