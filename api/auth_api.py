from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.user_service import user_service

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    username: str
    password: str
    invite_code: str


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/register")
def register(req: RegisterRequest):
    try:
        user_info = user_service.register(req.username, req.password, req.invite_code)
        return {"ok": True, "data": user_info}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/login")
def login(req: LoginRequest):
    try:
        user_info = user_service.login(req.username, req.password)
        return {"ok": True, "data": user_info}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
