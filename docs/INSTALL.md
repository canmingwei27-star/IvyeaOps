# 飞牛 fnOS Docker 部署

IvyeaOps 使用 Docker Compose 部署。镜像在 NAS 上构建，访问端口默认是 `3081`。

## 首次安装

在飞牛启用 Docker。通过 SSH 打开用于存放项目的共享目录，把下面的 `nas.local` 换成浏览器实际访问的 NAS 主机名或 IP。

```sh
curl -fsSL https://raw.githubusercontent.com/canmingwei27-star/IvyeaOps/main/scripts/install-fnos.sh | sh -s -- http://nas.local:3081
```

脚本会生成管理员密码和稳定的会话密钥。记下终端中的初始密码，以 `admin` 登录。首次构建需要 NAS 可访问镜像源、依赖源和 GitHub。

在飞牛 Web 界面操作时，从仓库导入 `docker-compose.yml`，在同目录创建 `.env`。填写 `PORT=3081`、`ADMIN_PASSWORD`、随机的 `IVYEA_OPS_SECRET`，以及和浏览器地址一致的 `IVYEA_OPS_ALLOWED_ORIGINS`。

## 更新

进入原项目目录，保留原项目名和 `.env`，然后执行：

```sh
git pull --ff-only
docker compose up -d --build --wait
docker compose ps
```

已有部署使用 `.env` 中的 `PORT`。原先依赖 `8080` 默认值的部署，如需保留地址，先在 `.env` 写入 `PORT=8080`。更换浏览器地址时，一并更新 `IVYEA_OPS_ALLOWED_ORIGINS`。

## 数据与迁移

- `ivyea-ops-data` 保存工作台数据库、凭据配置和上传文件。
- `ivyea-agent-data` 保存 IvyeaAgent 的知识库、模型和本地配置。
- 备份两份卷以及根目录的 `.env`。保留 `.env` 的访问权限，卷中的隐藏文件也需要备份。
- 从旧环境迁移时，先用工作台的带口令备份功能保存业务数据，再在飞牛部署中恢复。若原环境使用 IvyeaAgent 知识库，另备份其数据目录并迁入对应卷。见[运维手册](OPERATIONS.md)。

核对容器状态和日志可运行 `docker compose ps` 及 `docker compose logs --tail=100 app`。
