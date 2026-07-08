#!/usr/bin/env bash
# TestHub Docker 部署辅助脚本
# 用法:
#   ./scripts/docker-deploy.sh init          # 首次部署（完整栈）
#   ./scripts/docker-deploy.sh init-external # 首次部署（外部数据库）
#   ./scripts/docker-deploy.sh up            # 更新并启动
#   ./scripts/docker-deploy.sh migrate         # 仅迁移
#   ./scripts/docker-deploy.sh logs            # 查看日志
#   ./scripts/docker-deploy.sh status          # 查看状态
#   ./scripts/docker-deploy.sh stop            # 停止
#   ./scripts/docker-deploy.sh export-image    # 导出镜像 tar

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

COMPOSE="docker compose"
COMPOSE_EXTERNAL="-f docker-compose.yml -f docker-compose.external-db.yml"
IMAGE_NAME="testhub-web:${IMAGE_VERSION:-latest}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; exit 1; }

check_docker() {
    command -v docker >/dev/null 2>&1 || error "Docker 未安装"
    docker compose version >/dev/null 2>&1 || error "Docker Compose 插件未安装"
}

check_env() {
    if [ ! -f .env ]; then
        warn ".env 不存在，从 .env.example 复制..."
        cp .env.example .env
        warn "请编辑 .env 后再执行部署"
        exit 1
    fi
}

cmd_init() {
    check_docker
    check_env
    info "构建并启动完整栈 (web + celery + mysql + redis)..."
    $COMPOSE up -d --build
    info "等待服务就绪..."
    sleep 10
    $COMPOSE ps
    info "部署完成。访问: http://<服务器IP>:${WEB_PORT:-8080}"
    info "创建管理员: $COMPOSE exec web python manage.py createsuperuser"
}

cmd_init_external() {
    check_docker
    check_env
    info "构建并启动（外部 MySQL/Redis）..."
    docker compose $COMPOSE_EXTERNAL up -d --build
    sleep 10
    docker compose $COMPOSE_EXTERNAL ps
    info "部署完成。"
}

cmd_up() {
    check_docker
    check_env
    if grep -q '^DB_HOST=mysql' .env 2>/dev/null || grep -q '^DB_HOST=mysql$' .env 2>/dev/null; then
        $COMPOSE up -d --build
    else
        docker compose $COMPOSE_EXTERNAL up -d --build
    fi
    info "更新完成"
}

cmd_migrate() {
    check_docker
    $COMPOSE exec web python manage.py migrate --noinput
}

cmd_logs() {
    check_docker
    $COMPOSE logs -f --tail=200 web celery
}

cmd_status() {
    check_docker
    $COMPOSE ps
    echo ""
    $COMPOSE exec web python -c "
import shutil, subprocess, os
print('Java:   ', end='')
print(subprocess.getoutput('java -version 2>&1').split(chr(10))[0])
print('Allure: ', end='')
print(subprocess.getoutput('/app/allure/bin/allure --version 2>/dev/null') or 'N/A')
print('Chrome: ', end='')
print(subprocess.getoutput('google-chrome-stable --version 2>/dev/null') or 'N/A')
print('Git:    ', end='')
print(subprocess.getoutput('git --version 2>/dev/null') or 'N/A')
" 2>/dev/null || warn "web 容器未运行"
}

cmd_stop() {
    check_docker
    $COMPOSE down
    info "已停止"
}

cmd_export_image() {
    check_docker
    info "导出镜像到 testhub-web.tar ..."
    docker save "$IMAGE_NAME" -o testhub-web.tar
    info "完成: $(du -h testhub-web.tar | cut -f1) testhub-web.tar"
    info "目标服务器导入: docker load -i testhub-web.tar"
}

case "${1:-}" in
    init)           cmd_init ;;
    init-external)  cmd_init_external ;;
    up)             cmd_up ;;
    migrate)        cmd_migrate ;;
    logs)           cmd_logs ;;
    status)         cmd_status ;;
    stop)           cmd_stop ;;
    export-image)   cmd_export_image ;;
    *)
        echo "用法: $0 {init|init-external|up|migrate|logs|status|stop|export-image}"
        exit 1
        ;;
esac
