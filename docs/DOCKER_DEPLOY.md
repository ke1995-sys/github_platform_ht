# TestHub Docker 部署手册

本文档面向 **运维 / 测试 / 开发**，按步骤即可在 Linux 服务器（含私有云）上完成 TestHub 的 Docker 部署。  
其他人拿到本文档 + 代码仓库，无需额外口头说明即可完成部署。

---

## 目录

0. [给其他同事部署（Git 与文档）](#0-给其他同事部署git-与文档)
1. [架构说明](#1-架构说明)
2. [镜像内已包含的组件](#2-镜像内已包含的组件)
3. [服务器配置选型](#3-服务器配置选型)
4. [部署模式选择](#4-部署模式选择)
5. [首次部署（完整栈）](#5-首次部署完整栈)
6. [首次部署（外部 MySQL/Redis）](#6-首次部署外部-mysqlredis)
7. [环境变量说明](#7-环境变量说明)
8. [日常更新与迁移](#8-日常更新与迁移)
9. [Jenkins / Git 自动化](#9-jenkins--git-自动化)
10. [镜像导出与迁移](#10-镜像导出与迁移)
11. [验证清单](#11-验证清单)
12. [故障排查](#12-故障排查)
13. [资源与性能调优](#13-资源与性能调优)

---

## 0. 给其他同事部署（Git 与文档）

### 0.1 需要提交到 Git 吗？

**要。** 所有 Docker 部署相关文件都应放进 Git 仓库，其他人 `git clone` 后就能部署，**不需要你单独发文件**。

| 提交到 Git（必须） | 不要提交 Git |
|-------------------|--------------|
| `docs/DOCKER_DEPLOY.md`（部署手册） | `.env`（含密码，每台服务器各自创建） |
| `Dockerfile` | `testhub-web.tar`（导出的镜像包） |
| `docker-compose.yml` | `media/` 业务数据 |
| `docker-compose.external-db.yml` | 数据库备份 `.sql`（单独保管） |
| `docker/`（nginx、entrypoint 等） | |
| `scripts/docker-deploy.sh` | |
| `.env.example`（配置模板） | |
| `.dockerignore` | |
| `Jenkinsfile`（可选，以后 CI/CD 用） | |

### 0.2 其他人只看部署手册就行吗？

**是的，入口就是部署手册。** 同事 **不必逐行读 Dockerfile**，按下面做即可：

```text
1. git clone <仓库地址>
2. 阅读 docs/DOCKER_DEPLOY.md（本文档）
3. cp .env.example .env 并按文档修改
4. ./scripts/docker-deploy.sh init
5. docker compose exec web python manage.py createsuperuser
6. 浏览器访问 http://服务器IP:8080
```

脚本和 compose 会自动使用 Git 里的 `Dockerfile`、`docker-compose.yml` 等，**无需手动复制**。

### 0.3 你本地改完部署文件后怎么做？

```bash
git add Dockerfile docker-compose.yml docker-compose.external-db.yml docker/ scripts/docker-deploy.sh .env.example docs/DOCKER_DEPLOY.md Jenkinsfile .dockerignore
git commit -m "docs: 更新 Docker 部署配置"
git push
```

同事执行 `git pull` 后，再 `./scripts/docker-deploy.sh up` 即可获得最新部署方式。

### 0.4 两种交付方式对比

| 方式 | 适用场景 | 同事需要 |
|------|----------|----------|
| **Git + 部署手册（推荐）** | 测试组、公司内网、可访问 Git | clone 仓库 + 按文档操作 |
| **导出镜像 tar** | 目标服务器无法 build / 无法访问外网 | 你导出 `testhub-web.tar` + 给 `.env.example` + 部署手册 |

> 镜像 tar 只含应用程序，**不含数据库数据**；数据需单独 `mysqldump` 备份。

---

## 1. 架构说明

### 1.1 容器组成

| 容器 | 作用 | 是否必须 |
|------|------|----------|
| **web** | Nginx + Daphne(ASGI) + Django + 前端静态文件 + Chrome/Allure 等 | 必须 |
| **celery** | 定时任务、异步任务（API/UI 自动化调度） | 强烈建议 |
| **mysql** | 数据库（完整栈模式） | 可选（可用外部库） |
| **redis** | Celery / Channels / 缓存 | 可选（可用外部 Redis） |

### 1.2 请求流向

```text
浏览器
  │  http://服务器IP:8080
  ▼
[Nginx :80]  ── 静态前端 /static /media
  │
  ├── /api/*  ──> [Daphne :8000] ──> Django
  └── /ws/*   ──> [Daphne :8000] ──> WebSocket
```

### 1.3 与本地开发的区别

| 项目 | 本地开发 | Docker 部署 |
|------|----------|-------------|
| 前端 | `npm run dev` 热更新 | `npm run build` 后由 Nginx 提供 |
| 后端 | `runserver` / `daphne` | 容器内 Daphne + Supervisor |
| MySQL/Redis | 本机安装 | compose 自带或连外部 |
| 浏览器驱动 | 手动安装 | 镜像构建时预装 |

---

## 2. 镜像内已包含的组件

`Dockerfile` 构建的应用镜像 **已内置** 以下依赖，**无需在宿主机单独安装**：

| 组件 | 版本/说明 | 用途 |
|------|-----------|------|
| Python 3.12 | 基础运行时 | Django 后端 |
| Node 20 | 仅构建阶段 | 前端 `npm run build` |
| Nginx | 反向代理 | 前端静态文件 + API 转发 |
| Daphne | ASGI 服务器 | API + WebSocket |
| OpenJDK 17 | JRE | Allure 报告生成 |
| Allure CLI | 项目 `allure/` 目录 | API/APP 测试报告 |
| Google Chrome | stable + 禁用自动更新策略 | Selenium UI 自动化 |
| Playwright Chromium | `playwright install` | Playwright UI 自动化 |
| ChromeDriver | 构建时预下载 | Selenium 驱动 |
| Git | 系统包 | Jenkins/容器内拉代码 |
| 字体 (Noto CJK 等) | 系统包 | 中文截图/OCR |

> **说明：** APP 真机自动化（ADB）需在宿主机或专用节点单独配置 Android 环境，不在本镜像默认范围内。

---

## 3. 服务器配置选型

本节按 **测试组使用场景** 和 **并发执行用例** 给出配置建议。  
你的私有云当前为 **2 核 / 2GB**，属于「最低可跑」，**不适合多人同时跑 UI 自动化**。

### 3.1 资源消耗来自哪里？

| 组件 | 大致占用 | 说明 |
|------|----------|------|
| web 容器（Django + Nginx） | 300~600MB | 日常浏览、API 管理 |
| mysql 容器 | 300~512MB | 用例、执行记录、用户数据 |
| redis 容器 | 50~128MB | Celery、WebSocket |
| celery 容器 | 200~500MB | 定时任务、异步执行 |
| **Chrome / Playwright（每个浏览器实例）** | **300~800MB+** | UI 自动化最吃内存 |
| Allure 报告生成（Java） | 临时 200~500MB | 生成报告时短时占用 |
| Docker 镜像 + 系统 | 2~3GB 磁盘 | 首次 build 后占用 |

当前 `docker-compose.yml` 中 Celery 为 **`--pool=solo --concurrency=1`**，即 **默认同一个 celery 容器一次只跑 1 个异步任务**。  
UI 自动化若在 web/celery 里启动浏览器，**每多开一个浏览器，就多占几百 MB 内存**。

### 3.2 推荐配置（按使用场景）

#### 场景 A：测试组日常管理（不常跑 UI 自动化）

> 主要做：用例管理、API 测试、手工测试、偶尔单次 UI 执行

| 项目 | 推荐 |
|------|------|
| CPU | 2 核 |
| 内存 | **4GB** |
| 磁盘 | 40GB |
| 并发 | 5~10 人同时使用平台；API 测试少量并发 |

**你的 2GB 机器**：能跑，但容易 swap 卡顿，**仅适合个人验证部署流程**。

---

#### 场景 B：测试组标准环境（推荐）

> 主要做：A 场景 + 定时任务 + 偶尔 UI 自动化 + Allure 报告

| 项目 | 推荐 |
|------|------|
| CPU | **4 核** |
| 内存 | **8GB** |
| 磁盘 | **80GB**（报告、截图会持续增长） |
| 并发 | 10~20 人使用平台；**同时 1~2 个 UI 用例**执行 |

这是 **测试组长期使用** 的性价比配置。

---

#### 场景 C：高并发 UI / API 自动化

> 主要做：多人同时触发 UI 套件、批量 API 压测、频繁 Allure 报告

| 项目 | 推荐 |
|------|------|
| CPU | **8 核+** |
| 内存 | **16GB+** |
| 磁盘 | **100GB+ SSD** |
| 并发 | 同时 **3~5 个浏览器实例**；可考虑 web/celery 拆多实例 |

可选优化：

- MySQL / Redis 用 **外部独立服务**，减轻单机压力  
- 增加 celery worker 容器数量（需改 compose）  
- UI 自动化专用节点，与 web 服务分离  

---

### 3.3 快速选型表

| 场景 | CPU | 内存 | 磁盘 | 适合 |
|------|-----|------|------|------|
| 最低可跑（验证部署） | 2 核 | 2GB | 40GB | 单人试用、功能验证 |
| 测试组基础 | 2 核 | 4GB | 40GB | 用例管理 + API 测试 |
| **测试组推荐** | **4 核** | **8GB** | **80GB** | 含 UI 自动化 + 定时任务 |
| 高并发自动化 | 8 核+ | 16GB+ | 100GB+ | 多人 + 多浏览器并行 |

### 3.4 其他要求

| 项目 | 要求 |
|------|------|
| OS | Ubuntu 20.04+ / 22.04 / 24.04（推荐） |
| 架构 | **linux/amd64**（x86_64） |
| 网络 | build 需访问外网（或配置镜像加速）；浏览器驱动下载需网络 |

### 3.5 安装 Docker（Ubuntu 24.04 示例）

```bash
sudo apt update
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "${VERSION_CODENAME}") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
# 重新 SSH 登录后验证
docker --version
docker compose version
```

### 3.6 防火墙 / 安全组

放行 Web 端口（默认 **8080**）：

```bash
sudo ufw allow 8080/tcp
sudo ufw status
```

云控制台安全组同样需要放行对应端口。

---

## 4. 部署模式选择

### 模式 A：完整栈（个人服务器 / 公司未提供数据库）

```text
web + celery + mysql + redis  （4 个容器，一条命令启动）
```

`.env` 中：

```env
DB_HOST=mysql
REDIS_URL=redis://redis:6379/0
```

### 模式 B：外部数据库（公司已有 MySQL/Redis）

```text
web + celery  （仅 2 个容器）
```

`.env` 中：

```env
DB_HOST=company-mysql.example.com
DB_PORT=3306
DB_USER=testhub
DB_PASSWORD=xxxx
REDIS_URL=redis://:password@company-redis:6379/1
```

### 模式 C：外部库 + 宿主机安装 MySQL（Linux 服务器模拟）

应用在 Docker，MySQL/Redis 装在宿主机：

```env
DB_HOST=172.17.0.1
REDIS_URL=redis://172.17.0.1:6379/0
```

使用 `docker-compose.external-db.yml` 启动，不启动 mysql/redis 容器。

---

## 5. 首次部署（完整栈）

### 5.1 获取代码

```bash
cd /opt
sudo git clone <你的仓库地址> testhub_platform
sudo chown -R $USER:$USER testhub_platform
cd testhub_platform
```

或通过 `scp` / `rsync` 上传代码包。

### 5.2 配置环境变量

```bash
cp .env.example .env
nano .env   # 或 vim
```

**至少修改以下项：**

```env
SECRET_KEY=请替换为随机长字符串
DEBUG=False
ALLOWED_HOSTS=你的服务器IP或域名
WEB_PORT=8080

DB_HOST=mysql
DB_NAME=testhub
DB_USER=root
DB_PASSWORD=请设置强密码

REDIS_URL=redis://redis:6379/0

# 前端访问地址（CORS / CSRF）
CORS_ALLOWED_ORIGINS=http://你的服务器IP:8080
CSRF_TRUSTED_ORIGINS=http://你的服务器IP:8080
```

### 5.3 构建并启动

**方式 1：部署脚本（推荐）**

```bash
chmod +x scripts/docker-deploy.sh
./scripts/docker-deploy.sh init
```

**方式 2：手动命令**

```bash
docker compose up -d --build
```

首次构建约 **15~40 分钟**（取决于网络，需下载 Python 包、Chrome、Playwright 等）。

### 5.4 创建管理员

```bash
docker compose exec web python manage.py createsuperuser
```

### 5.5 访问

- 前端：`http://<服务器IP>:8080`
- API 文档：`http://<服务器IP>:8080/api/docs/`
- Admin：`http://<服务器IP>:8080/admin/`

> 数据库迁移 `migrate` 在容器启动时 **自动执行**（见 `docker/entrypoint.sh`）。

---

## 6. 首次部署（外部 MySQL/Redis）

### 6.1 准备外部数据库

在公司 MySQL 中创建：

```sql
CREATE DATABASE testhub DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'testhub'@'%' IDENTIFIED BY '强密码';
GRANT ALL ON testhub.* TO 'testhub'@'%';
FLUSH PRIVILEGES;
```

确认 Docker 容器网络能访问公司 MySQL/Redis（防火墙、白名单）。

### 6.2 配置 `.env`

```env
DB_HOST=company-mysql.internal
DB_PORT=3306
DB_NAME=testhub
DB_USER=testhub
DB_PASSWORD=强密码

REDIS_URL=redis://:redis密码@company-redis:6379/1
```

### 6.3 启动

```bash
./scripts/docker-deploy.sh init-external
```

或：

```bash
docker compose -f docker-compose.yml -f docker-compose.external-db.yml up -d --build
```

---

## 7. 环境变量说明

| 变量 | 必填 | 说明 |
|------|------|------|
| `SECRET_KEY` | 是 | Django 密钥，生产必须随机 |
| `DEBUG` | 是 | 生产设 `False` |
| `ALLOWED_HOSTS` | 是 | 逗号分隔，如 `192.168.1.10,testhub.company.com` |
| `WEB_PORT` | 否 | 宿主机映射端口，默认 `8080` |
| `DB_HOST` | 是 | 完整栈填 `mysql`；外部填 IP/域名 |
| `DB_NAME` | 是 | 数据库名 |
| `DB_USER` | 是 | 数据库用户 |
| `DB_PASSWORD` | 是 | 数据库密码 |
| `DB_PORT` | 否 | 默认 `3306` |
| `REDIS_URL` | 是 | 完整栈 `redis://redis:6379/0` |
| `CORS_ALLOWED_ORIGINS` | 生产建议 | 前端访问地址 |
| `CSRF_TRUSTED_ORIGINS` | 生产建议 | 与 CORS 保持一致 |
| `REFRESH_WEBDRIVERS_ON_START` | 否 | `true` 时每次启动刷新 ChromeDriver |
| `LANGUAGE_CODE` | 否 | 默认 `zh-hans` |
| `TIME_ZONE` | 否 | 默认 `Asia/Shanghai` |

容器内自动设置（无需手动配置）：

| 变量 | 值 |
|------|-----|
| `JAVA_HOME` | `/usr/lib/jvm/java-17-openjdk-amd64` |
| `PLAYWRIGHT_BROWSERS_PATH` | `/ms-playwright` |
| `CHROME_BIN` | `/usr/bin/google-chrome-stable` |

---

## 8. 日常更新与迁移

### 8.1 代码更新（手动）

```bash
cd /opt/testhub_platform
git pull

# 重建并启动（含前端 build）
docker compose up -d --build

# 若 models 有变更，migrate 会在 entrypoint 自动执行
# 也可手动执行：
docker compose exec web python manage.py migrate --noinput
```

或使用脚本：

```bash
./scripts/docker-deploy.sh up
```

### 8.2 仅重启

```bash
docker compose restart web celery
```

### 8.3 查看日志

```bash
docker compose logs -f web celery
# 或
./scripts/docker-deploy.sh logs
```

### 8.4 停止

```bash
docker compose down
# 或
./scripts/docker-deploy.sh stop
```

> `docker compose down` **不会删除** 数据库 volume（`testhub_mysql_data`），数据保留。

---

## 9. Jenkins / Git 自动化

### 9.1 Jenkins 流水线需要做什么

**仅 `git pull` 不够**，完整发布至少包含：

1. 拉取代码  
2. `docker compose build`  
3. `docker compose up -d`  
4. 数据库迁移（entrypoint 已自动执行，可额外 `--exec migrate` 双保险）  
5. 健康检查  

### 9.2 Jenkinsfile 示例

保存为项目根目录 `Jenkinsfile`：

```groovy
pipeline {
    agent any

    environment {
        APP_DIR = '/opt/testhub_platform'
    }

    stages {
        stage('Checkout') {
            steps {
                dir("${APP_DIR}") {
                    sh 'git pull origin main'
                }
            }
        }

        stage('Build & Deploy') {
            steps {
                dir("${APP_DIR}") {
                    sh 'docker compose up -d --build'
                }
            }
        }

        stage('Migrate') {
            steps {
                dir("${APP_DIR}") {
                    sh 'docker compose exec -T web python manage.py migrate --noinput'
                }
            }
        }

        stage('Health Check') {
            steps {
                dir("${APP_DIR}") {
                    sh 'sleep 15 && curl -f http://127.0.0.1:8080/api/schema/ || exit 1'
                }
            }
        }
    }

    post {
        failure {
            dir("${APP_DIR}") {
                sh 'docker compose logs --tail=100 web'
            }
        }
    }
}
```

### 9.3 容器内 Git 拉代码

镜像内 **已安装 Git**。若 Jenkins 在宿主机执行 `git pull` 后 build，容器内不需要再拉代码。  
若需在容器内拉代码（不推荐，建议 CI 在宿主机 build 镜像）：

```bash
docker compose exec web git -C /app pull
docker compose up -d --build
```

---

## 10. 镜像导出与迁移

### 10.1 从测试服务器导出

```bash
cd /opt/testhub_platform
docker compose build
./scripts/docker-deploy.sh export-image
# 生成 testhub-web.tar
```

### 10.2 在公司服务器导入

```bash
docker load -i testhub-web.tar
cd /opt/testhub_platform
cp .env.example .env   # 改成公司环境
docker compose -f docker-compose.yml -f docker-compose.external-db.yml up -d
docker compose exec web python manage.py createsuperuser
```

> 镜像 **不含数据库数据**。数据需单独 `mysqldump` 备份恢复。

---

## 11. 验证清单

部署完成后逐项检查：

```bash
# 1. 容器状态
docker compose ps

# 2. 组件版本（在 web 容器内）
docker compose exec web java -version
docker compose exec web /app/allure/bin/allure --version
docker compose exec web google-chrome-stable --version
docker compose exec web git --version

# 3. API 健康
curl -I http://127.0.0.1:8080/api/schema/

# 4. 数据库连接
docker compose exec web python manage.py showmigrations --plan | tail -5

# 5. Celery
docker compose logs celery --tail=20
```

浏览器验证：

- [ ] 登录页正常  
- [ ] API 测试模块可用  
- [ ] UI 自动化可执行（Playwright/Selenium）  
- [ ] 测试报告 / Allure 可生成  
- [ ] WebSocket 进度推送正常（APP 自动化）  

---

## 12. 故障排查

### 12.1 构建失败 / 网络超时

```bash
# 使用国内镜像（在 Dockerfile 或 pip 配置中）
# 或配置 Docker Hub 镜像加速
```

常见：Chrome / Playwright 下载慢 → 多试几次或配置代理。

### 12.2 无法连接 MySQL

```bash
docker compose logs mysql
docker compose exec web nc -zv mysql 3306
```

- 完整栈：确认 `DB_HOST=mysql`  
- 外部库：确认 IP 白名单、账号权限  

### 12.3 Allure 报告生成失败

```bash
docker compose exec web java -version
docker compose exec web /app/allure/bin/allure --version
```

需 Java + 项目 `allure/` 目录完整。

### 12.4 UI 自动化 Chrome 失败

```bash
docker compose exec web google-chrome-stable --version
docker compose exec web python manage.py download_webdrivers --browsers chrome
```

容器需足够 `/dev/shm`（compose 已设 `shm_size: 512mb`）。

### 12.5 端口被占用

修改 `.env` 中 `WEB_PORT=8081`，重新 `docker compose up -d`。

### 12.6 内存不足（2GB 服务器）

- 仅保留 `web`，临时停 celery：`docker compose stop celery`  
- 或使用外部 MySQL/Redis，减少容器数量  
- 建议升级到 4GB  

---

## 13. 资源与性能调优

### 13.1 2GB 内存服务器（你的私有云现状）

`docker-compose.yml` 已设置内存限制：

| 容器 | 限制 |
|------|------|
| web | 1536M |
| celery | 1024M |
| mysql | 512M |
| redis | 128M |

2GB 宿主机跑完整栈会 **swap 频繁**，建议：

1. **仅用于验证部署流程**，不要作为测试组正式环境  
2. 临时停 celery 释放内存：`docker compose stop celery`  
3. **不要同时跑 UI 自动化**（Chrome 极易 OOM）  
4. 正式给测试组使用 → 升级到 **4 核 8GB**（见 [3.2 场景 B](#场景-b测试组标准环境推荐)）

### 13.2 并发用例执行建议

| 并发类型 | 2GB 机器 | 4GB 机器 | 8GB 机器 |
|----------|----------|----------|----------|
| 多人登录浏览 | 勉强 | ✅ | ✅ |
| API 测试并行 | 少量 | ✅ | ✅ |
| UI 自动化（1 个浏览器） | ❌ 不推荐 | ✅ | ✅ |
| UI 自动化（2+ 浏览器） | ❌ | 勉强 | ✅ |
| 定时任务 + UI 同时跑 | ❌ | 谨慎 | ✅ |

若测试组需要 **经常跑 UI 自动化**，请按 [场景 B](#场景-b测试组标准环境推荐) 配置服务器。

### 13.3 磁盘维护

以下目录会持续增长，建议定期清理或扩容：

- `media/` — 截图、Allure 报告、上传附件  
- Docker 构建缓存 — `docker system prune`（谨慎使用）  

建议 **每月检查** `df -h`，磁盘使用超过 80% 时清理历史报告。

### 13.4 测试 / 生产环境建议

- 测试组：`DEBUG=True`、`ALLOWED_HOSTS=*` 可接受  
- 对外生产：`DEBUG=False`、强 `SECRET_KEY`、HTTPS 网关  
- 定期备份 MySQL volume 或外部库  
- 前面加公司 Nginx / HTTPS 网关（如有要求）  

---

## 附录：常用命令速查

| 操作 | 命令 |
|------|------|
| 首次部署 | `./scripts/docker-deploy.sh init` |
| 外部库部署 | `./scripts/docker-deploy.sh init-external` |
| 更新部署 | `./scripts/docker-deploy.sh up` |
| 查看状态 | `./scripts/docker-deploy.sh status` |
| 查看日志 | `./scripts/docker-deploy.sh logs` |
| 数据库迁移 | `docker compose exec web python manage.py migrate` |
| 创建超管 | `docker compose exec web python manage.py createsuperuser` |
| 进入容器 | `docker compose exec web bash` |
| 导出镜像 | `./scripts/docker-deploy.sh export-image` |
| 停止 | `docker compose down` |

---

## 附录：文件清单

| 文件 | 说明 |
|------|------|
| `Dockerfile` | 应用镜像（含 Python/Chrome/Allure/Java/Git/Nginx） |
| `docker-compose.yml` | 完整栈编排 |
| `docker-compose.external-db.yml` | 外部数据库覆盖配置 |
| `docker/entrypoint.sh` | 启动前 wait + migrate + collectstatic |
| `docker/nginx/nginx.conf` | Nginx 配置 |
| `docker/supervisord.conf` | Daphne + Nginx 进程管理 |
| `scripts/docker-deploy.sh` | 一键部署脚本 |
| `.env.example` | 环境变量模板 |

---

**文档版本：** 1.0  
**适用项目：** TestHub Platform  
**维护：** 随 `Dockerfile` / `docker-compose.yml` 变更同步更新
