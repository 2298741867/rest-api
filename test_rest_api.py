import os
import unittest

os.environ["AUTH_USERNAME"] = "testuser"
os.environ["AUTH_PASSWORD"] = "s3cr3t-pass!"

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

        deleted = self.client.delete("/articles/1")
        self.assertEqual(deleted.status_code, 204)

        missing = self.client.get("/articles/1")
        self.assertEqual(missing.status_code, 404)

    def test_create_requires_title(self) -> None:
        resp = self.client.post("/articles", json={})
        self.assertEqual(resp.status_code, 400)


class TestFastApiAuth(unittest.TestCase):
    def setUp(self) -> None:
        auth_mod.ACTIVE_TOKENS.clear()
        auth_mod.VALID_USERS.clear()
        auth_mod.VALID_USERS["testuser"] = "s3cr3t-pass!"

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


if __name__ == "__main__":
    unittest.main()
