from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import hmac

from services.config import config
from services.invite_service import invite_service

router = APIRouter(prefix="/admin/invites", tags=["admin", "invites"])
security = HTTPBearer()

def verify_admin(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    admin_key = config.auth_key
    if not token or not admin_key or not hmac.compare_digest(token, admin_key):
        raise HTTPException(status_code=401, detail="Unauthorized")
    return token

class CreateInviteRequest(BaseModel):
    count: int = 1
    max_uses: int = 1
    account_tier: str = "free"
    image_daily_quota: int = 0
    image_daily_unlimited: bool = False
    image_monthly_quota: int = 0
    image_monthly_unlimited: bool = False
    image_total_quota: int = 0
    image_total_unlimited: bool = False
    chat_daily_quota: int = 0
    chat_daily_unlimited: bool = False
    chat_monthly_quota: int = 0
    chat_monthly_unlimited: bool = False
    chat_total_quota: int = 0
    chat_total_unlimited: bool = False

@router.get("")
def list_invites(token: str = Depends(verify_admin)):
    return {"ok": True, "data": invite_service.list_invites()}

@router.post("")
def create_invites(req: CreateInviteRequest, token: str = Depends(verify_admin)):
    try:
        new_items = invite_service.create_invites(
            count=req.count,
            max_uses=req.max_uses,
            account_tier=req.account_tier,
            image_daily_quota=req.image_daily_quota,
            image_daily_unlimited=req.image_daily_unlimited,
            image_monthly_quota=req.image_monthly_quota,
            image_monthly_unlimited=req.image_monthly_unlimited,
            image_total_quota=req.image_total_quota,
            image_total_unlimited=req.image_total_unlimited,
            chat_daily_quota=req.chat_daily_quota,
            chat_daily_unlimited=req.chat_daily_unlimited,
            chat_monthly_quota=req.chat_monthly_quota,
            chat_monthly_unlimited=req.chat_monthly_unlimited,
            chat_total_quota=req.chat_total_quota,
            chat_total_unlimited=req.chat_total_unlimited,
        )
        return {"ok": True, "data": new_items}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.delete("/{code_id}")
def delete_invite(code_id: str, token: str = Depends(verify_admin)):
    success = invite_service.delete_invite(code_id)
    if not success:
        raise HTTPException(status_code=404, detail="Invite code not found")
    return {"ok": True}
