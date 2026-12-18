"""Pytest fixtures: isolate every test with an in-memory mongomock database."""

from __future__ import annotations

import mongomock
import pytest

from app.core import config, database
from app.services.jobs import company_catalog


@pytest.fixture(autouse=True)
def isolated_mongo_db(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JOB_SCORE_ENABLED", "false")
    config.get_settings.cache_clear()
    mock_client = mongomock.MongoClient()
    database._indexes_ready = False
    company_catalog._invalidate_cache()
    monkeypatch.setattr(database, "get_mongo_client", lambda: mock_client)
    yield mock_client
    company_catalog._invalidate_cache()
    database._indexes_ready = False
    config.get_settings.cache_clear()
    mock_client.close()
