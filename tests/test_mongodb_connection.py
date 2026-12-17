from unittest.mock import MagicMock, Mock

import pytest

from app.core.config import settings
from app.database import mongodb


@pytest.mark.anyio
async def test_mongo_connection_uses_configured_pool_limit(monkeypatch):
    client = MagicMock()
    client_factory = Mock(return_value=client)
    monkeypatch.setattr(mongodb, "AsyncIOMotorClient", client_factory)
    monkeypatch.setattr(mongodb.mongodb, "client", None)
    monkeypatch.setattr(mongodb.mongodb, "db", None)

    await mongodb.connect_to_mongo()

    client_factory.assert_called_once_with(
        settings.MONGO_URI,
        maxPoolSize=settings.MONGO_MAX_POOL_SIZE,
    )
    assert mongodb.mongodb.client is client
    assert mongodb.mongodb.db is client[settings.MONGO_DB_NAME]
