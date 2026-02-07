"""Database session management and initialization."""

from __future__ import annotations

import hashlib
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from iran_intel.storage.models import (
    AnalyzedSignal,
    Base,
    MonitoredSource,
    RawSignal,
    SourceType,
)


class Database:
    def __init__(self, database_url: str) -> None:
        self.engine = create_async_engine(database_url, echo=False)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def init_db(self) -> None:
        """Create all tables if they don't exist."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def close(self) -> None:
        await self.engine.dispose()

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession, None]:
        async with self.session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    # ----- Raw Signal Operations -----

    async def store_raw_signal(
        self,
        source_type: SourceType,
        source_name: str,
        content: str,
        author: str | None = None,
        source_url: str | None = None,
        language: str | None = None,
    ) -> RawSignal | None:
        """Store a raw signal. Returns None if duplicate (same content_hash)."""
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        async with self.session() as session:
            existing = await session.execute(
                select(RawSignal).where(RawSignal.content_hash == content_hash)
            )
            if existing.scalar_one_or_none():
                return None  # duplicate

            signal = RawSignal(
                source_type=source_type,
                source_name=source_name,
                source_url=source_url,
                content=content,
                author=author,
                language=language,
                content_hash=content_hash,
            )
            session.add(signal)
            await session.flush()
            return signal

    async def get_unprocessed_signals(self, limit: int = 50) -> list[RawSignal]:
        async with self.session() as session:
            result = await session.execute(
                select(RawSignal)
                .where(RawSignal.processed == False)  # noqa: E712
                .order_by(RawSignal.collected_at.asc())
                .limit(limit)
            )
            return list(result.scalars().all())

    async def mark_signal_processed(self, signal_id: int) -> None:
        async with self.session() as session:
            signal = await session.get(RawSignal, signal_id)
            if signal:
                signal.processed = True

    # ----- Analyzed Signal Operations -----

    async def store_analyzed_signal(self, analyzed: AnalyzedSignal) -> None:
        async with self.session() as session:
            session.add(analyzed)

    async def get_unnotified_signals(self) -> list[AnalyzedSignal]:
        async with self.session() as session:
            result = await session.execute(
                select(AnalyzedSignal)
                .where(AnalyzedSignal.notified == False)  # noqa: E712
                .order_by(AnalyzedSignal.analyzed_at.asc())
            )
            return list(result.scalars().all())

    async def mark_signal_notified(self, signal_id: int) -> None:
        async with self.session() as session:
            signal = await session.get(AnalyzedSignal, signal_id)
            if signal:
                signal.notified = True

    async def get_recent_analyzed(self, limit: int = 20) -> list[AnalyzedSignal]:
        async with self.session() as session:
            result = await session.execute(
                select(AnalyzedSignal)
                .order_by(AnalyzedSignal.analyzed_at.desc())
                .limit(limit)
            )
            return list(result.scalars().all())

    # ----- Monitored Sources -----

    async def get_active_sources(
        self, source_type: SourceType | None = None
    ) -> list[MonitoredSource]:
        async with self.session() as session:
            query = select(MonitoredSource).where(MonitoredSource.active == True)  # noqa: E712
            if source_type:
                query = query.where(MonitoredSource.source_type == source_type)
            result = await session.execute(query)
            return list(result.scalars().all())

    async def add_source(
        self,
        source_type: SourceType,
        identifier: str,
        display_name: str,
        category: str | None = None,
    ) -> MonitoredSource:
        async with self.session() as session:
            source = MonitoredSource(
                source_type=source_type,
                identifier=identifier,
                display_name=display_name,
                category=category,
            )
            session.add(source)
            await session.flush()
            return source

    async def remove_source(self, identifier: str) -> bool:
        async with self.session() as session:
            result = await session.execute(
                select(MonitoredSource).where(MonitoredSource.identifier == identifier)
            )
            source = result.scalar_one_or_none()
            if source:
                source.active = False
                return True
            return False

    async def get_signal_stats(self) -> dict:
        """Get basic stats for admin dashboard."""
        async with self.session() as session:
            total_raw = (await session.execute(select(RawSignal))).scalars().all()
            total_analyzed = (await session.execute(select(AnalyzedSignal))).scalars().all()
            active_sources = (
                await session.execute(
                    select(MonitoredSource).where(MonitoredSource.active == True)  # noqa: E712
                )
            ).scalars().all()
            return {
                "total_raw_signals": len(total_raw),
                "total_analyzed_signals": len(total_analyzed),
                "active_sources": len(active_sources),
            }
