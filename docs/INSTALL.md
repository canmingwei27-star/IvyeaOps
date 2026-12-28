# web1 部署手册 · 新设备从零搭建

web1 使用飞牛 fnOS 的 Docker Compose。新设备默认通过 `3081` 提供网页访问。以下步骤适用于空白部署，有旧数据时见[迁移到新设备](#5-迁移到新设备)。

## 0. 新设备前提

在飞牛启用 Docker 和 SSH。用可以运行 Docker 的账号登录，在有写权限的共享目录执行安装。确认设备有 `docker compose`、`git`、`curl` 和 `openssl`，并能访问 GitHub 与 GHCR。首次安装优先拉取镜像，拉取失败时还需要访问基础镜像和构建依赖源。

```sh
docker compose version
docker info
```

使用已有 MySQL 的新设备请直接执行第 2 节。一键脚本默认使用本地存储。

## 1. 一键安装网站

```sh
curl -fsSL https://raw.githubusercontent.com/canmingwei27-star/web1/main/scripts/install-fnos.sh | sh -s -- http://nas.local:3081
```

把 `nas.local` 换成浏览器实际使用的**新设备 IP 或主机名**。安装脚本在当前目录下创建 `web1/`，生成管理员密码和会话密钥，并启动网站及更新助手。在浏览器打开同一地址，用 `admin` 和终端显示的初始密码登录。

## 2. 通过飞牛 Docker 界面安装

先按[数据库说明](MYSQL-MIGRATION.md)创建独立的空库和用户。下载仓库后，在项目目录创建 `.env`，再从飞牛 Docker 项目管理中导入 `docker-compose.yml`。先将下方示例中的密码、会话密钥和站点地址替换为自己的值。随机密钥可用 `openssl rand -hex 32` 生成。

```dotenv
PORT=3081
WEB1_MYSQL_CORE=1
DB_HOST=替换为容器可访问的数据库地址
DB_PORT=3306
DB_NAME=web1
DB_USER=web1app
DB_PASSWORD=替换为数据库专用密码
ADMIN_PASSWORD=替换成独立的管理员密码
IVYEA_OPS_SECRET=替换成随机会话密钥
IVYEA_OPS_ALLOWED_ORIGINS=http://nas.local:3081
```

如果端口已被占用，可以在这个安装方式中修改 `PORT`，并同步修改 `IVYEA_OPS_ALLOWED_ORIGINS` 和浏览器访问地址。项目根目录的 `.env` 含凭据，应限制访问权限。

## 3. 验证清单

在项目目录运行：

```sh
docker compose ps
curl -fsS http://127.0.0.1:3081/api/health
```

健康检查通过后，从另一台设备访问网页并登录，在「系统更新」确认更新助手在线。遇到问题可查看 `docker compose logs --tail=100 app updater`，常见问题见[排障手册](TROUBLESHOOTING.md)。

## 4. 数据卷与网页自动更新

- `ivyea-ops-data` 保存上传文件、本地配置和密钥。MySQL 需要单独备份。
- `ivyea-agent-data` 保存 IvyeaAgent 的知识库、模型和本地配置。
- `web1-update-state` 保存更新状态，`web1-update-backups` 保存更新前备份。Docker 管理镜像和数据卷的实际存放位置。
- 在左侧「系统更新」可检查、安装或停止下载。助手默认每 5 分钟检查已发布的镜像，可在网页开关自动安装。
- 首次安装和自动更新使用 `ghcr.io/canmingwei27-star/web1:latest`。助手镜像是 `ghcr.io/canmingwei27-star/web1-updater:latest`。助手独立访问 Docker socket，网站通过状态卷提交更新请求。
- 更换容器前会备份两个业务卷。健康检查失败时会恢复旧容器，备份用于需要时单独恢复数据。数据格式有变化时，按迁移要求手动升级。

## 5. 迁移到新设备

MySQL 模式请先停写，单独导出并恢复数据库、两个业务卷及 `.env`，修改数据库地址和站点来源后再启动。以下工作台备份流程仅适用于旧的本地存储模式。

先从旧设备保存带口令的工作台备份、IvyeaAgent 数据以及需要保留的启动配置。新设备安装并启动后，通过工作台的备份恢复功能导入业务数据。IvyeaAgent 数据另行恢复到对应的卷。恢复后核对登录、数据和业务页面，再切换入口。详细步骤见[运维手册](OPERATIONS.md)。

## 附录：已有部署补装或更新助手

在原 Compose 项目目录更新安装配置，保留原项目名、数据卷和 `.env`。从旧版项目名迁移时，可在 `.env` 写明原来的 `COMPOSE_PROJECT_NAME`，让 Compose 继续识别原项目的数据卷。

```sh
git pull --ff-only
docker compose pull app || docker compose build app
docker compose pull updater || docker compose build updater
docker compose up -d --no-build updater
docker compose up -d --no-build --wait app
```
