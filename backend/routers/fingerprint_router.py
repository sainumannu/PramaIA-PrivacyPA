"""
GET /api/system/fingerprint: il fingerprint della macchina, che il Portal raccoglie per
chiedere le licenze (FINGERPRINT_API_SPEC.md del Portal). Si calcola in machine_id.py.

Lo chiama solo il Portal, con un token di servizio a vita breve (sub "portal",
token_type "service"): un token utente non basta, il fingerprint descrive la macchina.
Risponde anche senza licenza valida: serve proprio a ottenerla.
"""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException

from backend.auth.portal_token_verifier import PortalTokenError, verify_portal_token
from backend.services import machine_id

router = APIRouter(prefix="/api/system", tags=["system"])


def verify_portal_service_token(authorization: Optional[str] = Header(default=None)) -> None:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    try:
        payload = verify_portal_token(authorization.removeprefix("Bearer "), required_claims=("sub", "exp"))
    except PortalTokenError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if payload.get("sub") != "portal" or payload.get("token_type") != "service":
        raise HTTPException(status_code=403, detail="Token not authorized for this operation")


@router.get("/fingerprint")
async def get_fingerprint(_: None = Depends(verify_portal_service_token)):
    """Fingerprint of the machine this app runs on, for license requests. Portal service token only."""
    return {
        "fingerprint": machine_id.machine_fingerprint(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "info": machine_id.fingerprint_info(),
    }
