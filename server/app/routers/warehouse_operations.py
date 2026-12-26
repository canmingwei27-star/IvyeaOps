"""卖家精灵词表查询。"""

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, StrictBool

from app.services.data_gateway import member, sprite_terms


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/data-sources/operations", dependencies=[Depends(private)])


class Terms(BaseModel):
    model_config = ConfigDict(extra="forbid")
    site: str
    query: str
    reverse: StrictBool
    refresh: StrictBool = False


@router.post("/terms")
async def terms(body: Terms):
    return await sprite_terms.get(
        member.permission(member.SPRITE), body.query, body.site, reverse=body.reverse, force=body.refresh
    )
