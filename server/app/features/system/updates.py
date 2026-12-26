"""Administrator bridge to the separate fnOS updater."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Literal, Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StrictBool

router = APIRouter()
_request_lock = Lock()
_busy = {"downloading", "backing_up", "restarting", "health_check", "rolling_back", "recovering"}


class UpdateRequest(BaseModel):
    action: Literal["check", "install", "configure", "stop"]
    auto_enabled: Optional[StrictBool] = None


def _directory() -> Path:
    return Path(os.environ.get("IVYEA_OPS_UPDATE_STATE_DIR", "/updates"))


def _status(directory: Path) -> dict:
    try:
        state = json.loads((directory / "status.json").read_text(encoding="utf-8"))
        heartbeat = datetime.fromisoformat(state["heartbeatAt"].replace("Z", "+00:00"))
        connected = 0 <= (datetime.now(timezone.utc) - heartbeat).total_seconds() < 30
    except (KeyError, TypeError, AttributeError, OSError, ValueError):
        return {"configured": False, "message": "未连接更新助手", "phase": "not_installed"}
    return {**state, "configured": connected}


@router.get("")
def status() -> dict:
    return _status(_directory())


@router.post("", status_code=202)
def queue_update(body: UpdateRequest) -> dict:
    if body.action == "configure" and body.auto_enabled is None:
        raise HTTPException(422, detail="需要明确指定是否开启自动更新")
    directory = _directory()
    with _request_lock:
        state = _status(directory)
        if not state["configured"]:
            raise HTTPException(503, detail="更新助手未连接")
        if body.action != "stop" and (state.get("activeRequestId") or state.get("phase") in _busy
                                      or any(directory.glob("request-*.json"))):
            raise HTTPException(409, detail="更新助手正在处理请求")
        request_id = str(uuid4())
        target = directory / f"request-{int(time.time() * 1000)}-{request_id}.json"
        temporary = target.with_suffix(".tmp")
        record = {"id": request_id, "action": body.action}
        if body.action == "configure":
            record["autoEnabled"] = body.auto_enabled
        try:
            temporary.write_text(json.dumps(record), encoding="utf-8")
            temporary.replace(target)
        except OSError as exc:
            raise HTTPException(503, detail="无法向更新助手提交请求") from exc
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
    return {"accepted": True, "id": request_id}
