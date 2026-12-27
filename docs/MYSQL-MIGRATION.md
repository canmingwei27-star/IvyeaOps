# MySQL 迁移预检和离线导入

本流程用于盘点 SQLite 数据和验证离线导入。应用的日常读写切换还需要按业务模块落地 MySQL 表结构、查询和备份恢复。仅完成离线导入时，生产服务继续使用原数据。

迁移目标为飞牛上已有的 MySQL 实例。给 IvyeaOps 预备单独的数据库和账号，在独立空库演练。正式接入时使用应用容器能访问的实例地址，保留现有 Compose 项目的端口和卷。

## 与 Amazon-work-web 一致的数据库布局

复用已有 MySQL 8.4 容器。web1 使用独立数据库 `web1` 和专用应用账号。按 Amazon-work-web 的方式通过 `DB_HOST`、`DB_PORT`、`DB_NAME`、`DB_USER`、`DB_PASSWORD` 配置应用容器。两个站点各自管理自己的数据表。

系统设置可在测试环境设置 `WEB1_MYSQL_SETTINGS=1`，使用 `web1_kv` 中的 JSON 文档。首读以原配置初始化，后续设置合并在行锁保护下完成。原数据卷中的密钥文件用于解密已有凭据，迁移时需随备份保留。配置数据库连接后，连接异常会显式报错，避免把更新写到另一份配置。

在独立测试环境使用 `WEB1_MYSQL_CORE=1`，可同时验证系统设置、注册用户和权限、审计、后台作业、MCP 令牌、经营分析仓库、任务台会话、知识库对话和智能体会话。该开关会从 MySQL 读取这些模块的数据，启用前请使用独立数据库。现有 SQLite 表的数据不会被自动导入。

空站切换可以省掉历史数据导入。终端会话、业务工单、领星及其他模块完成 MySQL 改造，并通过空库启动与业务验证后，再切换生产和清理旧数据卷。

## 盘点

从飞牛导出工作台数据卷的备份副本，并将其放在只能由运维访问的目录。对副本执行：

```sh
python scripts/mysql-preflight.py /path/to/data-copy --count-rows > mysql-inventory.json
```

报告列出检测到的 SQLite 库、表结构、索引、视图、触发器及表行数。其它文件只按扩展名汇总大小和数量。SQLite 查询使用只读连接，源数据与密钥不会写入报告。报错时先核对相应文件。IvyeaAgent 数据卷和外部 CLI 数据另行盘点，第三方程序管理的状态库由其各自的存储契约决定。

## 导入核对

1. 使用离线数据副本。在独立 MySQL 数据库中建好各业务的空 InnoDB 表。填写各 SQLite 文件至目标表的映射，覆盖预检中的所有表。导入有关联的表时，父表必须在子表前。
2. 在运行命令的环境中设置 `IVYEA_OPS_MYSQL_HOST`、`IVYEA_OPS_MYSQL_USER`、`IVYEA_OPS_MYSQL_PASSWORD` 和 `IVYEA_OPS_MYSQL_DATABASE`。端口默认 `3306`，可用 `IVYEA_OPS_MYSQL_PORT` 覆盖。使用 TLS 时传入 `IVYEA_OPS_MYSQL_SSL_CA`，客户端会验证证书和主机名。
3. 安装 PyMySQL 后，用下方命令运行一次导入。映射文件只放表名，数据库密钥通过运行环境提供。

```sh
python -m pip install PyMySQL
python scripts/mysql-preflight.py /path/to/data-copy --copy-sqlite sqlite-to-mysql.json
```

映射形状示例，实际使用时必须列全：

```json
{
  "audit.sqlite3": { "audit_log": "audit_log" },
  "users.sqlite3": { "users": "users" }
}
```

脚本要求目标表为空、字段名与源一致，并启用 MySQL 严格模式。只导入行数据。目标索引、约束、视图、触发器、生成列和将来写入所需的字段类型仍须随业务迁移设计。脚本在提交前重读目标表，核对行数和内容摘要。遇到缺表、类型不匹配或数据差异时回滚整次导入。使用专用的空目标库做演练，以免和其他进程的写入混在一起。
