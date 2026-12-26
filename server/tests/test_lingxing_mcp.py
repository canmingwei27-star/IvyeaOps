import asyncio
import json

import pytest

from app.services import lingxing_mcp as mcp, lingxing_service as gateway, store_accounts


SELLERS = "/erp/sc/data/seller/lists"


@pytest.fixture
def session(monkeypatch):
    calls = []
    tool = {
        "name": "list_test_stores",
        "annotations": {"readOnlyHint": True},
        "inputSchema": {"type": "object", "required": ["storeId"],
                        "properties": {"storeId": {"type": "integer"}}},
    }

    class MockSession:
        def __init__(self, *, acct):
            assert acct.mcp_key == "test-key"

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

        async def list_tools(self):
            return [tool]

        async def call_tool(self, name, arguments):
            calls.append((name, arguments))
            return {"structuredContent": {"code": 0, "data": [{"sid": 1}]}}

    monkeypatch.setattr(gateway, "_McpSession", MockSession)
    monkeypatch.setattr(mcp, "_catalogs", {})
    monkeypatch.setattr(mcp, "_mark", lambda account, error="": None)
    monkeypatch.setattr(mcp.hub_settings, "get", lambda key: json.dumps({
        SELLERS: {"tool": tool["name"], "arguments": {"sid": "storeId"}},
    }))
    return calls, tool


def _account():
    return store_accounts.Account("main", 0, "主账号", "lingxing", store_accounts.DEFAULT_HOST, "test-key")


def test_calls_mapped_tool_with_validated_arguments(session):
    calls, _ = session
    result = asyncio.run(mcp.call(SELLERS, {"sid": 1}, acct=_account(), kind="read"))
    assert result == {"code": 0, "data": [{"sid": 1}]}
    assert calls == [("list_test_stores", {"storeId": 1})]


@pytest.mark.parametrize("operation, arguments", [(SELLERS, {"sid": "not-an-int"}), ("/missing", {})])
def test_missing_or_invalid_binding_does_not_call_remote_tool(session, operation, arguments):
    calls, _ = session
    with pytest.raises(mcp.LingXingMcpError):
        asyncio.run(mcp.call(operation, arguments, acct=_account(), kind="read"))
    assert not calls


def test_write_tool_cannot_be_mapped_as_read(session):
    calls, tool = session
    tool["name"] = "update_test_store"
    with pytest.raises(mcp.LingXingMcpError, match="只读"):
        asyncio.run(mcp.call(SELLERS, {"sid": 1}, acct=_account(), kind="read"))
    assert not calls


def test_result_does_not_fabricate_write_receipt():
    with pytest.raises(mcp.LingXingMcpError, match="未确认"):
        mcp._unwrap({"structuredContent": {"message": "done"}}, "write")


def test_official_endpoint_only():
    assert mcp.checked_url(store_accounts.DEFAULT_HOST) == store_accounts.DEFAULT_HOST
    with pytest.raises(mcp.LingXingMcpError):
        mcp.checked_url("https://openmcp.lingxing.com@example.com/mcp-servers/x")
