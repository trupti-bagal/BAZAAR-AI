"""Bazaar AI application configuration.

Loads environment variables from .env (via python-dotenv) and exposes a
single `settings` object used across the backend. All secrets are read from
environment variables only — nothing is hardcoded or committed.
"""

import os
from typing import List

from dotenv import load_dotenv

load_dotenv()


class Settings:
    # --- Application ---
    PROJECT_NAME: str = os.getenv("PROJECT_NAME", "Bazaar AI")
    TAGLINE: str = os.getenv("TAGLINE", "One Marketplace. Every Local Business.")

    # --- Database ---
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./bazaar_ai.db")

    # --- Security (JWT + password hashing) ---
    # No default secret: deployment/tests must supply one explicitly.
    SECRET_KEY: str = os.getenv("SECRET_KEY", "")
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440")
    )

    # --- Optional demo seed (passwords are configured via environment only) ---
    SEED_DEMO_DATA: bool = os.getenv(
        "SEED_DEMO_DATA", "false"
    ).strip().lower() in {"1", "true", "yes", "on"}
    DEMO_ADMIN_PASSWORD: str = os.getenv("DEMO_ADMIN_PASSWORD", "")
    DEMO_SHOPKEEPER_PASSWORD: str = os.getenv("DEMO_SHOPKEEPER_PASSWORD", "")
    DEMO_CUSTOMER_PASSWORD: str = os.getenv("DEMO_CUSTOMER_PASSWORD", "")
    # Public development-only password for the small Pune demo accounts. It is
    # configured through the environment (never hardcoded) and is installed only
    # when SEED_DEMO_DATA is explicitly enabled.
    DEMO_STAGE4_PASSWORD: str = os.getenv("DEMO_STAGE4_PASSWORD", "")

    # --- AI Engine (configurable LLM API) ---
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gemini-2.5-flash")
    LLM_MAX_RETRIES: int = int(os.getenv("LLM_MAX_RETRIES", "2"))

    # --- CORS ---
    CORS_ORIGINS: List[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]


settings = Settings()

if not settings.SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY environment variable is required. "
        "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
    )
