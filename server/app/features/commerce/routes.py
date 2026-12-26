from fastapi import Depends, FastAPI

from app.core.security import require_admin, require_module
from app.routers import bi as bi_router
from app.routers import cockpit as cockpit_router
from app.routers import home as home_router
from app.routers import inbox as inbox_router
from app.routers import lingxing as lingxing_router
from app.routers import mail as mail_router
from app.routers import store_insights as store_insights_router


def register_routes(app: FastAPI) -> None:
    _ADMIN = [Depends(require_admin)]

    app.include_router(lingxing_router.router, prefix="/api/lingxing", tags=["lingxing"], dependencies=_ADMIN)
    app.include_router(cockpit_router.router, prefix="/api/cockpit", tags=["cockpit"], dependencies=_ADMIN)
    app.include_router(store_insights_router.router, prefix="/api/store", tags=["store"])
    app.include_router(inbox_router.router, prefix="/api/inbox", tags=["inbox"])
    app.include_router(mail_router.router, prefix="/api/mail", tags=["mail"], dependencies=[Depends(require_module("mail"))])
    app.include_router(bi_router.router, prefix="/api/bi", tags=["bi"])
    app.include_router(home_router.router, prefix="/api/home", tags=["home"])
