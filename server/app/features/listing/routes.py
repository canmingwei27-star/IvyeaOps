from fastapi import Depends, FastAPI

from app.core.security import require_module
from app.routers import image_translate as image_translate_router
from app.routers import listing as listing_router


def register_routes(app: FastAPI) -> None:
    app.include_router(listing_router.publishing.media, prefix="/api", tags=["listing-media"])
    app.include_router(listing_router.router, prefix="/api/listing", tags=["listing"], dependencies=[Depends(require_module("listing"))])
    app.include_router(image_translate_router.router, prefix="/api/image-translate", tags=["image-translate"], dependencies=[Depends(require_module("image-translate"))])
