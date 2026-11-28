import os

from dotenv import load_dotenv

# src/config.py -> project root is two parent directories up
load_dotenv()

def get_env(name: str) -> str:
    value = os.environ[name]
    if not value:
        raise RuntimeError(f"{name} was not found in")
    return value


DATABASE_URL = get_env("DATABASE_URL")
JWT_KEY = get_env("JWT_KEY")
TOKEN_LIFETIME = 30
