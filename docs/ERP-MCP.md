# ERP MCP 接入

## 领星

在领星 ERP 启用 MCP，复制当前账号的密钥。在 IvyeaOps 「系统配置 → 领星」填写地址和密钥。默认端点是 `https://openmcp.lingxing.com/mcp-servers/lingxing-mcp`，密钥通过 `X-Mcp-Key` 发送。保存后可检查连接。更多账号分别配置各自的 MCP 密钥。

在「高级设置 → 领星 MCP 工具映射」读取工具目录。门店、广告、库存等页面按业务操作调用已绑定的工具。在配置 JSON 中，用业务操作标识作为键，填入目录里的工具名。参数同名时可省略字段映射。下面的工具名仅示意结构。

```json
{
  "/erp/sc/data/seller/lists": {
    "tool": "<目录中的店铺列表工具>"
  },
  "/erp/sc/routing/fba/fbaStock/fbaList": {
    "tool": "<目录中的库存工具>",
    "arguments": { "sid": "<工具的店铺参数>" }
  }
}
```

工具输入必须满足目录声明的 JSON Schema，查询返回需要能被业务页面解析。未绑定或未开放的操作会报告缺失。修改广告等写入还需要原有开关与审批，并且工具返回必须明确确认成功。迁移时保留已有报表和工单，旧凭据无法转换成 MCP 密钥。

[领星官方 MCP 帮助](https://www.lingxing.com/help/article/mcp)

## 赛狐

在 web1 打开「系统配置 → 数据源与缓存 → 连接 → 自定义数据源 · 赛狐 MCP」，点「添加数据源」并选择「赛狐 ERP」。预设使用 Streamable HTTP、`https://api-mcp.sellfox.com/mcp` 和 `X-MCP-Key`。在赛狐 ERP 的「AI → MCP」复制密钥，在表单填写后保存和探测。需要在具体业务页面使用时，根据工具目录配置该页面对应的数据能力。

[赛狐官方 MCP 帮助](https://www.sellfox.com/help/features/sellfoxMCP)

领星官方 MCP 的店铺列表自动通过只读工具 `get_my_sids` 获取。手动保存的店铺列表映射仍可优先使用。其他业务操作继续按各自的工具映射配置。
