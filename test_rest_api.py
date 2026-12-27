import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["AUTH_USERNAME"] = "testuser"
os.environ["AUTH_PASSWORD"] = "s3cr3t-pass!"

from fastapi.testclient import TestClient

import app as flask_mod
import main as auth_mod


class TestFlaskArticlesApi(unittest.TestCase):
    def setUp(self) -> None:
        flask_mod.articles.clear()
        self.client = flask_mod.app.test_client()

    def test_articles_crud(self) -> None:
        resp = self.client.get("/articles")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json(), [])

        created = self.client.post("/articles", json={"title": "Hello"})
        self.assertEqual(created.status_code, 201)
        article = created.get_json()
        self.assertEqual(article["id"], 1)
        self.assertEqual(article["title"], "Hello")

        fetched = self.client.get("/articles/1")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.get_json()["title"], "Hello")

        updated = self.client.put("/articles/1", json={"title": "Updated"})
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["title"], "Updated")

        deleted = self.client.delete("/articles/1")
        self.assertEqual(deleted.status_code, 204)

        missing = self.client.get("/articles/1")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.get_json(), {"error": "Article not found"})

    def test_create_requires_title(self) -> None:
        resp = self.client.post("/articles", json={})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json(), {"error": "title is required"})

    def test_rejects_non_string_and_blank_titles(self) -> None:
        for payload in (
            {"title": 123},
            {"title": ["x"]},
            {"title": "   "},
            {"title": ""},
        ):
            with self.subTest(payload=payload):
                resp = self.client.post("/articles", json=payload)
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.get_json(), {"error": "title is required"})

    def test_rejects_non_object_json(self) -> None:
        resp = self.client.post(
            "/articles",
            data='"hello"',
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json(), {"error": "JSON object is required"})

        array_resp = self.client.post("/articles", json=[{"title": "x"}])
        self.assertEqual(array_resp.status_code, 400)
        self.assertEqual(array_resp.get_json(), {"error": "JSON object is required"})

    def test_missing_json_body_is_json_error(self) -> None:
        resp = self.client.post("/articles", data="not-json", content_type="text/plain")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.content_type, "application/json")
        self.assertEqual(resp.get_json(), {"error": "JSON body is required"})

    def test_update_missing_article(self) -> None:
        resp = self.client.put("/articles/99", json={"title": "Nope"})
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json(), {"error": "Article not found"})


class TestFastApiAuth(unittest.TestCase):
    def setUp(self) -> None:
        auth_mod.ACTIVE_TOKENS.clear()
        auth_mod.VALID_USERS.clear()
        auth_mod.VALID_USERS["testuser"] = "s3cr3t-pass!"
        self.client = TestClient(auth_mod.app)

    def test_health_and_login_flow(self) -> None:
        self.assertEqual(auth_mod.health().status, "ok")

        resp = auth_mod.login(
            auth_mod.LoginRequest(username="testuser", password="s3cr3t-pass!")
        )
        self.assertTrue(len(resp.token) >= 32)
        self.assertIn(resp.token, auth_mod.ACTIVE_TOKENS)

        creds = auth_mod.HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=resp.token
        )
        self.assertEqual(auth_mod.get_current_user(creds), "testuser")

        auth_mod.logout(creds)
        self.assertNotIn(resp.token, auth_mod.ACTIVE_TOKENS)

    def test_invalid_credentials_rejected(self) -> None:
        with self.assertRaises(auth_mod.HTTPException) as ctx:
            auth_mod.login(auth_mod.LoginRequest(username="testuser", password="wrong"))
        self.assertEqual(ctx.exception.status_code, 401)

    def test_http_login_me_logout_flow(self) -> None:
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {"status": "ok"})

        login = self.client.post(
            "/login", json={"username": "testuser", "password": "s3cr3t-pass!"}
        )
        self.assertEqual(login.status_code, 200)
        token = login.json()["token"]

        me = self.client.get("/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json(), {"username": "testuser"})

        logout = self.client.post(
            "/logout", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(logout.status_code, 204)

        expired = self.client.get("/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(expired.status_code, 401)

    def test_unicode_password_does_not_crash(self) -> None:
        auth_mod.VALID_USERS["testuser"] = "pässword"
        rejected = self.client.post(
            "/login", json={"username": "testuser", "password": "password"}
        )
        self.assertEqual(rejected.status_code, 401)

        accepted = self.client.post(
            "/login", json={"username": "testuser", "password": "pässword"}
        )
        self.assertEqual(accepted.status_code, 200)
        self.assertIn("token", accepted.json())

    def test_expired_token_rejected(self) -> None:
        login = self.client.post(
            "/login", json={"username": "testuser", "password": "s3cr3t-pass!"}
        )
        token = login.json()["token"]
        username, _ = auth_mod.ACTIVE_TOKENS[token]
        auth_mod.ACTIVE_TOKENS[token] = (username, time.time() - 1)

        me = self.client.get("/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(me.status_code, 401)
        self.assertEqual(me.json()["detail"], "Invalid or expired token")

    def test_unknown_user_rejected(self) -> None:
        resp = self.client.post(
            "/login", json={"username": "nobody", "password": "s3cr3t-pass!"}
        )
        self.assertEqual(resp.status_code, 401)


class TestCredentialLoading(unittest.TestCase):
    def _assert_password_required(self) -> None:
        with self.assertRaises(RuntimeError) as ctx:
            auth_mod._load_valid_users()
        self.assertIn("AUTH_PASSWORD must be set", str(ctx.exception))

    def test_missing_password_fails_startup(self) -> None:
        env = {
            "AUTH_USERNAME": "admin",
            "ALLOW_DEFAULT_DEV_CREDENTIALS": "false",
        }
        with patch.dict(os.environ, env, clear=False):
            os.environ.pop("AUTH_PASSWORD", None)
            self._assert_password_required()

    def test_empty_password_fails_startup(self) -> None:
        env = {
            "AUTH_USERNAME": "admin",
            "AUTH_PASSWORD": "",
            "ALLOW_DEFAULT_DEV_CREDENTIALS": "false",
        }
        with patch.dict(os.environ, env, clear=False):
            self._assert_password_required()

    def test_default_dev_credentials_opt_in(self) -> None:
        env = {
            "AUTH_USERNAME": "localadmin",
            "ALLOW_DEFAULT_DEV_CREDENTIALS": "true",
        }
        with patch.dict(os.environ, env, clear=False):
            os.environ.pop("AUTH_PASSWORD", None)
            users = auth_mod._load_valid_users()
        self.assertEqual(users, {"localadmin": "password"})

    def test_explicit_password_is_used(self) -> None:
        env = {
            "AUTH_USERNAME": "admin",
            "AUTH_PASSWORD": "from-env",
            "ALLOW_DEFAULT_DEV_CREDENTIALS": "false",
        }
        with patch.dict(os.environ, env, clear=False):
            users = auth_mod._load_valid_users()
        self.assertEqual(users, {"admin": "from-env"})


class TestRunAllLoader(unittest.TestCase):
    def test_resolve_coroutines_dir_from_env(self) -> None:
        import run_all

        with TemporaryDirectory() as tmp:
            app_path = Path(tmp) / "app.py"
            app_path.write_text("demo = object()\n", encoding="utf-8")
            with patch.dict(os.environ, {"COROUTINES_APP_DIR": tmp}):
                resolved = run_all.resolve_coroutines_dir()
            self.assertEqual(resolved, Path(tmp))

    def test_load_module_adds_sibling_directory_to_sys_path(self) -> None:
        import sys

        import run_all

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "client.py").write_text("VALUE = 7\n", encoding="utf-8")
            (root / "app.py").write_text(
                "from client import VALUE\ndemo = VALUE\n", encoding="utf-8"
            )
            module = run_all._load_module("coroutines_gradio_app_test", root / "app.py")
            self.assertEqual(module.demo, 7)
            self.assertIn(str(root), sys.path)


if __name__ == "__main__":
    unittest.main()
