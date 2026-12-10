from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api import playlists
from app.core.models import Track
from app.db import models as orm
from app.db.base import Base
from app.db.repositories import purge_expired_playlist_cache
from app.jobs import snapshot as snapshot_job
from app.settings import get_settings
from app.snapshots import bundle
from app.snapshots.bundle import SnapshotStorage
from app.snapshots.service import purge_spotify_snapshots

NOW = datetime(2026, 12, 10, 12, tzinfo=UTC)


@pytest.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


def _snapshot(
    storage: SnapshotStorage,
    *,
    providers: list[str],
    age: timedelta,
    status: str = "complete",
) -> orm.LibrarySnapshot:
    snapshot_id = str(uuid.uuid4())
    archive_name = f"{uuid.uuid4()}.opb"
    storage.archive_path(archive_name).write_bytes(b"synthetic")
    return orm.LibrarySnapshot(
        id=snapshot_id,
        user_id="local",
        bundle_id=snapshot_id,
        library_id="library",
        source_providers=providers,
        source_labels=["Synthetic"],
        status=status,
        archive_name=archive_name,
        size_bytes=9,
        created_at=NOW - age,
    )


async def _remaining_ids(session) -> set[str]:
    return set((await session.scalars(select(orm.LibrarySnapshot.id))).all())


@pytest.mark.asyncio
async def test_purge_deletes_only_expired_finished_spotify_snapshots(
    session, tmp_path: Path
) -> None:
    storage = SnapshotStorage(tmp_path)
    expired = _snapshot(storage, providers=["spotify", "tidal"], age=timedelta(hours=2))
    fresh = _snapshot(storage, providers=["spotify"], age=timedelta(minutes=10))
    running = _snapshot(storage, providers=["spotify"], age=timedelta(hours=2), status="running")
    other = _snapshot(storage, providers=["tidal"], age=timedelta(days=30))
    session.add_all([expired, fresh, running, other])
    await session.commit()

    result = await purge_spotify_snapshots(session, storage=storage, max_age_s=3600, now=NOW)

    assert result.deleted_count == 1
    assert await _remaining_ids(session) == {fresh.id, running.id, other.id}
    assert not storage.archive_path(expired.archive_name).exists()
    assert storage.archive_path(fresh.archive_name).exists()


@pytest.mark.asyncio
async def test_shutdown_purge_deletes_every_finished_spotify_snapshot(
    session, tmp_path: Path
) -> None:
    storage = SnapshotStorage(tmp_path)
    fresh = _snapshot(storage, providers=["spotify"], age=timedelta(seconds=1))
    other = _snapshot(storage, providers=["ytmusic"], age=timedelta(seconds=1))
    session.add_all([fresh, other])
    await session.commit()

    result = await purge_spotify_snapshots(session, storage=storage, max_age_s=None, now=NOW)

    assert result.deleted_count == 1
    assert await _remaining_ids(session) == {other.id}


@pytest.mark.asyncio
async def test_shutdown_purge_can_be_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        snapshot_job,
        "get_settings",
        lambda: get_settings().model_copy(update={"spotify_snapshot_delete_on_shutdown": False}),
    )

    def fail() -> None:
        raise AssertionError("shutdown purge must not open a session when disabled")

    monkeypatch.setattr(snapshot_job, "get_sessionmaker", fail)

    assert await snapshot_job.purge_spotify_snapshots_on_shutdown() == 0


def test_snapshot_tracks_drop_spotify_specific_metadata() -> None:
    track = Track(
        id="1",
        title="Song",
        artist="Artist",
        metadata={
            "spotify_album_id": "album-1",
            "spotify_popularity": 42,
            "tidal_popularity": 7,
        },
    )

    assert bundle._snapshot_track(track).metadata == {"tidal_popularity": 7}


def test_legacy_snapshot_tracks_are_accepted_and_stripped_on_read() -> None:
    legacy = Track(
        id="1",
        title="Song",
        artist="Artist",
        metadata={"spotify_album_id": "album-1", "spotify_popularity": 42},
    )

    bundle._assert_snapshot_track_safe(legacy)
    assert bundle._without_legacy_metadata(legacy).metadata == {}


def test_cache_freshness_uses_configured_ttl() -> None:
    ttl = get_settings().spotify_cache_ttl_s
    assert playlists._cache_is_fresh(NOW - timedelta(seconds=ttl - 1), now=NOW)
    assert not playlists._cache_is_fresh(NOW - timedelta(seconds=ttl + 1), now=NOW)
    assert not playlists._cache_is_fresh(None, now=NOW)
    assert playlists._cache_is_fresh((NOW - timedelta(seconds=1)).replace(tzinfo=None), now=NOW)


@pytest.mark.asyncio
async def test_purge_expired_playlist_cache_removes_only_old_rows(session) -> None:
    session.add(
        orm.ProviderAccount(
            id="account", user_id="local", provider="spotify", provider_user_id="synthetic"
        )
    )
    for playlist_id, age in (("old", timedelta(days=2)), ("new", timedelta(minutes=5))):
        session.add_all(
            [
                orm.CachedPlaylistRef(
                    user_id="local",
                    provider="spotify",
                    account_id="account",
                    playlist_id=playlist_id,
                    name=playlist_id,
                    updated_at=NOW - age,
                ),
                orm.CachedPlaylistTracks(
                    user_id="local",
                    provider="spotify",
                    account_id="account",
                    playlist_id=playlist_id,
                    name=playlist_id,
                    tracks=[],
                    updated_at=NOW - age,
                ),
            ]
        )
    await session.commit()

    deleted = await purge_expired_playlist_cache(session, older_than=NOW - timedelta(days=1))

    assert deleted == 2
    refs = (await session.scalars(select(orm.CachedPlaylistRef.playlist_id))).all()
    tracks = (await session.scalars(select(orm.CachedPlaylistTracks.playlist_id))).all()
    assert refs == ["new"]
    assert tracks == ["new"]
