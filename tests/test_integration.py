"""
End-to-end integration tests for Cinder.

Checks that the three parts of the project work together:
  * Person 1 - crypto_engine.py   (RSA / AES / DES / Vernam)
  * Person 2 - app.py, database.py, auth_hash.py (Flask API, SQLite, bcrypt, burn logic)
  * Person 3 - templates/ + static/main.js (pages render, JS reads the exact API fields)

Run with:  python test_integration.py
"""

import glob
import io
import os
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import app as app_module
import database

ROOT = os.path.dirname(os.path.abspath(__file__))


class IntegrationTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Isolated database + uploads folder so tests never touch real data.
        cls._tmp = tempfile.TemporaryDirectory()
        cls._orig_db = database.DB_PATH
        cls._orig_uploads = app_module.UPLOADS_DIR
        database.DB_PATH = os.path.join(cls._tmp.name, "test_drops.db")
        app_module.UPLOADS_DIR = os.path.join(cls._tmp.name, "uploads")
        os.makedirs(app_module.UPLOADS_DIR, exist_ok=True)
        database.init_db()

        app_module.app.config["TESTING"] = True
        cls.client = app_module.app.test_client()

        keys = cls.client.post("/api/keys/generate").get_json()
        cls.public_key = keys["public_key"]
        cls.private_key = keys["private_key"]
        cls.other_private_key = cls.client.post("/api/keys/generate").get_json()["private_key"]

    @classmethod
    def tearDownClass(cls):
        database.DB_PATH = cls._orig_db
        app_module.UPLOADS_DIR = cls._orig_uploads
        cls._tmp.cleanup()

    # -- helpers ---------------------------------------------------------
    def create_text_drop(self, text, algo="AES", password=None, expire="5"):
        data = {"algo": algo, "type": "text", "text": text, "expire_minutes": expire}
        if algo != "VERNAM":
            data["public_key"] = self.public_key
        if password:
            data["password"] = password
        resp = self.client.post("/api/drop", data=data, content_type="multipart/form-data")
        self.assertEqual(resp.status_code, 200, resp.get_data(as_text=True))
        return resp.get_json()

    def create_file_drop(self, content, filename, algo="AES", password=None):
        data = {
            "algo": algo,
            "type": "file",
            "file": (io.BytesIO(content), filename),
            "public_key": self.public_key,
            "expire_minutes": "5",
        }
        if password:
            data["password"] = password
        resp = self.client.post("/api/drop", data=data, content_type="multipart/form-data")
        self.assertEqual(resp.status_code, 200, resp.get_data(as_text=True))
        return resp.get_json()

    def uploads(self):
        return [f for f in os.listdir(app_module.UPLOADS_DIR) if f.endswith(".enc")]


class TestPages(IntegrationTestBase):
    def test_pages_render_with_correct_page_marker(self):
        for path, page in (("/", "index"), ("/keys", "keys"), ("/drop/some-id", "receive")):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, path)
            html = resp.get_data(as_text=True)
            self.assertIn(f'data-page="{page}"', html)
            self.assertIn("/static/main.js", html)
            self.assertIn("/static/style.css", html)

    def test_static_assets_served(self):
        for path in ("/static/main.js", "/static/style.css"):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, path)
            resp.close()


class TestApiContract(IntegrationTestBase):
    def test_key_generation_returns_real_rsa_pem(self):
        self.assertTrue(self.public_key.startswith("-----BEGIN PUBLIC KEY-----"))
        self.assertIn("PRIVATE KEY-----", self.private_key)

    def test_aes_text_full_lifecycle(self):
        secret = "Top secret: مرحبا بالعالم"
        created = self.create_text_drop(secret, "AES")
        for field in ("drop_id", "link", "time_ms", "size_bytes"):
            self.assertIn(field, created)
        self.assertNotIn("vernam_key", created)
        self.assertEqual(created["link"], f"/drop/{created['drop_id']}")
        drop_id = created["drop_id"]

        info = self.client.get(f"/api/drop/{drop_id}/info")
        self.assertEqual(info.status_code, 200)
        info = info.get_json()
        self.assertEqual(
            info,
            {**info, "exists": True, "algo": "AES", "type": "text", "has_password": False},
        )
        for hidden in ("password_hash", "file_path", "encrypted_key", "iv"):
            self.assertNotIn(hidden, info)

        # Wrong private key -> 401 and the drop survives.
        bad = self.client.post(f"/api/drop/{drop_id}/unlock", json={"private_key": self.other_private_key})
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(self.client.get(f"/api/drop/{drop_id}/info").status_code, 200)

        ok = self.client.post(f"/api/drop/{drop_id}/unlock", json={"private_key": self.private_key})
        self.assertEqual(ok.status_code, 200)
        self.assertIn("application/json", ok.headers["Content-Type"])
        self.assertEqual(ok.get_json()["text"], secret)

        # Burned: second attempt and info both 404.
        self.assertEqual(
            self.client.post(f"/api/drop/{drop_id}/unlock", json={"private_key": self.private_key}).status_code,
            404,
        )
        self.assertEqual(self.client.get(f"/api/drop/{drop_id}/info").status_code, 404)

    def test_des_file_with_password_lifecycle(self):
        content = os.urandom(5000) + b"\x89PNG binary tail"
        created = self.create_file_drop(content, "../../evil report.pdf", "DES", password="hunter2")
        drop_id = created["drop_id"]
        self.assertIn(f"{drop_id}.enc", self.uploads())

        info = self.client.get(f"/api/drop/{drop_id}/info").get_json()
        self.assertEqual(info["type"], "file")
        self.assertEqual(info["algo"], "DES")
        self.assertTrue(info["has_password"])
        self.assertEqual(info["filename"], "evil_report.pdf")  # sanitized

        wrong_pw = self.client.post(
            f"/api/drop/{drop_id}/unlock", json={"password": "nope", "private_key": self.private_key}
        )
        self.assertEqual(wrong_pw.status_code, 401)
        self.assertIn(f"{drop_id}.enc", self.uploads())

        ok = self.client.post(
            f"/api/drop/{drop_id}/unlock", json={"password": "hunter2", "private_key": self.private_key}
        )
        self.assertEqual(ok.status_code, 200)
        self.assertIn("attachment", ok.headers["Content-Disposition"])
        self.assertEqual(ok.data, content)
        ok.close()
        self.assertNotIn(f"{drop_id}.enc", self.uploads())

    def test_json_named_file_is_not_mistaken_for_text_response(self):
        # main.js decides "text vs file" by Content-Type, so a file must never come back as JSON.
        content = b'{"hello": "world"}'
        drop_id = self.create_file_drop(content, "data.json")["drop_id"]
        ok = self.client.post(f"/api/drop/{drop_id}/unlock", json={"private_key": self.private_key})
        self.assertEqual(ok.status_code, 200)
        self.assertNotIn("application/json", ok.headers["Content-Type"])
        self.assertEqual(ok.data, content)
        ok.close()

    def test_vernam_lifecycle(self):
        secret = "one-time pad ✓ سري"
        created = self.create_text_drop(secret, "VERNAM", password="pw")
        self.assertIn("vernam_key", created)
        self.assertRegex(created["vernam_key"], r"^[0-9a-f]+$")
        drop_id = created["drop_id"]

        info = self.client.get(f"/api/drop/{drop_id}/info").get_json()
        self.assertEqual(info["algo"], "VERNAM")

        wrong_key = "00" * (len(created["vernam_key"]) // 2)
        bad = self.client.post(f"/api/drop/{drop_id}/unlock", json={"password": "pw", "vernam_key": wrong_key[:-2]})
        self.assertEqual(bad.status_code, 401)

        ok = self.client.post(
            f"/api/drop/{drop_id}/unlock", json={"password": "pw", "vernam_key": created["vernam_key"]}
        )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["text"], secret)

    def test_expired_drop_is_destroyed(self):
        drop_id = self.create_text_drop("old news")["drop_id"]
        past = (datetime.now(timezone.utc) - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        conn = database._get_connection()
        conn.execute("UPDATE drops SET expires_at = ? WHERE id = ?", (past, drop_id))
        conn.commit()
        conn.close()

        resp = self.client.get(f"/api/drop/{drop_id}/info")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json(), {"exists": False, "error": "Expired or already read"})
        self.assertNotIn(f"{drop_id}.enc", self.uploads())

    def test_benchmark(self):
        before = sorted(self.uploads())
        resp = self.client.post(
            "/api/benchmark",
            data={"type": "text", "text": "benchmark me " * 100, "public_key": self.public_key},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        for algo in ("aes", "des"):
            self.assertIsInstance(data[algo]["time_ms"], (int, float))
            self.assertIsInstance(data[algo]["size_bytes"], int)
        self.assertEqual(sorted(self.uploads()), before)  # benchmark never writes to disk

    def test_bad_requests(self):
        bad_algo = self.client.post("/api/drop", data={"algo": "ROT13", "type": "text", "text": "x"})
        self.assertEqual(bad_algo.status_code, 400)
        no_key = self.client.post("/api/drop", data={"algo": "AES", "type": "text", "text": "x"})
        self.assertEqual(no_key.status_code, 400)
        bad_pem = self.client.post(
            "/api/drop", data={"algo": "AES", "type": "text", "text": "x", "public_key": "-----BEGIN junk"}
        )
        self.assertEqual(bad_pem.status_code, 400)


class TestFrontendWiring(unittest.TestCase):
    """Static checks that main.js matches the templates and the backend contract."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "static", "main.js"), encoding="utf-8") as fh:
            cls.js = fh.read()
        cls.html = ""
        for path in glob.glob(os.path.join(ROOT, "templates", "*.html")):
            with open(path, encoding="utf-8") as fh:
                cls.html += fh.read()

    def test_mock_mode_disabled(self):
        self.assertRegex(self.js, r"const USE_MOCK = false;")

    def test_every_element_id_used_in_js_exists(self):
        ids = set(re.findall(r"\$\('#([A-Za-z0-9_-]+)'", self.js))
        ids |= set(re.findall(r"'([A-Za-z]+(?:View|Card|Form|Result))'", self.js))
        missing = sorted(i for i in ids if f'id="{i}"' not in self.html)
        self.assertEqual(missing, [])

    def test_js_reads_backend_field_names(self):
        for field in ("size_bytes", "time_ms", "vernam_key", "has_password", "expires_at", "drop_id"):
            used = f"'{field}'" in self.js or f".{field}" in self.js
            self.assertTrue(used, f"main.js never reads backend field {field!r}")

    def test_js_endpoints_match_flask_routes(self):
        rules = {r.rule for r in app_module.app.url_map.iter_rules()}
        for endpoint in ("/api/keys/generate", "/api/drop", "/api/benchmark"):
            self.assertIn(endpoint, self.js)
            self.assertIn(endpoint, rules)
        self.assertIn("/api/drop/<drop_id>/info", rules)
        self.assertIn("/api/drop/<drop_id>/unlock", rules)


if __name__ == "__main__":
    unittest.main(verbosity=2)
