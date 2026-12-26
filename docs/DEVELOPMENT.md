# web1 开发手册

接手时先读 [AGENTS.md](../AGENTS.md)，再按下表定位模块。一个页面的改动，从该页面、对应 API 和定向测试查起。跨模块改动再检查相关调用方。

| 改动范围 | 从哪里开始 | 关联说明 |
| --- | --- | --- |
| 工作台、侧栏和布局 | `client/src/features/workbench/`、`client/src/layouts/MainLayout.tsx`、`client/src/lib/navRegistry.ts` | [模块目录](FEATURE-MODULES.md) |
| 登录、权限、系统配置 | `client/src/features/system/`、`server/app/features/system/`、`server/app/core/security.py` | [配置](CONFIG.md) |
| 店铺、广告、经营分析 | `server/app/features/commerce/`、`server/app/services/commerce/`、`server/app/services/bi/` | [广告规则](AD-RULES.md) |
| 领星、赛狐和共享取数 | `server/app/services/lingxing_mcp.py`、`server/app/services/data_gateway/`、`client/src/pages/workbench/settings/CustomDataSources.tsx` | [ERP MCP](ERP-MCP.md) · [数据网关](DATA-GATEWAY.md) |
| 市场、选品和报告 | `server/app/features/research/`、`server/app/services/selection/`、`server/app/services/insight/` | [模块目录](FEATURE-MODULES.md) |
| Listing 和图片 | `client/src/pages/workbench/listing/`、`server/app/features/listing/`、`server/app/services/listing/` | [使用手册](USAGE.md) |
| 任务台、Bot 和自动化 | `client/src/features/agents/`、`server/app/features/agents/`、`server/app/services/bots/` | [数字员工](DIGITAL-EMPLOYEES.md) |
| 技能、知识库、MCP | `server/app/features/capabilities/`、`server/app/services/capabilities/` | [配置](CONFIG.md) |
| 数据存储与备份 | `server/app/core/backup.py`、各模块存储文件 | [运维](OPERATIONS.md) · [MySQL 迁移准备](MYSQL-MIGRATION.md) |
| 飞牛部署、网页更新 | `docker-compose.yml`、`deploy/docker/updater/`、`server/app/features/system/updates.py`、`.github/workflows/release.yml` | [飞牛部署](INSTALL.md) |

## 修改和验证

- 保留现有页面地址、接口、权限和存储行为。新增或移动模块时，同步修改此索引和 [模块目录](FEATURE-MODULES.md)。
- 先跑定向测试。前端运行 `npm run typecheck`，交付页面改动前运行 `npm run build`。后端从 `server/` 运行相应 pytest 文件。更新助手的测试是 `node --test deploy/docker/updater/updater.test.mjs`。
- 用测试账号和虚构数据验证界面、登录、写入和错误状态。真实 ERP 写操作仍走审批。
- 用户可见的变更同步更新 [README](../README.md) 和相应模块文档，发版说明写入 [CHANGELOG](../CHANGELOG.md)。本地启动和完整验证命令见 [贡献指南](../CONTRIBUTING.md)。
