# 飞牛部署排障

在项目目录运行 `docker compose ps` 和 `docker compose logs --tail=100 app`，先查看容器健康状态和最近错误。

| 现象 | 检查 |
| --- | --- |
| 无法启动构建 | 确认飞牛已开启 Docker、当前用户能运行 `docker info`，且 NAS 能访问源代码、镜像和依赖源。 |
| 端口占用 | 在根目录 `.env` 改 `PORT`，并同步修改 `IVYEA_OPS_ALLOWED_ORIGINS`。 |
| 访问不到网页 | 核对 NAS 地址、端口映射和网络访问规则。新部署默认端口为 `3081`。 |
| 登录或保存返回 403 | 检查 `IVYEA_OPS_ALLOWED_ORIGINS` 是否与浏览器实际访问的协议、主机和端口一致。 |
| 更新后数据看不到 | 核对 Compose 项目名和卷挂载，确认仍使用原 `ivyea-ops-data` 与 `ivyea-agent-data`。 |
| AI 功能报错 | 在系统配置核对模型连接、服务商密钥和额度。 |

改动启动配置后执行 `docker compose up -d --wait`。安装及更新步骤见[飞牛部署手册](INSTALL.md)。
