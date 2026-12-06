import secrets
from functools import lru_cache
from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.database import get_db
from backend.core.config import get_settings
from backend.services.crop_manager import CropManager
from backend.services.rag_service import get_rag_service, RAGService


async def get_session(db: AsyncSession = Depends(get_db)) -> AsyncSession:
    return db


@lru_cache(maxsize=1)
def get_crop_manager() -> CropManager:
    settings = get_settings()
    return CropManager(crops_dir=settings.CROPS_DIRECTORY)


def get_rag() -> RAGService:
    return get_rag_service()


def _matches(supplied: str | None, *expected: str) -> bool:
    return bool(supplied) and any(e and secrets.compare_digest(supplied, e) for e in expected)


def require_app_key(x_api_key: str | None = Header(default=None)) -> None:
    """Dashboard/app routes. Open when APP_API_KEY is unset (local development)."""
    s = get_settings()
    if s.APP_API_KEY and not _matches(x_api_key, s.APP_API_KEY):
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key.")


def require_device_key(x_api_key: str | None = Header(default=None)) -> None:
    """ESP32 ingest routes. Accepts the device key (or the app key). Open when neither is set."""
    s = get_settings()
    if (s.DEVICE_API_KEY or s.APP_API_KEY) and not _matches(x_api_key, s.DEVICE_API_KEY, s.APP_API_KEY):
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key.")
