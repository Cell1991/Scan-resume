"""Shared MongoDB connection helper for Python API (Single Source of Truth with Gateway)."""

from __future__ import annotations

from functools import lru_cache
from urllib.parse import urlparse

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from app.core.config import get_settings

_indexes_ready = False


def _db_name_from_uri(uri: str) -> str:
    parsed = urlparse(uri)
    name = (parsed.path or "").lstrip("/").split("/")[0]
    return name or "iscan"


@lru_cache(maxsize=1)
def get_mongo_client() -> MongoClient:
    settings = get_settings()
    return MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=3000)


def get_db() -> Database:
    """Return the shared MongoDB database (`iscan` by default) with indexes ensured."""
    global _indexes_ready
    settings = get_settings()
    client = get_mongo_client()
    db = client[_db_name_from_uri(settings.mongodb_uri)]
    if not _indexes_ready:
        _ensure_indexes(db)
        _indexes_ready = True
    return db


def _ensure_indexes(db: Database) -> None:
    try:
        db["job_criteria"].create_index([("profileId", ASCENDING)], unique=True)
        db["job_criteria"].create_index([("jobTitle", ASCENDING)])
        db["job_criteria"].create_index([("category", ASCENDING)])
        db["job_criteria"].create_index([("isCustom", ASCENDING)])
        db["scans"].create_index([("email", ASCENDING), ("created_at", DESCENDING)])
    except Exception:
        # Don't crash on import/startup if MongoDB is temporarily unreachable
        pass


def close_mongo_client() -> None:
    global _indexes_ready
    if get_mongo_client.cache_info().currsize > 0:
        try:
            get_mongo_client().close()
        except Exception:
            pass
        get_mongo_client.cache_clear()
    _indexes_ready = False
