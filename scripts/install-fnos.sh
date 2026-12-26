#!/bin/sh
# Usage: sh install-fnos.sh http://NAS_HOST:3081
set -eu

die() { printf '%s\n' "$*" >&2; exit 1; }

origin=${1:-}
printf '%s\n' "$origin" | grep -Eq '^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?$' ||
    die '请传入浏览器使用的完整站点地址，例如 http://nas.local:3081，结尾不带斜杠。'

for tool in docker git openssl; do
    command -v "$tool" >/dev/null 2>&1 || die "缺少命令：$tool"
done
docker compose version >/dev/null || die '需要 Docker Compose v2。'
docker info >/dev/null || die 'Docker 未运行，或当前帐号没有 Docker 权限。'

if [ ! -f docker-compose.yml ] || [ ! -f deploy/docker/entrypoint.sh ]; then
    if [ ! -d web1 ]; then
        git clone --depth 1 https://github.com/canmingwei27-star/web1.git web1
    fi
    cd web1
fi
[ -f docker-compose.yml ] && [ -f deploy/docker/entrypoint.sh ] || die '当前目录不是 web1。'

if [ ! -e .env ]; then
    password=$(openssl rand -hex 16)
    secret=$(openssl rand -hex 32)
    (
        umask 077
        set -C
        cat > .env <<EOF
PORT=3081
ADMIN_PASSWORD=$password
IVYEA_OPS_SECRET=$secret
IVYEA_OPS_ALLOWED_ORIGINS=$origin
EOF
    )
    printf '初始管理员：admin\n初始密码：%s\n' "$password"
else
    printf '%s\n' '使用已有 .env；保留其中的端口、认证配置及站点地址。'
fi

docker compose pull app || docker compose build app
docker compose pull updater || docker compose build updater
docker compose up -d --no-build --wait --wait-timeout 240
printf '\nweb1 已通过容器健康检查。新安装访问 %s；已有部署使用原地址。\n' "$origin"
