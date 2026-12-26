from fastapi import Depends, FastAPI

from app.core.security import require_module
from app.routers import brain
from app.routers import mcp_server as mcp_server_router
from app.routers import mcp_tokens as mcp_tokens_router
from app.routers import skill
from app.routers import skill_market as skill_market_router
from app.routers import skill_tools as skill_tools_router


def register_routes(app: FastAPI) -> None:
    app.include_router(skill.router, prefix="/api/skill", tags=["skill"], dependencies=[Depends(require_module("skill-hub"))])
    app.include_router(skill_market_router.router, prefix="/api/skill-market", tags=["skill-market"], dependencies=[Depends(require_module("skill-hub"))])
    # 连接鉴权由对应路由处理。
    app.include_router(mcp_server_router.router, prefix="/api/mcp", tags=["mcp"])
    app.include_router(mcp_tokens_router.router, prefix="/api/mcp-admin", tags=["mcp"])
    app.include_router(brain.router, prefix="/api/brain", tags=["brain"], dependencies=[Depends(require_module("brain"))])
    app.include_router(skill_tools_router.router, prefix="/api/skill-tools", tags=["skill-tools"], dependencies=[Depends(require_module("tools"))])
