from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import hmac

from services.config import config
from services.user_service import user_service

router = APIRouter(prefix="/admin/users", tags=["admin", "users"])
security = HTTPBearer()

def verify_admin(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    admin_key = config.auth_key
    if not token or not admin_key or not hmac.compare_digest(token, admin_key):
        raise HTTPException(status_code=401, detail="Unauthorized")
    return token

class UpdatePasswordRequest(BaseModel):
    new_password: str

class CreateUserRequest(BaseModel):
    username: str
    password: str
    account_tier: str = "free"
    image_daily_quota: int = 0
    image_daily_unlimited: bool = True
    image_monthly_quota: int = 0
    image_monthly_unlimited: bool = True
    image_total_quota: int = 0
    image_total_unlimited: bool = False
    chat_daily_quota: int = 0
    chat_daily_unlimited: bool = True
    chat_monthly_quota: int = 0
    chat_monthly_unlimited: bool = True
    chat_total_quota: int = 0
    chat_total_unlimited: bool = True

@router.get("")
def list_users(token: str = Depends(verify_admin)):
    return {"ok": True, "data": user_service.list_users_with_quotas()}

@router.post("")
def create_user(req: CreateUserRequest, token: str = Depends(verify_admin)):
    try:
        from services.auth_service import auth_service
        from services.user_service import _hash_password

        clean_username = str(req.username or "").strip().lower()
        if not clean_username or len(clean_username) < 3:
            raise ValueError("用户名至少需要3个字符")
        if not req.password or len(req.password) < 6:
            raise ValueError("密码至少需要6个字符")

        created_key_id = ""
        created_user_id = ""
        new_key_info, raw_key = auth_service.create_key(
            role="user",
            name=f"auto_{clean_username}",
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
        created_key_id = str(new_key_info.get("id") or "")

        p_hash, p_salt = _hash_password(req.password)
        user_item = user_service._normalize_item({
            "username": clean_username,
            "password_hash": p_hash,
            "password_salt": p_salt,
            "bound_key_id": new_key_info.get("id"),
            "bound_raw_key": raw_key,
        })

        try:
            with user_service._lock:
                user_service._reload_locked()
                for item in user_service._items:
                    if item.get("username") == clean_username:
                        raise ValueError("该用户名已被注册")
                user_service._items.append(user_item)
                created_user_id = str(user_item.get("id") or "")
                user_service._save()
        except Exception:
            if created_user_id:
                user_service._items = [item for item in user_service._items if str(item.get("id") or "") != created_user_id]
            if created_key_id:
                try:
                    auth_service.delete_key(created_key_id)
                except Exception:
                    pass
            raise

        return {"ok": True, "data": {"id": user_item["id"], "username": user_item["username"], "bound_raw_key": raw_key}}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{user_id}")
def delete_user(user_id: str, token: str = Depends(verify_admin)):
    success = user_service.delete_user(user_id)
    if not success:
        raise HTTPException(status_code=404, detail="User not found")
    return {"ok": True}

@router.put("/{user_id}/password")
def update_password(user_id: str, req: UpdatePasswordRequest, token: str = Depends(verify_admin)):
    try:
        success = user_service.update_password(user_id, req.new_password)
        if not success:
            raise HTTPException(status_code=404, detail="User not found")
        return {"ok": True}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{user_id}/quotas")
def update_quotas(user_id: str, updates: dict, token: str = Depends(verify_admin)):
    # updates can contain quota modifications.
    # Note: we receive dict because the schema is flexible (similar to updateUserKey)
    try:
        updated_user = user_service.update_quotas(user_id, updates)
        if not updated_user:
            raise HTTPException(status_code=404, detail="User not found")
        return {"ok": True, "data": updated_user}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
