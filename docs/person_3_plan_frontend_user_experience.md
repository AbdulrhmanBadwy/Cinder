# Member 3 Action Plan: Frontend & User Experience

## Role Overview
You are responsible for designing and building the web interface, form validation, client-side API integration, file downloads, and the AES vs. DES performance comparison view.

---

## Git & Environment Setup
* **Branch Name:** `feat/frontend`
* **UI Styling:** Use Bootstrap 5 or Tailwind CSS via CDN in `base.html` for fast, clean styling without a build step.
* **Owned Files (DO NOT edit files outside this list):**
  * `templates/base.html`
  * `templates/index.html`
  * `templates/keys.html`
  * `templates/receive.html`
  * `static/style.css`
  * `static/main.js`

---

## Independent Development Strategy
Do not wait for Member 2's Flask API to be finished. Place a feature flag at the top of `static/main.js`:
```javascript
const USE_MOCK = true;
```
When `USE_MOCK` is `true`, your helper functions return realistic dummy JSON responses matching the exact API contract below. This lets you test all UI transitions, error states, copy buttons, and download flows locally. During final integration, flip it to `false`.

---

## API Contract (Consumed from Member 2)
* `POST /api/keys/generate` -> returns `{ public_key, private_key }`
* `POST /api/drop` (`FormData`: `algo`, `type`, `text`, `file`, `public_key`, `password`, `expire_minutes`) -> returns `{ drop_id, link, time_ms, size_bytes, vernam_key? }`
* `GET /api/drop/<drop_id>/info` -> returns `{ exists, algo, type, filename, has_password, expires_at }` (or `404`)
* `POST /api/drop/<drop_id>/unlock` (`JSON`: `{ password, private_key, vernam_key }`) -> returns `{ text }` JSON for text secrets, OR a binary file stream for file secrets (`401` on wrong password/key, `404` on burned/expired)
* `POST /api/benchmark` (`FormData`: `type`, `text`, `file`, `public_key`) -> returns `{ aes: { time_ms, size_bytes }, des: { time_ms, size_bytes } }`

---

## Task Breakdown by File

### 1. `templates/base.html` & `static/style.css`
- [ ] **Base Layout (`base.html`):**
  - [ ] Include Bootstrap 5 (or Tailwind) CDN, `static/style.css`, and `static/main.js`.
  - [ ] Build a clean top navigation bar with links to **Send Secret** (`/`) and **RSA Key Generator** (`/keys`).
  - [ ] Define a `{% block content %}{% endblock %}` container and a shared alert/toast container for error and success messages.
- [ ] **Custom Styling (`style.css`):**
  - [ ] Style monospace textareas for RSA keys and Hex Vernam keys.
  - [ ] Style clean dark/modern cards, subtle status badges (e.g., "Burn-After-Reading Enabled"), and loading spinner states on submit buttons.

### 2. `templates/keys.html`
- [ ] **Key Generation Controls:**
  - [ ] Add a **"Generate New 2048-bit RSA Key Pair"** button with a loading indicator.
- [ ] **Key Display Cards:**
  - [ ] Create two read-only monospace textareas: **Public Key (Share with Sender)** and **Private Key (Keep Secret)**.
  - [ ] Add **Copy to Clipboard** and **Download `.pem`** buttons under each textarea so demoing during the exam requires zero messy copy-pasting.

### 3. `templates/index.html` (Create & Send Secret)
- [ ] **Payload Toggle:**
  - [ ] Add a clean toggle/tabs to switch between **Secret Text** (textarea) and **Upload File** (`<input type="file">`).
- [ ] **Encryption Configuration Form:**
  - [ ] Algorithm selector dropdown: `AES-256 + RSA (Recommended)`, `DES + RSA (Legacy Comparison)`, and `Vernam / One-Time Pad (Short Text Only)`.
  - [ ] **Recipient Public Key input:** Textarea to paste the PEM key PLUS a small file picker to load a `.pem` file directly into the textarea. Automatically hide this field if `Vernam` is selected, and automatically force payload mode to `Text` if `Vernam` is selected.
  - [ ] Optional **Link Password** input (`type="password"`) for bcrypt protection.
  - [ ] **Expiration Time** selector (`5 minutes`, `30 minutes`, `1 hour`).
- [ ] **Action Buttons & Result Card:**
  - [ ] **"Encrypt & Generate Burn Link"** button.
  - [ ] Result box displaying: full shareable link with a **Copy Link** button, encryption time (`time_ms`), ciphertext size (`size_bytes`), and a highlighted **One-Time Vernam Key** box (shown only for Vernam mode with a copy button).
- [ ] **AES vs. DES Benchmark Panel:**
  - [ ] Add a **"Compare AES vs. DES Speed"** button below the form.
  - [ ] Render a clean comparison table showing Algorithm, Key Size (256-bit vs. 56-bit), Encryption Time (ms), and Output Size (bytes).

### 4. `templates/receive.html` (Unlock & Burn)
- [ ] **Drop Metadata Header:**
  - [ ] Extract `drop_id` from the URL path and immediately call `GET /api/drop/<drop_id>/info` on page load.
  - [ ] Display algorithm badge, content type (Secret Message or Filename), and expiration countdown/timestamp.
- [ ] **Dynamic Unlock Form:**
  - [ ] Show the **Password** input only if `info.has_password === true`.
  - [ ] Show **Private Key** input (with `.pem` file upload helper) if `algo` is `AES` or `DES`, OR show **Vernam Hex Key** input if `algo` is `VERNAM`.
  - [ ] Add an **"Unlock & Burn Secret"** button with a clear warning note that opening it permanently destroys the server copy.
- [ ] **Result & Error States:**
  - [ ] **Unlocked Text Box:** Display decrypted text cleanly with a Copy button and a green banner: *"Decrypted successfully. Server copy has been permanently destroyed."*
  - [ ] **Wrong Key / Password (`401`):** Show a clear red alert without hiding the form so the user can retry.
  - [ ] **Burned / Expired State (`404`):** Hide the unlock form and display a clean "This secret has expired or was already read and destroyed" card with a button to create a new secret.

### 5. `static/main.js`
- [ ] **Mock Switch:** Implement `USE_MOCK` flag with realistic responses for all 5 endpoints.
- [ ] **Client-Side Helpers:**
  - [ ] Copy-to-clipboard helper with temporary "Copied!" button feedback.
  - [ ] `.pem` file download helper (creates a `Blob` and triggers download of `public_key.pem` / `private_key.pem`).
  - [ ] `.pem` file reader helper (`FileReader`) to auto-fill Public/Private key textareas when a user uploads a `.pem` file.
- [ ] **API Handlers (`fetch`):**
  - [ ] Handle `POST /api/keys/generate`.
  - [ ] Handle `POST /api/drop` using `FormData`.
  - [ ] Handle `POST /api/benchmark` using `FormData` and populate the comparison table.
  - [ ] Handle `GET /api/drop/<drop_id>/info` on `receive.html` load.
  - [ ] Handle `POST /api/drop/<drop_id>/unlock`: check `response.headers.get("Content-Type")` — if JSON, render the decrypted text; if binary/attachment, convert `await response.blob()` and trigger an automatic browser download using the original filename.

---

## Integration Checklist
- [ ] Test every page and edge case locally with `USE_MOCK = true`.
- [x] Push `feat/frontend` and merge into `main`.
- [x] Switch `USE_MOCK = false` in `static/main.js`.
- [ ] Perform a full end-to-end demo run with Member 1 and Member 2: generate keys -> encrypt file -> open link -> test wrong password -> decrypt & download -> refresh page to verify `404` burned screen.