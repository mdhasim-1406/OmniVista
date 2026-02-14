from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, Request

from src.integrations.github.webhooks import parse_push_event, verify_signature

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/github")
async def github_webhook(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None),
) -> dict[str, str]:
    raw = await request.body()
    payload = await request.json()

    secret = getattr(request.app.state.settings, "github_webhook_secret", None)
    if secret and (x_hub_signature_256 is None or not verify_signature(raw, x_hub_signature_256, secret)):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    event = parse_push_event(payload)
    request.app.state.logger.info("github_push_received", ref=event.ref, commit_count=len(event.commits))
    return {"status": "ok"}
