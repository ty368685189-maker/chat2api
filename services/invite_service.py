from __future__ import annotations

import secrets
import string
from datetime import datetime, timezone
from threading import Lock

from services.config import config
from services.storage.base import StorageBackend


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _generate_code(length: int = 12) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


class InviteService:
    def __init__(self, storage: StorageBackend):
        self.storage = storage
        self._lock = Lock()
        self._items = self._load()

    def _load(self) -> list[dict[str, object]]:
        try:
            items = self.storage.load_invite_codes()
        except Exception:
            return []
        if not isinstance(items, list):
            return []
        return [self._normalize_item(item) for item in items if isinstance(item, dict)]

    def _save(self) -> None:
        self.storage.save_invite_codes(self._items)

    def _reload_locked(self) -> None:
        self._items = self._load()

    @staticmethod
    def _coerce_int(value: object, default: int = 0) -> int:
        try:
            return max(0, int(value))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _coerce_bool(value: object, default: bool = False) -> bool:
        if value is None:
            return default
        return bool(value)

    def _normalize_item(self, raw: dict[str, object]) -> dict[str, object]:
        return {
            "id": str(raw.get("id") or secrets.token_hex(8)),
            "code": str(raw.get("code") or "").strip(),
            "created_at": str(raw.get("created_at") or _now_iso()),
            "max_uses": max(1, self._coerce_int(raw.get("max_uses"), 1)),
            "used_count": self._coerce_int(raw.get("used_count"), 0),
            
            # 基础额度配置
            "account_tier": str(raw.get("account_tier") or "free"),
            "image_daily_quota": self._coerce_int(raw.get("image_daily_quota"), 0),
            "image_daily_unlimited": self._coerce_bool(raw.get("image_daily_unlimited"), False),
            "image_monthly_quota": self._coerce_int(raw.get("image_monthly_quota"), 0),
            "image_monthly_unlimited": self._coerce_bool(raw.get("image_monthly_unlimited"), False),
            "image_total_quota": self._coerce_int(raw.get("image_total_quota"), 0),
            "image_total_unlimited": self._coerce_bool(raw.get("image_total_unlimited"), False),
            
            "chat_daily_quota": self._coerce_int(raw.get("chat_daily_quota"), 0),
            "chat_daily_unlimited": self._coerce_bool(raw.get("chat_daily_unlimited"), False),
            "chat_monthly_quota": self._coerce_int(raw.get("chat_monthly_quota"), 0),
            "chat_monthly_unlimited": self._coerce_bool(raw.get("chat_monthly_unlimited"), False),
            "chat_total_quota": self._coerce_int(raw.get("chat_total_quota"), 0),
            "chat_total_unlimited": self._coerce_bool(raw.get("chat_total_unlimited"), False),
        }

    def list_invites(self) -> list[dict[str, object]]:
        with self._lock:
            self._reload_locked()
            return [dict(item) for item in self._items]

    def create_invites(
        self,
        count: int = 1,
        max_uses: int = 1,
        account_tier: str = "free",
        image_daily_quota: int = 0,
        image_daily_unlimited: bool = False,
        image_monthly_quota: int = 0,
        image_monthly_unlimited: bool = False,
        image_total_quota: int = 0,
        image_total_unlimited: bool = False,
        chat_daily_quota: int = 0,
        chat_daily_unlimited: bool = False,
        chat_monthly_quota: int = 0,
        chat_monthly_unlimited: bool = False,
        chat_total_quota: int = 0,
        chat_total_unlimited: bool = False,
    ) -> list[dict[str, object]]:
        with self._lock:
            self._reload_locked()
            original_items = [dict(item) for item in self._items]
            new_items = []
            for _ in range(max(1, count)):
                item = self._normalize_item({
                    "code": f"INV-{_generate_code(8).upper()}",
                    "max_uses": max(1, max_uses),
                    "account_tier": account_tier,
                    "image_daily_quota": image_daily_quota,
                    "image_daily_unlimited": image_daily_unlimited,
                    "image_monthly_quota": image_monthly_quota,
                    "image_monthly_unlimited": image_monthly_unlimited,
                    "image_total_quota": image_total_quota,
                    "image_total_unlimited": image_total_unlimited,
                    "chat_daily_quota": chat_daily_quota,
                    "chat_daily_unlimited": chat_daily_unlimited,
                    "chat_monthly_quota": chat_monthly_quota,
                    "chat_monthly_unlimited": chat_monthly_unlimited,
                    "chat_total_quota": chat_total_quota,
                    "chat_total_unlimited": chat_total_unlimited,
                })
                new_items.append(item)
            self._items.extend(new_items)
            try:
                self._save()
            except Exception:
                self._items = original_items
                raise
            return new_items

    def delete_invite(self, code_id: str) -> bool:
        with self._lock:
            self._reload_locked()
            original_items = [dict(item) for item in self._items]
            before = len(self._items)
            self._items = [item for item in self._items if item.get("id") != code_id and item.get("code") != code_id]
            if len(self._items) == before:
                return False
            try:
                self._save()
            except Exception:
                self._items = original_items
                raise
            return True

    def validate_and_use_code(self, code: str) -> dict[str, object]:
        """验证邀请码并标记使用（原子操作），返回邀请码包含的额度配置。如果无效则抛出 ValueError"""
        clean_code = str(code or "").strip()
        if not clean_code:
            raise ValueError("邀请码不能为空")

        with self._lock:
            self._reload_locked()
            for index, item in enumerate(self._items):
                if item.get("code") == clean_code:
                    max_uses = max(1, self._coerce_int(item.get("max_uses"), 1))
                    used_count = self._coerce_int(item.get("used_count"), 0)
                    if used_count >= max_uses:
                        raise ValueError("该邀请码使用次数已达上限")
                    
                    next_item = dict(item)
                    next_item["used_count"] = used_count + 1
                    self._items[index] = next_item
                    try:
                        self._save()
                    except Exception:
                        self._items[index] = item
                        raise
                    return next_item
            
            raise ValueError("邀请码不存在或已被使用完")

    def release_code(self, code: str) -> bool:
        """回滚一次邀请码占用。

        这是 validate_and_use_code 的逆操作，给后续创建用户 / 密钥失败时的补偿逻辑用。
        返回 True 表示确实回滚了一次使用次数；False 表示没找到对应邀请码或没有可回滚的次数。
        """
        clean_code = str(code or "").strip()
        if not clean_code:
            return False

        with self._lock:
            self._reload_locked()
            for index, item in enumerate(self._items):
                if item.get("code") != clean_code:
                    continue
                used_count = self._coerce_int(item.get("used_count"), 0)
                if used_count <= 0:
                    return False
                next_item = dict(item)
                next_item["used_count"] = used_count - 1
                self._items[index] = next_item
                try:
                    self._save()
                except Exception:
                    self._items[index] = item
                    raise
                return True
        return False


invite_service = InviteService(config.get_storage_backend())
