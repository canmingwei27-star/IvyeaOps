"""Read/write policy for internal LingXing operation identifiers."""

import re

_WRITE_VERBS = frozenset({
    "put", "post", "create", "add", "update", "modify", "edit", "save", "set",
    "delete", "del", "remove", "archive", "cancel", "confirm", "submit",
    "approve", "reject", "operate", "adjust", "enable", "disable", "bind",
    "unbind", "push", "sync", "import", "upload", "batch",
})

# 整段就是这些词的（不是词头），一样算写。``/fba/operate/xxx`` 这类把动词放在
# 中间的路由靠这条兜住。
_WRITE_SEGMENTS = frozenset({
    "put", "create", "add", "update", "modify", "edit", "save", "delete",
    "remove", "archive", "cancel", "operate", "adjust", "import", "upload",
})

#: 明确登记的写路由 —— ops 只会调这几条写接口（与 ``lingxing_operate.OP_TYPES``
#: 对应，测试里钉住两者一致）。登记表优先于任何启发式。
WRITE_ROUTES = frozenset({
    "/basicOpen/adReport/manage/putSpCampaign",
    "/basicOpen/adReport/manage/putSpKeyword",
    "/basicOpen/adReport/manage/putSpTarget",
    "/basicOpen/adReport/manage/putSpAdGroup",
    "/basicOpen/adReport/spTarget/addKeywords",
    "/basicOpen/adReport/spTarget/addNegativeKeywords",
    "/basicOpen/adReport/spTarget/archiveNegatives",
})

_LEADING_LOWER = re.compile(r"^[a-z]+")


def _norm(route: str) -> str:
    return "/" + (route or "").strip().strip("/")


def classify_route(route: str) -> str:
    r = (route or "").strip()
    if not r:
        return "unknown"
    if _norm(r) in WRITE_ROUTES:
        return "write"
    segments = [s for s in r.split("/") if s]
    if not segments:
        return "unknown"
    if any(s.lower() in _WRITE_SEGMENTS for s in segments):
        return "write"
    head = _LEADING_LOWER.match(segments[-1])
    if head and head.group(0) in _WRITE_VERBS:
        return "write"
    return "read"
