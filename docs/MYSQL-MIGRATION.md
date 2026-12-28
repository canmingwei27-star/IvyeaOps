# web1 使用现有 MySQL 8.4 实例

## 新设备或空库切换

在已有实例上由管理员执行以下 SQL。先替换密码，可将 % 限制为应用所在网段。仅授权 web1 库，应用启动和首次访问模块时会建表。

```sql
CREATE DATABASE web1 CHARACTER SET utf8mb4;
CREATE USER 'web1app'@'%' IDENTIFIED BY '替换为数据库专用密码';
GRANT ALL PRIVILEGES ON web1.* TO 'web1app'@'%';
```

在项目 .env 中添加以下配置，并保留管理员密码、密钥和站点地址。

```dotenv
WEB1_MYSQL_CORE=1
DB_HOST=替换为容器可访问的数据库地址
DB_PORT=3306
DB_NAME=web1
DB_USER=web1app
DB_PASSWORD=替换为数据库专用密码
```

执行 `docker compose up -d --force-recreate app updater`。既有项目如需空白重建，应先停写并换用全新业务卷，避免旧配置初始化到空库。此开关不导入旧 SQLite 表。关闭开关会使用本地存储。

用户权限、设置、作业、MCP 令牌、审计、BI、领星、工单、终端、智能体会话、历史记录、Listing、翻译、定时任务、订单账本、广告、数据网关、邮件、库存、关注列表等模块共用该连接。上传文件和第三方工具的本地文件仍使用卷。

## 验证与备份

检查 3081 端口的 /api/health，登录并保存测试设置，重建 app 后确认设置仍在。用专用账号执行 `SHOW TABLES FROM web1`，核对相应模块写入。空库需要重新配置 MCP。确认业务正常后再清理原项目独占的旧卷。

更新助手的卷备份不包含 MySQL。停写后用 mysqldump 导出 web1，同时保存业务卷和 .env。恢复时使用同一时间点的数据库、文件和密钥。

## 旧数据离线预检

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
