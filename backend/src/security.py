import asyncio
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher

from config import JWT_KEY, TOKEN_LIFETIME

ph = PasswordHasher()


def hash_password_sync(password: str) -> str:
    return ph.hash(password)


def verify_password_sync(hash: str, password: str) -> bool:
    try:
        return ph.verify(hash=hash, password=password)
    except:
        return False


def create_access_token(user_id: int) -> str:
    now = datetime.now(UTC)
    exp_time = now + timedelta(minutes=TOKEN_LIFETIME)

    return jwt.encode(
        payload={"sub": str(user_id), "iat": now, "exp": exp_time},
        key=JWT_KEY,
        algorithm="HS256",
    )


# error for invalid and expired tokens
def decode_access_token(token: str) -> dict:
    return jwt.decode(
        jwt=token,
        key=JWT_KEY,
        algorithms=["HS256"],
        options={"require": ["sub", "exp"]},
    )


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(hash_password_sync, password)


async def verify_password(hash: str, password: str) -> bool:
    return await asyncio.to_thread(verify_password_sync, hash=hash, password=password)
