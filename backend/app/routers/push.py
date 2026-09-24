from fastapi import APIRouter, HTTPException, Request, status

from app.config import settings
from app.schemas import (
    PushBroadcastRequest,
    PushBroadcastResponse,
    PushPublicKeyResponse,
    PushSubscribeRequest,
)
from app.services import push as push_service

router = APIRouter(prefix="/v1/push", tags=["push"])


def _can_broadcast(request: Request) -> None:
    token = (settings.push_token or "").strip()
    header = request.headers.get("x-push-token") or ""
    auth = request.headers.get("authorization") or ""
    bearer = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    if token and (header == token or bearer == token):
        return
    host = request.client.host if request.client else ""
    if host in {"127.0.0.1", "::1"}:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Broadcast not allowed.")


@router.get("/public-key", response_model=PushPublicKeyResponse)
def public_key() -> PushPublicKeyResponse:
    return PushPublicKeyResponse(
        public_key=push_service.vapid_keys()["public_key"],
        latest=push_service.latest_release(),
    )


@router.post("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
def subscribe(body: PushSubscribeRequest) -> None:
    push_service.upsert_subscription(body)


@router.post("/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(body: PushSubscribeRequest) -> None:
    push_service.drop_subscription(body.endpoint)


@router.post("/broadcast", response_model=PushBroadcastResponse)
def broadcast(body: PushBroadcastRequest, request: Request) -> PushBroadcastResponse:
    _can_broadcast(request)
    if not body.title.strip() or not body.body.strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Title and body required.")
    try:
        notice, sent, failed = push_service.broadcast(body.title, body.body, body.url)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return PushBroadcastResponse(sent=sent, failed=failed, notice=notice)
