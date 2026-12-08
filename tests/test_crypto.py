# Owner: Person 1 (Crypto)

import os
import tempfile
import unittest

import crypto_engine


class CryptoEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = crypto_engine.generate_rsa_keys()
        cls.wrong_keys = crypto_engine.generate_rsa_keys()

    def test_rsa_key_generation_contract(self):
        self.assertIn("public_key", self.keys)
        self.assertIn("private_key", self.keys)
        self.assertIsInstance(self.keys["public_key"], str)
        self.assertIsInstance(self.keys["private_key"], str)
        self.assertIn("BEGIN PUBLIC KEY", self.keys["public_key"])
        self.assertIn("PRIVATE KEY", self.keys["private_key"])

    def test_aes(self):
        samples = [
            "Burn-After-Reading secret message in English!",
            "رسالة سرية باللغة العربية تحترق فور قراءتها 🔐",
            "Mixed English & العربية text 12345!",
            "",
        ]
        for text in samples:
            with self.subTest(text=text):
                plaintext_bytes = text.encode("utf-8")
                encrypted = crypto_engine.hybrid_encrypt(
                    plaintext_bytes, self.keys["public_key"], algo="AES"
                )

                self.assertIsInstance(encrypted["ciphertext"], bytes)
                self.assertIsInstance(encrypted["encrypted_key"], str)
                self.assertIsInstance(encrypted["iv"], str)
                self.assertIsInstance(encrypted["time_ms"], float)
                self.assertGreaterEqual(encrypted["time_ms"], 0.0)
                self.assertEqual(encrypted["size_bytes"], len(encrypted["ciphertext"]))

                decrypted_bytes = crypto_engine.hybrid_decrypt(
                    encrypted["ciphertext"],
                    encrypted["encrypted_key"],
                    encrypted["iv"],
                    self.keys["private_key"],
                    algo="AES",
                )
                self.assertEqual(decrypted_bytes, plaintext_bytes)
                self.assertEqual(decrypted_bytes.decode("utf-8"), text)

    def test_des(self):
        samples = [
            "Confidential DES drop payload.",
            "اختبار تشفير وفك تشفير النص العربي باستخدام خوارزمية DES",
            "Bilingual payload: Hello مرحبا!",
            "",
        ]
        for text in samples:
            with self.subTest(text=text):
                plaintext_bytes = text.encode("utf-8")
                encrypted = crypto_engine.hybrid_encrypt(
                    plaintext_bytes, self.keys["public_key"], algo="DES"
                )

                self.assertIsInstance(encrypted["ciphertext"], bytes)
                self.assertIsInstance(encrypted["encrypted_key"], str)
                self.assertIsInstance(encrypted["iv"], str)
                self.assertIsInstance(encrypted["time_ms"], float)
                self.assertGreaterEqual(encrypted["time_ms"], 0.0)
                self.assertEqual(encrypted["size_bytes"], len(encrypted["ciphertext"]))

                decrypted_bytes = crypto_engine.hybrid_decrypt(
                    encrypted["ciphertext"],
                    encrypted["encrypted_key"],
                    encrypted["iv"],
                    self.keys["private_key"],
                    algo="DES",
                )
                self.assertEqual(decrypted_bytes, plaintext_bytes)
                self.assertEqual(decrypted_bytes.decode("utf-8"), text)

    def test_vernam(self):
        samples = [
            "One-Time Pad top secret!",
            "التشفير باستخدام لوحة المرة الواحدة (Vernam) للنصوص العربية",
            "English + عربي + emojis 🚀🔒",
            "",
        ]
        for text in samples:
            with self.subTest(text=text):
                result = crypto_engine.vernam_encrypt(text)

                self.assertIsInstance(result["ciphertext"], str)
                self.assertIsInstance(result["key"], str)
                self.assertIsInstance(result["time_ms"], float)
                self.assertGreaterEqual(result["time_ms"], 0.0)
                expected_hex_len = len(text.encode("utf-8")) * 2
                self.assertEqual(len(result["ciphertext"]), expected_hex_len)
                self.assertEqual(len(result["key"]), expected_hex_len)

                decrypted_text = crypto_engine.vernam_decrypt(
                    result["ciphertext"], result["key"]
                )
                self.assertEqual(decrypted_text, text)

    def test_file_bytes_round_trip(self):
        # Construct realistic PNG-like binary file content with non-block-aligned size
        png_header = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        sample_binary = png_header + os.urandom(32_771)

        with tempfile.TemporaryDirectory() as tmp_dir:
            sample_path = os.path.join(tmp_dir, "sample_secret.png")
            with open(sample_path, "wb") as f:
                f.write(sample_binary)

            with open(sample_path, "rb") as f:
                original_bytes = f.read()

        for algo in ("AES", "DES"):
            with self.subTest(algo=algo):
                encrypted = crypto_engine.hybrid_encrypt(
                    original_bytes, self.keys["public_key"], algo=algo
                )
                decrypted_bytes = crypto_engine.hybrid_decrypt(
                    encrypted["ciphertext"],
                    encrypted["encrypted_key"],
                    encrypted["iv"],
                    self.keys["private_key"],
                    algo=algo,
                )
                self.assertEqual(original_bytes, decrypted_bytes)

    def test_wrong_key_error_handling(self):
        payload = b"Sensitive secret data"

        # Wrong RSA private key passed to hybrid_decrypt (AES & DES)
        for algo in ("AES", "DES"):
            with self.subTest(case=f"wrong_private_key_{algo}"):
                encrypted = crypto_engine.hybrid_encrypt(
                    payload, self.keys["public_key"], algo=algo
                )
                with self.assertRaises(ValueError):
                    crypto_engine.hybrid_decrypt(
                        encrypted["ciphertext"],
                        encrypted["encrypted_key"],
                        encrypted["iv"],
                        self.wrong_keys["private_key"],
                        algo=algo,
                    )

        # Corrupted ciphertext / bad padding passed to hybrid_decrypt
        encrypted_aes = crypto_engine.hybrid_encrypt(
            payload, self.keys["public_key"], algo="AES"
        )
        # Flipping the last byte of block 0 in CBC deterministically corrupts the final padding byte of block 1
        tampered_ciphertext = bytearray(encrypted_aes["ciphertext"])
        tampered_ciphertext[15] ^= 0xFF
        with self.assertRaises(ValueError):
            crypto_engine.hybrid_decrypt(
                bytes(tampered_ciphertext),
                encrypted_aes["encrypted_key"],
                encrypted_aes["iv"],
                self.keys["private_key"],
                algo="AES",
            )
        with self.assertRaises(ValueError):
            crypto_engine.hybrid_decrypt(
                b"corrupted-non-aligned",
                encrypted_aes["encrypted_key"],
                encrypted_aes["iv"],
                self.keys["private_key"],
                algo="AES",
            )

        # Mismatched key length passed to vernam_decrypt
        vernam_res = crypto_engine.vernam_encrypt("Top Secret OTP")
        with self.assertRaises(ValueError):
            crypto_engine.vernam_decrypt(vernam_res["ciphertext"], vernam_res["key"][:-2])

        # Invalid hex passed to vernam_decrypt
        with self.assertRaises(ValueError):
            crypto_engine.vernam_decrypt("zzzz", "0011")

    def test_benchmark_sanity_check(self):
        one_mb_buffer = os.urandom(1024 * 1024)

        aes_bench = crypto_engine.hybrid_encrypt(
            one_mb_buffer, self.keys["public_key"], algo="AES"
        )
        des_bench = crypto_engine.hybrid_encrypt(
            one_mb_buffer, self.keys["public_key"], algo="DES"
        )

        self.assertGreaterEqual(aes_bench["time_ms"], 0.0)
        self.assertGreaterEqual(des_bench["time_ms"], 0.0)
        self.assertGreater(aes_bench["size_bytes"], len(one_mb_buffer))
        self.assertGreater(des_bench["size_bytes"], len(one_mb_buffer))

        print(
            f"\n[Benchmark 1 MB] "
            f"AES-256-CBC: {aes_bench['time_ms']:.3f} ms ({aes_bench['size_bytes']} bytes) | "
            f"DES-CBC: {des_bench['time_ms']:.3f} ms ({des_bench['size_bytes']} bytes)"
        )


if __name__ == "__main__":
    unittest.main()
