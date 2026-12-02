"""M06 opt-in, developer-only HTTP adapter for the read-only M05 lab.

Do not deploy this route in production. X-Demo-User is NOT authentication.
"""
from __future__ import annotations

import os
from fastapi import APIRouter, Depends, Header, HTTPException, Request

from apps.api.recovery_bridge import RecoveryBridgeUnavailable, inspect_local_recovery

router = APIRouter(include_in_schema=False)


def get_inspector():
    return inspect_local_recovery


def is_enabled() -> bool:
    return os.environ.get("NEURALFORGE_M06_LOCAL_LAB") == "1"


@router.get("/internal/lab/recovery", include_in_schema=False)
def inspect_recovery(
    request: Request,
    x_demo_user: str | None = Header(default=None),
    inspector=Depends(get_inspector),
):
    # Fail closed: explicit feature switch and trusted loopback peer required.
    if not is_enabled():
        raise HTTPException(status_code=404, detail="Not found")
    peer = request.client.host if request.client else None
    if peer not in ("127.0.0.1", "::1"):
        raise HTTPException(status_code=403, detail="Local connection required")
    # Development identity check only; insufficient for production exposure.
    if x_demo_user != "demo-user":
        raise HTTPException(status_code=403, detail="Lab user not permitted")
    try:
        return inspector()
    except (RecoveryBridgeUnavailable, ValueError, RuntimeError):
        raise HTTPException(status_code=503, detail="Isolated inspection unavailable") from None
