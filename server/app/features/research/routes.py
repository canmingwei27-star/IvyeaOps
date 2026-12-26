from fastapi import Depends, FastAPI

from app.core.security import require_module
from app.routers import ad_audit
from app.routers import amazon
from app.routers import asin as asin_router
from app.routers import deep_analysis as deep_analysis_router
from app.routers import insight as insight_router
from app.routers import market as market_router
from app.routers import playbook as playbook_router
from app.routers import selection as selection_router


def register_routes(app: FastAPI) -> None:
    app.include_router(amazon.router, prefix="/api/amazon", tags=["amazon"], dependencies=[Depends(require_module("tools"))])
    app.include_router(ad_audit.router, prefix="/api/ad-audit", tags=["ad-audit"], dependencies=[Depends(require_module("tools"))])
    app.include_router(deep_analysis_router.router, prefix="/api/deep-analysis", tags=["deep-analysis"], dependencies=[Depends(require_module("tools"))])
    app.include_router(selection_router.router, prefix="/api/selection", tags=["selection"], dependencies=[Depends(require_module("tools"))])
    app.include_router(asin_router.router, prefix="/api/asin", tags=["asin"])
    app.include_router(market_router.router, prefix="/api/market", tags=["market"])
    app.include_router(playbook_router.router, prefix="/api/playbook", tags=["playbook"])
    app.include_router(insight_router.router, prefix="/api/insight", tags=["insight"])
