import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException


ROOT_DIR = Path(__file__).resolve().parents[1]
ROOT_CONFIG_FILE = ROOT_DIR / "config.json"


class ConfigLoadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._created_root_config = False
        if not ROOT_CONFIG_FILE.exists():
            ROOT_CONFIG_FILE.write_text(json.dumps({"auth-key": "test-auth"}), encoding="utf-8")
            cls._created_root_config = True

        from services import config as config_module

        cls.config_module = config_module

    @classmethod
    def tearDownClass(cls) -> None:
        if cls._created_root_config and ROOT_CONFIG_FILE.exists():
            ROOT_CONFIG_FILE.unlink()

    def test_load_settings_ignores_directory_config_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base_dir = Path(tmp_dir)
            data_dir = base_dir / "data"
            config_dir = base_dir / "config.json"
            os_auth_key = "env-auth"

            config_dir.mkdir()

            module = self.config_module
            old_base_dir = module.BASE_DIR
            old_data_dir = module.DATA_DIR
            old_config_file = module.CONFIG_FILE
            old_env_auth_key = module.os.environ.get("CHATGPT2API_AUTH_KEY")
            try:
                module.BASE_DIR = base_dir
                module.DATA_DIR = data_dir
                module.CONFIG_FILE = config_dir
                module.os.environ["CHATGPT2API_AUTH_KEY"] = os_auth_key

                settings = module._load_settings()

                self.assertEqual(settings.auth_key, os_auth_key)
                self.assertEqual(settings.refresh_account_interval_minute, 5)
            finally:
                module.BASE_DIR = old_base_dir
                module.DATA_DIR = old_data_dir
                module.CONFIG_FILE = old_config_file
                if old_env_auth_key is None:
                    module.os.environ.pop("CHATGPT2API_AUTH_KEY", None)
                else:
                    module.os.environ["CHATGPT2API_AUTH_KEY"] = old_env_auth_key

    def test_proxy_settings_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base_dir = Path(tmp_dir)
            data_dir = base_dir / "data"
            config_file = base_dir / "config.json"
            config_file.write_text(json.dumps({"auth-key": "test-auth"}), encoding="utf-8")

            module = self.config_module
            old_base_dir = module.BASE_DIR
            old_data_dir = module.DATA_DIR
            old_config_file = module.CONFIG_FILE
            old_env_auth_key = module.os.environ.get("CHATGPT2API_AUTH_KEY")
            try:
                module.BASE_DIR = base_dir
                module.DATA_DIR = data_dir
                module.CONFIG_FILE = config_file
                module.os.environ["CHATGPT2API_AUTH_KEY"] = "env-auth"

                store = module.ConfigStore(config_file)
                self.assertEqual(store.get_proxy_state(), {"enabled": False, "url": ""})

                self.assertEqual(
                    store.set_proxy_settings("http://127.0.0.1:7890"),
                    {"enabled": True, "url": "http://127.0.0.1:7890"},
                )

                reloaded = module.ConfigStore(config_file)
                self.assertEqual(
                    reloaded.get_proxy_state(),
                    {"enabled": True, "url": "http://127.0.0.1:7890"},
                )
            finally:
                module.BASE_DIR = old_base_dir
                module.DATA_DIR = old_data_dir
                module.CONFIG_FILE = old_config_file
                if old_env_auth_key is None:
                    module.os.environ.pop("CHATGPT2API_AUTH_KEY", None)
                else:
                    module.os.environ["CHATGPT2API_AUTH_KEY"] = old_env_auth_key

    def test_proxy_url_validation_rules(self) -> None:
        from services.proxy_service import _is_valid_proxy_url

        self.assertTrue(_is_valid_proxy_url("http://127.0.0.1:7890"))
        self.assertTrue(_is_valid_proxy_url("socks4://127.0.0.1:1080"))
        self.assertFalse(_is_valid_proxy_url("ftp://127.0.0.1:1080"))
        self.assertFalse(_is_valid_proxy_url("http://"))

    def test_config_update_rejects_invalid_proxy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base_dir = Path(tmp_dir)
            data_dir = base_dir / "data"
            config_file = base_dir / "config.json"
            config_file.write_text(json.dumps({"auth-key": "test-auth"}), encoding="utf-8")

            module = self.config_module
            old_base_dir = module.BASE_DIR
            old_data_dir = module.DATA_DIR
            old_config_file = module.CONFIG_FILE
            old_env_auth_key = module.os.environ.get("CHATGPT2API_AUTH_KEY")
            try:
                module.BASE_DIR = base_dir
                module.DATA_DIR = data_dir
                module.CONFIG_FILE = config_file
                module.os.environ["CHATGPT2API_AUTH_KEY"] = "env-auth"

                store = module.ConfigStore(config_file)
                with self.assertRaises(ValueError):
                    store.update({"proxy": "http://"})
            finally:
                module.BASE_DIR = old_base_dir
                module.DATA_DIR = old_data_dir
                module.CONFIG_FILE = old_config_file
                if old_env_auth_key is None:
                    module.os.environ.pop("CHATGPT2API_AUTH_KEY", None)
                else:
                    module.os.environ["CHATGPT2API_AUTH_KEY"] = old_env_auth_key

    def test_invite_registration_rolls_back_state_on_user_save_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base_dir = Path(tmp_dir)
            data_dir = base_dir / "data"
            config_file = base_dir / "config.json"
            config_file.write_text(json.dumps({"auth-key": "test-auth"}), encoding="utf-8")

            module = self.config_module
            old_base_dir = module.BASE_DIR
            old_data_dir = module.DATA_DIR
            old_config_file = module.CONFIG_FILE
            old_env_auth_key = module.os.environ.get("CHATGPT2API_AUTH_KEY")
            old_storage_backend = module.config._storage_backend
            try:
                module.BASE_DIR = base_dir
                module.DATA_DIR = data_dir
                module.CONFIG_FILE = config_file
                module.os.environ["CHATGPT2API_AUTH_KEY"] = "env-auth"
                module.config._storage_backend = None

                from services.storage.json_storage import JSONStorageBackend
                from services.user_service import UserService
                from services.invite_service import InviteService
                from services.auth_service import AuthService
                import services.user_service as user_service_module
                import services.invite_service as invite_service_module
                import services.auth_service as auth_service_module

                storage = JSONStorageBackend(data_dir / "accounts.json", data_dir / "auth_keys.json")
                auth_service = AuthService(storage)
                invite_service = InviteService(storage)
                user_service = UserService(storage)

                with patch.object(user_service_module, "auth_service", auth_service), patch.object(
                    user_service_module, "invite_service", invite_service
                ), patch.object(user_service_module, "user_service", user_service), patch.object(
                    auth_service_module, "auth_service", auth_service
                ):
                    original_save = user_service._save

                    def fail_once() -> None:
                        user_service._save = original_save
                        raise RuntimeError("boom")

                    with patch.object(user_service, "_save", side_effect=fail_once):
                        invite = invite_service.create_invites(count=1, max_uses=1)[0]
                        with self.assertRaises(RuntimeError):
                            user_service.register("alice", "secret123", invite["code"])

                        refreshed = invite_service.list_invites()[0]
                        self.assertEqual(refreshed["used_count"], 0)
                        self.assertEqual(user_service.list_users(), [])
                        self.assertEqual(auth_service.list_keys(role="user"), [])
            finally:
                module.config._storage_backend = old_storage_backend
                module.BASE_DIR = old_base_dir
                module.DATA_DIR = old_data_dir
                module.CONFIG_FILE = old_config_file
                if old_env_auth_key is None:
                    module.os.environ.pop("CHATGPT2API_AUTH_KEY", None)
                else:
                    module.os.environ["CHATGPT2API_AUTH_KEY"] = old_env_auth_key

    def test_admin_user_create_rolls_back_key_and_user_on_save_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base_dir = Path(tmp_dir)
            data_dir = base_dir / "data"
            config_file = base_dir / "config.json"
            config_file.write_text(json.dumps({"auth-key": "test-auth"}), encoding="utf-8")

            module = self.config_module
            old_base_dir = module.BASE_DIR
            old_data_dir = module.DATA_DIR
            old_config_file = module.CONFIG_FILE
            old_env_auth_key = module.os.environ.get("CHATGPT2API_AUTH_KEY")
            old_storage_backend = module.config._storage_backend
            try:
                module.BASE_DIR = base_dir
                module.DATA_DIR = data_dir
                module.CONFIG_FILE = config_file
                module.os.environ["CHATGPT2API_AUTH_KEY"] = "env-auth"
                module.config._storage_backend = None

                from services.storage.json_storage import JSONStorageBackend
                from services.user_service import UserService
                from services.auth_service import AuthService
                import services.user_service as user_service_module
                import services.auth_service as auth_service_module
                import api.user_admin_api as api_module

                storage = JSONStorageBackend(data_dir / "accounts.json", data_dir / "auth_keys.json")
                auth_service = AuthService(storage)
                user_service = UserService(storage)

                key_item, _ = auth_service.create_key(role="user", name="Alice")
                original_user = user_service._normalize_item({
                    "username": "alice",
                    "password_hash": "hash",
                    "password_salt": "salt",
                    "bound_key_id": key_item["id"],
                    "bound_raw_key": "raw-key",
                })
                user_service._items.append(
                    original_user
                )
                user_service._save()

                with patch.object(auth_service_module, "auth_service", auth_service), patch.object(
                    user_service_module, "user_service", user_service
                ), patch.object(api_module, "user_service", user_service):
                    with patch.object(user_service, "_save", side_effect=RuntimeError("boom")):
                        with self.assertRaises(HTTPException) as exc:
                            api_module.create_user(
                                api_module.CreateUserRequest(username="bob", password="secret123"),
                                token=module.config.auth_key,
                            )

                self.assertEqual(exc.exception.status_code, 500)
                keys = auth_service.list_keys(role="user")
                self.assertEqual(len(keys), 1)
                self.assertEqual(keys[0]["id"], key_item["id"])
                self.assertEqual(user_service.list_users(), [{
                    "id": original_user["id"],
                    "username": "alice",
                    "bound_key_id": key_item["id"],
                    "created_at": original_user["created_at"],
                }])
            finally:
                module.config._storage_backend = old_storage_backend
                module.BASE_DIR = old_base_dir
                module.DATA_DIR = old_data_dir
                module.CONFIG_FILE = old_config_file
                if old_env_auth_key is None:
                    module.os.environ.pop("CHATGPT2API_AUTH_KEY", None)
                else:
                    module.os.environ["CHATGPT2API_AUTH_KEY"] = old_env_auth_key

    def test_admin_user_create_normalizes_username_case(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base_dir = Path(tmp_dir)
            data_dir = base_dir / "data"
            config_file = base_dir / "config.json"
            config_file.write_text(json.dumps({"auth-key": "test-auth"}), encoding="utf-8")

            module = self.config_module
            old_base_dir = module.BASE_DIR
            old_data_dir = module.DATA_DIR
            old_config_file = module.CONFIG_FILE
            old_env_auth_key = module.os.environ.get("CHATGPT2API_AUTH_KEY")
            old_storage_backend = module.config._storage_backend
            try:
                module.BASE_DIR = base_dir
                module.DATA_DIR = data_dir
                module.CONFIG_FILE = config_file
                module.os.environ["CHATGPT2API_AUTH_KEY"] = "env-auth"
                module.config._storage_backend = None

                from services.storage.json_storage import JSONStorageBackend
                from services.user_service import UserService
                from services.auth_service import AuthService
                import services.user_service as user_service_module
                import services.auth_service as auth_service_module
                import api.user_admin_api as api_module

                storage = JSONStorageBackend(data_dir / "accounts.json", data_dir / "auth_keys.json")
                auth_service = AuthService(storage)
                user_service = UserService(storage)

                with patch.object(auth_service_module, "auth_service", auth_service), patch.object(
                    user_service_module, "user_service", user_service
                ), patch.object(api_module, "user_service", user_service):
                    api_module.create_user(
                        api_module.CreateUserRequest(username="Alice", password="secret123"),
                        token=module.config.auth_key,
                    )

                users = user_service.list_users()
                self.assertEqual(users[0]["username"], "alice")
                self.assertEqual(auth_service.list_keys(role="user")[0]["name"], "auto_alice")
            finally:
                module.config._storage_backend = old_storage_backend
                module.BASE_DIR = old_base_dir
                module.DATA_DIR = old_data_dir
                module.CONFIG_FILE = old_config_file
                if old_env_auth_key is None:
                    module.os.environ.pop("CHATGPT2API_AUTH_KEY", None)
                else:
                    module.os.environ["CHATGPT2API_AUTH_KEY"] = old_env_auth_key


if __name__ == "__main__":
    unittest.main()
