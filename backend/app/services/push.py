from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from app.schemas import PushSubscribeRequest, ReleaseNotice

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
VAPID_PATH = DATA_DIR / "vapid.json"
SUBS_PATH = DATA_DIR / "push_subscriptions.json"
RELEASE_PATH = DATA_DIR / "app_release.json"
VAPID_MAIL = "mailto:vision-ai@localhost"


def _b64url(raw: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def vapid_keys() -> dict[str, str]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if VAPID_PATH.exists():
        return json.loads(VAPID_PATH.read_text())
    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    payload = {"private_pem": pem, "public_key": _b64url(public)}
    VAPID_PATH.write_text(json.dumps(payload, indent=2))
    return payload


def latest_release() -> ReleaseNotice | None:
    if not RELEASE_PATH.exists():
        return None
    try:
        data = json.loads(RELEASE_PATH.read_text())
        return ReleaseNotice.model_validate(data)
    except (OSError, json.JSONDecodeError, ValueError):
        return None


def save_release(notice: ReleaseNotice) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RELEASE_PATH.write_text(json.dumps(notice.model_dump(), indent=2))


def _load_subs() -> list[dict[str, Any]]:
    if not SUBS_PATH.exists():
        return []
    try:
        data = json.loads(SUBS_PATH.read_text())
    except (OSError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def _save_subs(rows: list[dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SUBS_PATH.write_text(json.dumps(rows, indent=2))


def upsert_subscription(body: PushSubscribeRequest) -> None:
    rows = [row for row in _load_subs() if row.get("endpoint") != body.endpoint]
    rows.append(
        {
            "endpoint": body.endpoint,
            "keys": {"p256dh": body.keys.p256dh, "auth": body.keys.auth},
        }
    )
    _save_subs(rows)


def drop_subscription(endpoint: str) -> None:
    _save_subs([row for row in _load_subs() if row.get("endpoint") != endpoint])


def broadcast(title: str, body: str, url: str = "/") -> tuple[ReleaseNotice, int, int]:
    notice = ReleaseNotice(id=str(uuid.uuid4()), title=title.strip(), body=body.strip(), url=url or "/")
    save_release(notice)
    payload = json.dumps(
        {
            "title": notice.title,
            "body": notice.body,
            "url": notice.url,
            "id": notice.id,
        }
    )
    keys = vapid_keys()
    sent = 0
    failed = 0
    kept: list[dict[str, Any]] = []
    try:
        from pywebpush import WebPushException, webpush
    except ImportError as exc:
        raise RuntimeError("Install pywebpush to send notifications.") from exc

    for row in _load_subs():
        try:
            webpush(
                subscription_info=row,
                data=payload,
                vapid_private_key=keys["private_pem"],
                vapid_claims={"sub": VAPID_MAIL},
            )
            sent += 1
            kept.append(row)
        except WebPushException as exc:
            failed += 1
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status not in {404, 410}:
                kept.append(row)
        except Exception:
            failed += 1
            kept.append(row)
    _save_subs(kept)
    return notice, sent, failed
