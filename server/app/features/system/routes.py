from fastapi import Depends, FastAPI

from app.core.security import require_admin, require_module
from app.features.system import updates
from app.routers import auth
from app.routers import autofix as autofix_router
from app.routers import connections as connections_router
from app.routers import data_sources as data_sources_router
from app.routers import desk as desk_router
from app.routers import git as git_router
from app.routers import global_agent as global_agent_router
from app.routers import health
from app.routers import help as help_router
from app.routers import hub_settings as hub_settings_router
from app.routers import notify as notify_router
from app.routers import monitor
from app.routers import projects as projects_router
from app.routers import setup as setup_router
from app.routers import terminal


def register_routes(app: FastAPI) -> None:
    _ADMIN = [Depends(require_admin)]

    app.include_router(health.router, prefix="/api", tags=["health"])
    app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
    app.include_router(notify_router.router, prefix="/api/notify", tags=["notify"])
    app.include_router(monitor.router, prefix="/api/monitor", tags=["monitor"], dependencies=[Depends(require_module("servmon"))])
    app.include_router(terminal.router, prefix="/api/terminal", tags=["terminal"], dependencies=[Depends(require_module("terminal"))])
    app.include_router(hub_settings_router.router, prefix="/api", tags=["settings"], dependencies=_ADMIN)
    app.include_router(global_agent_router.router, prefix="/api", tags=["settings"], dependencies=_ADMIN)
    app.include_router(data_sources_router.router, prefix="/api", tags=["data-sources"], dependencies=_ADMIN)
    app.include_router(desk_router.router, prefix="/api", tags=["desk"], dependencies=_ADMIN)
    # 节点或回调使用独立令牌，由对应路由校验。
    app.include_router(desk_router.node_router, prefix="/api/desk-node", tags=["desk"])
    app.include_router(projects_router.router, prefix="/api", tags=["projects"], dependencies=_ADMIN)
    app.include_router(git_router.router, prefix="/api", tags=["git"], dependencies=_ADMIN)
    app.include_router(setup_router.router, prefix="/api", tags=["setup"], dependencies=_ADMIN)
    app.include_router(updates.router, prefix="/api/system-updates", tags=["system-updates"], dependencies=_ADMIN)
    app.include_router(autofix_router.router, prefix="/api", tags=["autofix"], dependencies=_ADMIN)
    app.include_router(connections_router.router, prefix="/api", tags=["connections"])
    app.include_router(help_router.router, prefix="/api", tags=["help"])
