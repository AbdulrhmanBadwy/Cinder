# Member 1 Action Plan: Cryptography Engine

## Role Overview
You are responsible for implementing all core cryptographic algorithms, key generation, timing benchmarks, and unit tests for the **Burn-After-Reading Drop** application. You will build a standalone Python module that Member 2 (Backend) will import directly.

---

## Git & Environment Setup
* **Branch Name:** `feat/crypto`
* **Required Packages:** `pycryptodome` (listed in shared `requirements.txt`)
* **Owned Files (DO NOT edit files outside this list):**
  * `crypto_engine.py`
  * `test_crypto.py`

---

## Interface Contract (Strict Signatures)
Member 2 relies on these exact function names, parameters, and return formats. Do not change them without notifying the team.

```python
def generate_rsa_keys() -> dict:
    """
    Returns:
        {
            "public_key": str,   # PEM-encoded string
            "private_key": str   # PEM-encoded string
        }
    """

def hybrid_encrypt(data: bytes, public_key_pem: str, algo: str = "AES") -> dict:
    """
    Args:
        data: Raw plaintext bytes (text encoded as UTF-8 or raw file bytes).
        public_key_pem: Recipient's RSA public key in PEM format.
        algo: "AES" or "DES".
    Returns:
        {
            "ciphertext": bytes,
            "encrypted_key": str,  # Base64-encoded RSA-encrypted session key
            "iv": str,             # Base64-encoded Initialization Vector
            "time_ms": float,      # Execution time in milliseconds
            "size_bytes": int      # Length of ciphertext in bytes
        }
    """

def hybrid_decrypt(
    ciphertext: bytes,
    encrypted_key: str,
    iv: str,
    private_key_pem: str,
    algo: str = "AES"
) -> bytes:
    """
    Decrypts the session key with RSA, then decrypts the ciphertext.
    Raises ValueError on invalid key, corrupted data, or bad padding.
    Returns:
        Raw decrypted bytes.
    """

def vernam_encrypt(text: str) -> dict:
    """
    Manual One-Time Pad (XOR) implementation for short text secrets.
    Returns:
        {
            "ciphertext": str,  # Hex-encoded ciphertext
            "key": str,         # Hex-encoded random key (same byte length as text)
            "time_ms": float    # Execution time in milliseconds
        }
    """

def vernam_decrypt(ciphertext: str, key: str) -> str:
    """
    Decrypts Hex-encoded Vernam ciphertext using Hex-encoded key.
    Raises ValueError on mismatched lengths or invalid Hex/UTF-8.
    Returns:
        Decrypted UTF-8 string.
    """
```

---

## Task Breakdown by File

### 1. `crypto_engine.py`
- [x] **Imports & Setup:** Import `os`, `time`, `base64`, and `pycryptodome` modules (`RSA`, `PKCS1_OAEP`, `AES`, `DES`, `pad`, `unpad`).
- [x] **RSA Key Pair Generation (`generate_rsa_keys`):**
  - [x] Generate a 2048-bit RSA key pair using `RSA.generate(2048)`.
  - [x] Export both `public_key` and `private_key` as UTF-8 PEM strings.
- [x] **RSA Session Key Helpers:**
  - [x] Create helper logic using `PKCS1_OAEP.new(rsa_key)` to encrypt and decrypt the random symmetric session key.
- [x] **Hybrid Encryption (`hybrid_encrypt`):**
  - [x] Start timer using `time.perf_counter()`.
  - [x] Validate `algo` (`"AES"` or `"DES"`).
  - [x] If `"AES"`: generate a 32-byte key (AES-256) and a 16-byte IV using `os.urandom`, encrypt in `MODE_CBC` with PKCS7 padding (`AES.block_size`).
  - [x] If `"DES"`: generate an 8-byte key and an 8-byte IV using `os.urandom`, encrypt in `MODE_CBC` with PKCS7 padding (`DES.block_size`).
  - [x] Encrypt the symmetric session key with the recipient's `public_key_pem` via `PKCS1_OAEP`.
  - [x] Stop timer and calculate `time_ms` (rounded to 3 decimal places).
  - [x] Base64-encode `encrypted_key` and `iv` to UTF-8 strings, and return the contract dictionary.
- [x] **Hybrid Decryption (`hybrid_decrypt`):**
  - [x] Decode `encrypted_key` and `iv` from Base64.
  - [x] Import `private_key_pem` and decrypt the session key using `PKCS1_OAEP`.
  - [x] Decrypt `ciphertext` using `AES` or `DES` in `MODE_CBC` and unpad.
  - [x] Wrap key import, RSA decryption, and unpadding in `try/except` and raise a clean `ValueError("Invalid private key or corrupted data")` on failure so the Flask server never crashes.
- [x] **Manual Vernam Cipher (`vernam_encrypt` & `vernam_decrypt`):**
  - [x] Implement from scratch without any crypto library (important for the grading discussion).
  - [x] Convert input string to UTF-8 bytes; generate a random key of the exact same byte length via `os.urandom`.
  - [x] XOR each byte of plaintext with the corresponding key byte.
  - [x] Return Hex strings for `ciphertext` and `key`, along with `time_ms`.
  - [x] In `vernam_decrypt`, validate that both inputs are valid Hex strings of equal length, XOR them back, and decode to UTF-8 (raise `ValueError` if invalid).

### 2. `test_crypto.py`
- [x] **Text Round-Trip Tests:** Verify encryption and decryption of both English and Arabic (UTF-8) text for AES, DES, and Vernam.
- [x] **Binary File Round-Trip Tests:** Encrypt and decrypt a sample binary file (e.g., a `.png` or `.pdf`) with AES and DES, asserting `original_bytes == decrypted_bytes`.
- [x] **Error Handling Tests:**
  - [x] Pass the wrong RSA Private Key to `hybrid_decrypt` and assert `ValueError` is raised.
  - [x] Pass a mismatched key length to `vernam_decrypt` and assert `ValueError` is raised.
- [x] **Benchmark Sanity Check:** Print execution times for AES vs. DES on a 1 MB buffer to confirm timing output works cleanly.

---

## Integration Checklist
- [x] Run `python test_crypto.py` and verify all tests pass with zero errors.
- [x] Notify Member 2 that `crypto_engine.py` is ready to replace the temporary stubs in `app.py`.