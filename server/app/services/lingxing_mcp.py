"""Apply operator-verified MCP tool bindings to LingXing business operations."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from urllib.parse import urlsplit

from jsonschema import ValidationError, validate
from jsonschema.exceptions import SchemaError

from app.core import hub_settings
from app.services import store_accounts
from app.services.lingxing_operations import WRITE_ROUTES
from app.services.lingxing_operations import classify_route as classify_route

logger = logging.getLogger(__name__)


class LingXingMcpError(RuntimeError):
    pass


def checked_url(url: str) -> str:
    parsed = urlsplit(url)
    if (parsed.scheme not in {"https", "http"} or parsed.netloc != "openmcp.lingxing.com"
            or not parsed.path.startswith("/mcp-servers/") or parsed.query or parsed.fragment):
        raise LingXingMcpError("请填写领星官方 MCP 地址（openmcp.lingxing.com）")
    return parsed._replace(scheme="https").geturl()


def is_configured() -> bool:
    return bool(store_accounts.active())


def is_writable(operation: str) -> bool:
    return operation in WRITE_ROUTES


def connection_hint(error: str) -> str:
    return "请在系统配置检查 MCP 密钥、账号权限和对应的工具映射。"


# Entries are associated with a credential revision so changing a key clears the status.
_states = {}
_catalogs = {}
_SELLERS = "/erp/sc/data/seller/lists"
_SELLERS_TOOL = "get_my_sids"


def _state(account):
    previous = _states.get(account.id)
    if previous and previous[0] == (account.host, account.mcp_key):
        return previous[1]
    return {"ok": None, "error": "", "hint": "", "checked_at": 0}


def _mark(account, error=""):
    previous = _state(account)
    _states[account.id] = ((account.host, account.mcp_key), {
        "ok": not error, "error": error, "checked_at": time.time(),
        "hint": connection_hint(error) if error else "",
    })
    if error and previous["ok"] is not False:
        _notify_failure(account, error)
    elif not error:
        try:
            _notification_path(account).unlink(missing_ok=True)
        except OSError:
            logger.debug("清理领星 MCP 通知状态失败", exc_info=True)


def _notification_path(account):
    from app.core.config import settings

    return settings.data_dir / f"lingxing_mcp_notification.{account.id}.txt"


def _notify_failure(account, error):
    from app.services import notify

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    fingerprint = hashlib.sha256(error.encode("utf-8")).hexdigest()
    path = _notification_path(account)
    try:
        if path.is_file() and path.read_text(encoding="utf-8") == fingerprint:
            return
        path.write_text(fingerprint, encoding="utf-8")
    except OSError:
        logger.debug("保存领星 MCP 通知状态失败", exc_info=True)
    loop.create_task(notify.send("connection.failed", f"领星 MCP 连接失败（{account.name}）",
                                 connection_hint(error), level="error"))


def connection_state(acct=None):
    if acct is not None:
        return dict(_state(acct))
    accounts = store_accounts.active()
    states = [{"id": account.id, "name": account.name, **_state(account)} for account in accounts]
    bad = next((state for state in states if state["ok"] is False), None)
    if bad and len(states) > 1:
        return {**bad, "error": f"{bad['name']}：{bad['error']}", "accounts": states}
    return dict(bad or max(states, key=lambda state: state["checked_at"], default=_state(store_accounts.primary())))


async def verify(acct=None, *, caller="probe"):
    from app.services import lingxing_service

    account = acct or next(iter(store_accounts.active()), store_accounts.primary())
    if not account.configured:
        raise LingXingMcpError("未配置领星 MCP 密钥")
    try:
        result = await lingxing_service.probe(caller=caller, acct=account)
    except lingxing_service.LingXingError as exc:
        _mark(account, str(exc))
        raise LingXingMcpError(str(exc)) from exc
    _mark(account)
    return {"ok": True, **result}


async def check_connection(acct=None):
    for account in [acct] if acct is not None else store_accounts.active():
        state = _state(account)
        retry_after = 300 if "429" in state.get("error", "") else 120
        if account.configured and time.time() - state["checked_at"] > retry_after:
            try:
                await verify(account)
            except LingXingMcpError:
                # The failed probe updates the status returned below.
                continue
    return connection_state(acct)


def _binding(operation):
    try:
        bindings = json.loads(hub_settings.get("lingxing_mcp_tools") or "{}")
        spec = bindings.get(operation) if isinstance(bindings, dict) else None
    except (TypeError, ValueError) as exc:
        raise LingXingMcpError("领星 MCP 工具映射必须是 JSON 对象") from exc
    if spec is None and operation == _SELLERS:
        return None
    if not isinstance(spec, dict) or not isinstance(spec.get("tool"), str) or not spec["tool"]:
        raise LingXingMcpError(f"领星 MCP 尚未绑定操作 {operation}")
    return spec


def _unwrap(result, kind, *, dispatcher=False):
    if isinstance(result, dict) and result.get("isError"):
        content = result.get("content") or []
        if any("429" in str(item.get("text", "")) for item in content if isinstance(item, dict)):
            raise LingXingMcpError("领星 MCP 认证请求过于频繁，已暂停重试，请稍后再试")
    if not isinstance(result, dict) or result.get("isError"):
        raise LingXingMcpError("领星 MCP 工具返回错误或结果无效")
    value = result.get("structuredContent")
    if value is None:
        content = result.get("content")
        bodies = [item.get("text") for item in content if isinstance(item, dict)
                  and item.get("type") == "text"] if isinstance(content, list) else []
        if len(bodies) != 1:
            raise LingXingMcpError("领星 MCP 工具未返回唯一的结构化结果")
        try:
            value = json.loads(bodies[0])
        except (TypeError, ValueError) as exc:
            raise LingXingMcpError("领星 MCP 工具结果不是 JSON") from exc
    if isinstance(value, dict) and ("code" in value or "success" in value):
        code = str(value.get("code"))
        success = value.get("success")
        valid_code = code in {"0", "200"} or (dispatcher and code == "1" and success is True)
        if success is False or ("code" in value and not valid_code):
            raise LingXingMcpError("领星 MCP 返回业务失败状态")
        if kind == "write" and value.get("success") is not True and "code" not in value:
            raise LingXingMcpError("领星 MCP 未确认写入结果，请核对领星后台")
        return value
    if kind == "write":
        raise LingXingMcpError("领星 MCP 未确认写入结果，请核对领星后台")
    if isinstance(value, (dict, list)):
        return {"code": 0, "data": value}
    raise LingXingMcpError("领星 MCP 查询结果不是列表或对象")


async def _seller_list(session, tools, args):
    names = {tool.get("name") for tool in tools}
    if not {"search", "action"}.issubset(names):
        raise LingXingMcpError(f"领星 MCP 尚未绑定操作 {_SELLERS}")
    if args:
        raise LingXingMcpError("领星 MCP 店铺列表不接受筛选参数")
    description = _unwrap(await session.call_tool("search", {"toolId": _SELLERS_TOOL}),
                          "read", dispatcher=True).get("data")
    if not isinstance(description, dict) or description.get("toolId") != _SELLERS_TOOL or description.get("toolType") != "read":
        raise LingXingMcpError("领星 MCP 未开放只读店铺列表")
    schema = description.get("inputSchema")
    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise LingXingMcpError("领星 MCP 店铺列表缺少有效的参数契约")
    try:
        validate({}, schema)
    except (ValidationError, SchemaError) as exc:
        raise LingXingMcpError("领星 MCP 店铺列表参数契约已变更") from exc
    payload = _unwrap(await session.call_tool("action", {"toolId": _SELLERS_TOOL, "params": {}}),
                      "read", dispatcher=True).get("data")
    if not isinstance(payload, dict) or str(payload.get("code")) != "1":
        raise LingXingMcpError("领星 MCP 店铺列表返回业务失败状态")
    rows = payload.get("list")
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or isinstance(row.get("id"), bool)
        or not str(row.get("id")).isdigit() for row in rows
    ):
        raise LingXingMcpError("领星 MCP 店铺列表缺少有效的店铺编号")
    return {"code": 0, "data": [{**row, "sid": int(row["id"])} for row in rows]}


async def call(operation, params, *, acct, kind):
    from app.services import lingxing_service as gw

    state = _state(acct)
    if "429" in state.get("error", "") and time.time() - state["checked_at"] < 300:
        raise LingXingMcpError("领星 MCP 认证请求过于频繁，已暂停重试，请稍后再试")

    binding = _binding(operation)
    mapping = binding.get("arguments", {}) if binding else {}
    if (not isinstance(mapping, dict)
            or any(not isinstance(key, str) or not key for key in mapping.values())):
        raise LingXingMcpError("领星 MCP 参数映射必须为字段名到字段名的对象")
    arguments = {mapping.get(key, key): value for key, value in params.items()}
    if len(arguments) != len(params):
        raise LingXingMcpError("领星 MCP 参数映射存在重复目标字段")
    try:
        async with gw._McpSession(acct=acct) as session:
            revision = (acct.host, acct.mcp_key)
            catalog = _catalogs.get(acct.id)
            if catalog and catalog[0] == revision and catalog[1] > time.monotonic():
                tools = catalog[2]
            else:
                tools = await session.list_tools()
                _catalogs[acct.id] = (revision, time.monotonic() + 120, tools)
            if binding is None:
                if kind != "read":
                    raise LingXingMcpError("领星 MCP 店铺列表仅允许读取")
                result = await _seller_list(session, tools, arguments)
            else:
                tool = next((t for t in tools if t.get("name") == binding["tool"]), None)
                if tool is None:
                    raise LingXingMcpError(f"领星 MCP 未开放 {binding['tool']}")
                annotations = tool.get("annotations")
                read_only = annotations.get("readOnlyHint") if isinstance(annotations, dict) else None
                tool_kind = gw.classify_tool(binding["tool"])
                if kind == "read" and not (tool_kind != "write" and (
                    read_only is True or (read_only is not False and tool_kind == "read")
                )):
                    raise LingXingMcpError("绑定的领星 MCP 工具无法确认是只读操作")
                if kind == "write" and (read_only is True or tool_kind != "write"):
                    raise LingXingMcpError("绑定的领星 MCP 工具无法确认是写操作")
                schema = tool.get("inputSchema")
                if not isinstance(schema, dict) or schema.get("type") != "object":
                    raise LingXingMcpError("领星 MCP 工具缺少有效的参数契约")
                try:
                    validate(arguments, schema)
                except (ValidationError, SchemaError) as exc:
                    raise LingXingMcpError("领星 MCP 工具参数与当前绑定不匹配") from exc
                result = _unwrap(await session.call_tool(binding["tool"], arguments), kind)
    except LingXingMcpError as exc:
        if "过于频繁" in str(exc):
            _mark(acct, "429 认证请求过于频繁")
        raise
    except gw.LingXingError as exc:
        _mark(acct, str(exc))
        raise LingXingMcpError(str(exc)) from exc
    _mark(acct)
    return result
