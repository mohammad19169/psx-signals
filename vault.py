"""Password-encrypt private data (holdings) so it can sit inside the public dashboard.

Standard-library only: PBKDF2-SHA256 key derivation, HMAC-SHA256 in counter mode as the stream cipher,
and an HMAC-SHA256 tag over the ciphertext (encrypt-then-MAC). The dashboard decrypts it in the browser
with WebCrypto, using the same construction.
"""
import base64
import hashlib
import hmac
import os

ITERATIONS = 200_000


def _keystream(key, iv, length):
    out, counter = bytearray(), 0
    while len(out) < length:
        out += hmac.new(key, iv + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        counter += 1
    return bytes(out[:length])


def encrypt(plaintext: str, password: str) -> dict:
    salt, iv = os.urandom(16), os.urandom(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS, dklen=64)
    enc_key, mac_key = key[:32], key[32:]
    data = plaintext.encode("utf-8")
    ct = bytes(a ^ b for a, b in zip(data, _keystream(enc_key, iv, len(data))))
    tag = hmac.new(mac_key, iv + ct, hashlib.sha256).digest()
    b64 = lambda b: base64.b64encode(b).decode()
    return {"iter": ITERATIONS, "salt": b64(salt), "iv": b64(iv), "ct": b64(ct), "tag": b64(tag)}


def decrypt(box: dict, password: str) -> str:
    """Python counterpart of the browser code - used to test the round trip."""
    raw = {k: base64.b64decode(box[k]) for k in ("salt", "iv", "ct", "tag")}
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), raw["salt"], box["iter"], dklen=64)
    tag = hmac.new(key[32:], raw["iv"] + raw["ct"], hashlib.sha256).digest()
    if not hmac.compare_digest(tag, raw["tag"]):
        raise ValueError("wrong password")
    return bytes(a ^ b for a, b in zip(raw["ct"], _keystream(key[:32], raw["iv"], len(raw["ct"])))).decode()
