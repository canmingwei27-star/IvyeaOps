from fastapi import Depends, FastAPI

from app.core.security import require_admin, require_module
from app.agents.router import api_router as agents_api_router
from app.agents.router import ws_router as agents_ws_router
from app.routers import assistant as assistant_router
from app.routers import automation as automation_router
from app.routers import bot_hooks as bot_hooks_router
from app.routers import bots as bots_router
from app.routers import digital as digital_router
from app.routers import ivyea_agent
from app.routers import media as media_router
from app.routers import preview as preview_router
from app.routers import schedules as schedules_router


def register_routes(app: FastAPI) -> None:
    _ADMIN = [Depends(require_admin)]

    app.include_router(agents_api_router, prefix="/api/agents", tags=["agents"], dependencies=[Depends(require_module("agents"))])
    # 连接鉴权由对应路由处理。
    app.include_router(agents_ws_router, prefix="/api/agents", tags=["agents-ws"])
    app.include_router(ivyea_agent.router, prefix="/api/ivyea-agent", tags=["ivyea-agent"], dependencies=[Depends(require_module("agents"))])
    # 桥接接口由原路由校验自身凭据。
    app.include_router(ivyea_agent.bridge_router, prefix="/api/ivyea-agent-bridge", tags=["ivyea-agent-bridge"])
    app.include_router(schedules_router.router, prefix="/api", tags=["schedules"], dependencies=[Depends(require_module("agents"))])
    app.include_router(preview_router.router, prefix="/api/preview", tags=["preview"])
    app.include_router(media_router.router, prefix="/api/media", tags=["media"])
    app.include_router(automation_router.router, prefix="/api/automation", tags=["automation"],
        dependencies=[Depends(require_module("agents"))])
    app.include_router(digital_router.router, prefix="/api/digital", tags=["bots"], dependencies=_ADMIN)
    app.include_router(bots_router.router, prefix="/api/bots", tags=["bots"], dependencies=[Depends(require_module("agents"))])
    # 节点或回调使用独立令牌，由对应路由校验。
    app.include_router(bot_hooks_router.router, prefix="/api/bot-hooks", tags=["bots"])
    app.include_router(assistant_router.router, prefix="/api/assistant", tags=["assistant"])
