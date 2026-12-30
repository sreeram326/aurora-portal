"""Authentication: PBKDF2 password hashing (stdlib) + JWT (PyJWT).

PBKDF2-HMAC-SHA256 from hashlib is used instead of bcrypt so the project
installs on Windows with no native compiler. It is a standard, salted,
iterated password hash. For production, bcrypt/argon2 are also good choices.
"""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt

_DEPLOYED = bool(os.environ.get("RENDER") or os.environ.get("CORS_ORIGIN"))
SECRET = os.environ.get("JWT_SECRET")
if not SECRET:
    if _DEPLOYED:
        # Never use the known dev secret on a public deployment. A random
        # per-boot secret keeps the app up (logins reset on restart) and
        # the startup banner warns to set JWT_SECRET properly.
        SECRET = secrets.token_hex(32)
        print("WARNING: JWT_SECRET is not set — using a random per-boot "
              "secret. Set JWT_SECRET in the Render dashboard.",
              flush=True)
    else:
        SECRET = "aurora-dev-secret-change-me"
ALGO = "HS256"


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000)
    return f"pbkdf2${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, expected = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000)
    return hmac.compare_digest(digest.hex(), expected)


def create_token(user: dict) -> str:
    payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=12),
    }
    return jwt.encode(payload, SECRET, algorithm=ALGO)


def decode_token(token: str) -> dict:
    return jwt.decode(token, SECRET, algorithms=[ALGO])
