"""Scheduled purge of expired provider read-cache rows."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from app.db.base import get_sessionmaker
from app.db.repositories import purge_expired_playlist_cache
from app.settings import get_settings

logger = logging.getLogger(__name__)


async def cleanup_expired_playlist_cache(ctx: dict) -> int:
    cutoff = datetime.now(UTC) - timedelta(seconds=get_settings().spotify_cache_ttl_s)
    async with get_sessionmaker()() as session:
        deleted = await purge_expired_playlist_cache(session, older_than=cutoff)
    if deleted:
        logger.info("purged expired playlist cache rows count=%s", deleted)
    return deleted
