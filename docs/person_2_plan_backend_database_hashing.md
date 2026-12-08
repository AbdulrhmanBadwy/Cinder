# Member 2 Action Plan: Backend, Database & Password Hashing

## Role Overview
You are responsible for the Flask web server, REST API endpoints, SQLite persistence, secure password hashing (with salt), file storage, and the **Burn-After-Reading** auto-destruction lifecycle.

---

## Git & Environment Setup
* **Branch Name:** `feat/backend`
* **Required Packages:** `flask`, `bcrypt` (listed in shared `requirements.txt`)
* **Owned Files (DO NOT edit files outside this list):**
  * `auth_hash.py`
  * `database.py`
  * `app.py`
  * `uploads/.gitkeep` (local folder for temporarily storing encrypted files)

---

## Independent Development Strategy
Do not wait for Member 1 to finish `crypto_engine.py`. At the top of `app.py` (or in a temporary helper block), create simple dummy stubs matching Member 1's exact function signatures so you can test all API endpoints using Postman, cURL, or Python right away. Once `feat/crypto` merges into `main`, switch to `import crypto_engine`.

---

## REST API Contract (Exposed to Member 3)

| Method & Endpoint | Request Format | Response Format |
|---|---|---|
| `GET /` | Browser page | Renders `templates/index.html` |
| `GET /keys` | Browser page | Renders `templates/keys.html` |
| `GET /drop/<drop_id>` | Browser page | Renders `templates/receive.html` |
| `POST /api/keys/generate` | Empty body | `200`: `{"public_key": "...", "private_key": "..."}` |
| `POST /api/drop` | `multipart/form-data`: `algo` (`"AES"` \| `"DES"` \| `"VERNAM"`), `type` (`"text"` \| `"file"`), `text`, `file`, `public_key`, `password` (optional), `expire_minutes` | `200`: `{"drop_id": "...", "link": "/drop/<id>", "time_ms": 1.4, "size_bytes": 2048, "vernam_key": "..."}` (`vernam_key` included only for `VERNAM`) |
| `GET /api/drop/<drop_id>/info` | None | `200`: `{"exists": true, "algo": "AES", "type": "file", "filename": "doc.pdf", "has_password": true, "expires_at": "ISO-8601"}` <br> `404`: `{"exists": false, "error": "Expired or already read"}` |
| `POST /api/drop/<drop_id>/unlock` | `application/json`: `{"password": "...", "private_key": "...", "vernam_key": "..."}` | `200`: `{"text": "..."}` if `type == "text"`, OR binary file download with `Content-Disposition: attachment` if `type == "file"` <br> `401`: `{"error": "Invalid password or decryption key"}` <br> `404`: `{"error": "Expired or already read"}` |
| `POST /api/benchmark` | `multipart/form-data`: `type`, `text`, `file`, `public_key` | `200`: `{"aes": {"time_ms": 0.9, "size_bytes": 1024}, "des": {"time_ms": 2.1, "size_bytes": 1032}}` |

---

## Task Breakdown by File

### 1. `auth_hash.py`
- [x] **Hash Password (`hash_password(password: str) -> str`):**
  - [x] Encode password to UTF-8 bytes.
  - [x] Generate a unique salt using `bcrypt.gensalt()` and hash with `bcrypt.hashpw()`.
  - [x] Decode the resulting hash to UTF-8 string and return it.
- [x] **Verify Password (`verify_password(password: str, hashed: str) -> bool`):**
  - [x] Use `bcrypt.checkpw()` to compare the submitted password against the stored hash.
  - [x] Return `True` or `False` safely (handle empty/None inputs without raising exceptions).

### 2. `database.py`
- [x] **Database Initialization (`init_db()`):**
  - [x] Connect to `drops.db` using Python's built-in `sqlite3`.
  - [x] Create table `drops` if not exists with columns:
    * `id TEXT PRIMARY KEY`
    * `algo TEXT NOT NULL`
    * `content_type TEXT NOT NULL`
    * `filename TEXT`
    * `file_path TEXT NOT NULL`
    * `encrypted_key TEXT`
    * `iv TEXT`
    * `password_hash TEXT`
    * `expires_at TEXT NOT NULL`
    * `created_at TEXT NOT NULL`
- [x] **CRUD Operations:**
  - [x] `save_drop(record: dict)` to insert a new encrypted drop metadata row.
  - [x] `get_drop(drop_id: str) -> dict | None` to fetch a drop by ID.
- [x] **Burn / Destruction Logic:**
  - [x] `delete_drop(drop_id: str)`: fetch `file_path`, delete the encrypted file from `uploads/` using `os.remove()` (if it exists), then `DELETE` the row from SQLite.
  - [x] `cleanup_expired()`: query all rows where `expires_at < current UTC timestamp` and call `delete_drop()` on each one.

### 3. `app.py`
- [x] **App Initialization:**
  - [x] Initialize Flask app, configure max upload size (e.g., `16 * 1024 * 1024` for 16 MB), ensure `uploads/` folder exists via `os.makedirs("uploads", exist_ok=True)`, and call `init_db()`.
- [x] **Template Page Routes:**
  - [x] Implement `GET /`, `GET /keys`, and `GET /drop/<drop_id>` returning `render_template(...)`.
- [x] **Key Generation Endpoint (`POST /api/keys/generate`):**
  - [x] Call `crypto_engine.generate_rsa_keys()` and return JSON.
- [x] **Create Drop Endpoint (`POST /api/drop`):**
  - [x] Generate a unique `drop_id = str(uuid.uuid4())`.
  - [x] Read payload bytes from either `request.form["text"]` or `request.files["file"]` (sanitize filename using `werkzeug.utils.secure_filename`).
  - [x] Call `hybrid_encrypt` (for AES/DES) or `vernam_encrypt` (for VERNAM).
  - [x] Write the encrypted payload to `uploads/{drop_id}.enc`.
  - [x] If an optional `password` is provided, hash it via `auth_hash.hash_password(password)`.
  - [x] Calculate `expires_at` using `datetime.utcnow() + timedelta(minutes=int(expire_minutes))`.
  - [x] Save metadata to SQLite and return the response JSON.
- [x] **Drop Info Endpoint (`GET /api/drop/<drop_id>/info`):**
  - [x] Call `cleanup_expired()` first.
  - [x] Look up `drop_id`. If missing, return `404`.
  - [x] Return metadata (never expose `password_hash`, `file_path`, `encrypted_key`, or `iv`).
- [x] **Unlock & Burn Endpoint (`POST /api/drop/<drop_id>/unlock`):**
  - [x] Call `cleanup_expired()` first, then fetch the drop (return `404` if missing).
  - [x] **Step 1 (Password Check):** If `password_hash` exists, verify submitted `password`. If invalid, return `401` **without deleting the drop**.
  - [x] **Step 2 (Decryption):** Read `uploads/{drop_id}.enc` and call `hybrid_decrypt` or `vernam_decrypt`. If `ValueError` is raised, return `401` **without deleting the drop**.
  - [x] **Step 3 (Burn):** Only after decryption succeeds, call `delete_drop(drop_id)` immediately to wipe both the file and DB record.
  - [x] **Step 4 (Deliver):** Return `{"text": decrypted_str}` for text, or `send_file(io.BytesIO(decrypted_bytes), as_attachment=True, download_name=filename)` for files.
- [x] **Benchmark Endpoint (`POST /api/benchmark`):**
  - [x] Encrypt the submitted text or file in memory with both `"AES"` and `"DES"` without saving to disk or DB.
  - [x] Return both timing and ciphertext size metrics in JSON.

---

## Integration Checklist
- [x] Test every endpoint with Postman or cURL (including expired drop, wrong password `401`, wrong private key `401`, and second unlock attempt `404`).
- [x] Replace temporary crypto stubs with real `import crypto_engine` once Member 1 merges.
- [x] Verify `uploads/` is completely empty after a file is unlocked and downloaded.