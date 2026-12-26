# 功能模块目录

按任务选择入口和定向验证，见 [开发手册](DEVELOPMENT.md)。

应用入口负责登录、全局布局、初始化、请求中间件和静态资源。各功能目录负责挂载自己的路由。

| 功能 | 前端入口 `client/src/features/` | 后端入口 `server/app/features/` |
| --- | --- | --- |
| 工作台 | `workbench/` | |
| 账号、配置与运维 | `system/` | `system/` |
| 店铺、广告与经营分析 | `commerce/` | `commerce/` |
| 市场、选品及报告 | `research/` | `research/` |
| Listing 和图片 | `listing/` | `listing/` |
| 任务、Bot 与自动化 | `agents/` | `agents/` |
| 技能、知识库和 MCP | `capabilities/` | `capabilities/` |
| 本机数据仓 | `warehouse/` | 数据源和连接管理在 `system/` |

前端 `routes.tsx` 使用现有页面组件，后端 `routes.py` 注册现有路由和权限。既有页面、路由与服务实现仍可沿原路径找到。新增模块时优先把专属页面、接口和服务放到对应功能目录，多模块公用代码继续放在公共层。旧地址跳转集中在 `client/src/App.tsx`。

飞牛端口、卷和镜像构建定义在根目录 `docker-compose.yml`，容器入口在 `deploy/docker/`，一键安装脚本在 `scripts/install-fnos.sh`。网页自动更新由 `deploy/docker/updater/` 和系统模块的 `updates.py` 配合实现。
