from __future__ import annotations

import hashlib
import os
import secrets
from datetime import datetime, timezone
from threading import Lock

from services.auth_service import auth_service
from services.config import config
from services.invite_service import invite_service
from services.storage.base import StorageBackend


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    if not salt:
        salt = secrets.token_hex(16)
    # 使用 pbkdf2_hmac 提供基础密码保护
    hash_bytes = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        100000
    )
    return hash_bytes.hex(), salt


def _verify_password(password: str, hash_hex: str, salt: str) -> bool:
    new_hash_hex, _ = _hash_password(password, salt)
    return secrets.compare_digest(new_hash_hex, hash_hex)


class UserService:
    def __init__(self, storage: StorageBackend):
        self.storage = storage
        self._lock = Lock()
        self._items = self._load()

    def _load(self) -> list[dict[str, object]]:
        try:
            items = self.storage.load_users()
        except Exception:
            return []
        if not isinstance(items, list):
            return []
        return [self._normalize_item(item) for item in items if isinstance(item, dict)]

    def _save(self) -> None:
        self.storage.save_users(self._items)

    def _reload_locked(self) -> None:
        self._items = self._load()

    def _normalize_item(self, raw: dict[str, object]) -> dict[str, object]:
        return {
            "id": str(raw.get("id") or secrets.token_hex(8)),
            "username": str(raw.get("username") or "").strip().lower(),
            "password_hash": str(raw.get("password_hash") or ""),
            "password_salt": str(raw.get("password_salt") or ""),
            "bound_key_id": str(raw.get("bound_key_id") or ""),
            "bound_raw_key": str(raw.get("bound_raw_key") or ""),
            "created_at": str(raw.get("created_at") or _now_iso()),
        }

    def register(self, username: str, password: str, invite_code: str) -> dict[str, object]:
        clean_username = str(username or "").strip().lower()
        if not clean_username or len(clean_username) < 3:
            raise ValueError("用户名至少需要3个字符")
        if not password or len(password) < 6:
            raise ValueError("密码至少需要6个字符")

        with self._lock:
            self._reload_locked()

            # 检查用户名是否已存在
            for item in self._items:
                if item.get("username") == clean_username:
                    raise ValueError("该用户名已被注册")

            # 验证并消耗邀请码（此处会抛出异常如果无效）
            invite_config = invite_service.validate_and_use_code(invite_code)
            created_key_id = ""
            created_user_id = ""
            try:
                # 根据邀请码配置，生成底层的 API Key
                new_key_info, raw_key = auth_service.create_key(
                    role="user",
                    name=f"auto_{clean_username}",
                    account_tier=str(invite_config.get("account_tier", "free")),
                    image_daily_quota=int(invite_config.get("image_daily_quota", 0)),
                    image_daily_unlimited=bool(invite_config.get("image_daily_unlimited", False)),
                    image_monthly_quota=int(invite_config.get("image_monthly_quota", 0)),
                    image_monthly_unlimited=bool(invite_config.get("image_monthly_unlimited", False)),
                    image_total_quota=int(invite_config.get("image_total_quota", 0)),
                    image_total_unlimited=bool(invite_config.get("image_total_unlimited", False)),
                    chat_daily_quota=int(invite_config.get("chat_daily_quota", 0)),
                    chat_daily_unlimited=bool(invite_config.get("chat_daily_unlimited", False)),
                    chat_monthly_quota=int(invite_config.get("chat_monthly_quota", 0)),
                    chat_monthly_unlimited=bool(invite_config.get("chat_monthly_unlimited", False)),
                    chat_total_quota=int(invite_config.get("chat_total_quota", 0)),
                    chat_total_unlimited=bool(invite_config.get("chat_total_unlimited", False)),
                )
                created_key_id = str(new_key_info.get("id") or "")

                # 创建用户
                p_hash, p_salt = _hash_password(password)
                user_item = self._normalize_item({
                    "username": clean_username,
                    "password_hash": p_hash,
                    "password_salt": p_salt,
                    "bound_key_id": new_key_info.get("id"),
                    "bound_raw_key": raw_key,
                })

                self._items.append(user_item)
                created_user_id = str(user_item.get("id") or "")
                self._save()

                return {
                    "id": user_item["id"],
                    "username": user_item["username"],
                    "bound_raw_key": user_item["bound_raw_key"],
                    "created_at": user_item["created_at"],
                }
            except Exception:
                if created_user_id:
                    self._items = [item for item in self._items if str(item.get("id") or "") != created_user_id]
                if created_key_id:
                    try:
                        auth_service.delete_key(created_key_id)
                    except Exception:
                        pass
                try:
                    invite_service.release_code(invite_code)
                except Exception:
                    pass
                raise

    def login(self, username: str, password: str) -> dict[str, object]:
        clean_username = str(username or "").strip().lower()
        if not clean_username or not password:
            raise ValueError("用户名或密码不能为空")

        # 特殊处理超级管理员登录
        if clean_username == "admin" and password == config.auth_key:
            return {
                "id": "admin",
                "username": "admin",
                "bound_raw_key": config.auth_key,
            }

        with self._lock:
            self._reload_locked()
            for item in self._items:
                if item.get("username") == clean_username:
                    # 验证密码
                    if _verify_password(password, str(item["password_hash"]), str(item["password_salt"])):
                        return {
                            "id": item["id"],
                            "username": item["username"],
                            "bound_raw_key": item["bound_raw_key"],
                        }
                    else:
                        raise ValueError("密码错误")
            
            raise ValueError("用户不存在")

    def list_users(self) -> list[dict[str, object]]:
        with self._lock:
            self._reload_locked()
            return [
                {
                    "id": item["id"],
                    "username": item["username"],
                    "bound_key_id": item["bound_key_id"],
                    "created_at": item["created_at"]
                }
                for item in self._items
            ]

    def list_users_with_quotas(self) -> list[dict[str, object]]:
        with self._lock:
            self._reload_locked()
            result = []
            for item in self._items:
                user_info = {
                    "id": item["id"],
                    "username": item["username"],
                    "bound_key_id": item["bound_key_id"],
                    "created_at": item["created_at"],
                }
                key_info = auth_service.get_by_id(str(item.get("bound_key_id") or ""))
                if key_info:
                    for k, v in key_info.items():
                        if k not in ["id", "name", "role", "key_hash", "key"]:
                            user_info[k] = v
                result.append(user_info)
            return result

    def delete_user(self, user_id: str) -> bool:
        normalized_id = str(user_id or "").strip()
        if not normalized_id:
            return False
        with self._lock:
            self._reload_locked()
            for index, item in enumerate(self._items):
                if item.get("id") == normalized_id:
                    bound_key_id = item.get("bound_key_id")
                    bound_key_record = None
                    if bound_key_id:
                        bound_key_record = auth_service.get_raw_by_id(str(bound_key_id))
                    if bound_key_id:
                        auth_service.delete_key(str(bound_key_id))
                    self._items.pop(index)
                    try:
                        self._save()
                    except Exception:
                        self._reload_locked()
                        if bound_key_record:
                            try:
                                auth_service.restore_key_record(bound_key_record)
                            except Exception:
                                pass
                        raise
                    return True
        return False

    def update_password(self, user_id: str, new_password: str) -> bool:
        normalized_id = str(user_id or "").strip()
        if not normalized_id or not new_password or len(new_password) < 6:
            raise ValueError("密码至少需要6个字符")
        with self._lock:
            self._reload_locked()
            for index, item in enumerate(self._items):
                if item.get("id") == normalized_id:
                    original_item = dict(item)
                    p_hash, p_salt = _hash_password(new_password)
                    next_item = dict(item)
                    next_item["password_hash"] = p_hash
                    next_item["password_salt"] = p_salt
                    self._items[index] = next_item
                    try:
                        self._save()
                    except Exception:
                        self._items[index] = original_item
                        raise
                    return True
        return False

    def update_quotas(self, user_id: str, updates: dict[str, object]) -> dict[str, object] | None:
        normalized_id = str(user_id or "").strip()
        if not normalized_id:
            return None
        with self._lock:
            self._reload_locked()
            for item in self._items:
                if item.get("id") == normalized_id:
                    bound_key_id = str(item.get("bound_key_id") or "")
                    if bound_key_id:
                        updated_key = auth_service.update_key(bound_key_id, updates)
                        if updated_key:
                            user_info = {
                                "id": item["id"],
                                "username": item["username"],
                                "bound_key_id": item["bound_key_id"],
                                "created_at": item["created_at"],
                            }
                            for k, v in updated_key.items():
                                if k not in ["id", "name", "role", "key_hash", "key"]:
                                    user_info[k] = v
                            return user_info
            return None


user_service = UserService(config.get_storage_backend())
