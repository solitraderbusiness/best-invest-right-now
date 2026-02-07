"""SQLAlchemy models for persistent storage."""

from __future__ import annotations

import datetime
from enum import Enum as PyEnum

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ImpactLevel(str, PyEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class SignalType(str, PyEnum):
    SHORT_TERM_TRADE = "short_term_trade"
    MEDIUM_TERM_INVESTMENT = "medium_term_investment"
    LONG_TERM_STRATEGIC = "long_term_strategic"


class AlertType(str, PyEnum):
    OPPORTUNITY = "opportunity"
    RISK = "risk"
    TREND = "trend"


class SourceType(str, PyEnum):
    TWITTER = "twitter"
    TELEGRAM = "telegram"
    NEWS = "news"
    RSS = "rss"
    WEB = "web"


class RawSignal(Base):
    """Raw data collected from any source before analysis."""

    __tablename__ = "raw_signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_type: Mapped[str] = mapped_column(Enum(SourceType), nullable=False)
    source_name: Mapped[str] = mapped_column(String(500), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str | None] = mapped_column(String(500), nullable=True)
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    collected_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class AnalyzedSignal(Base):
    """Signals that passed through the AI analysis layer."""

    __tablename__ = "analyzed_signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    raw_signal_id: Mapped[int] = mapped_column(Integer, nullable=False)
    alert_type: Mapped[str] = mapped_column(Enum(AlertType), nullable=False)
    impact_level: Mapped[str] = mapped_column(Enum(ImpactLevel), nullable=False)
    signal_type: Mapped[str] = mapped_column(Enum(SignalType), nullable=False)
    credibility_score: Mapped[float] = mapped_column(Float, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    why_it_matters: Mapped[str] = mapped_column(Text, nullable=False)
    possible_actions: Mapped[str] = mapped_column(Text, nullable=False)
    sectors: Mapped[str] = mapped_column(Text, nullable=False)  # JSON list of sectors
    notified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    analyzed_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )


class MonitoredSource(Base):
    """Sources the bot is actively monitoring — admin can add/remove."""

    __tablename__ = "monitored_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_type: Mapped[str] = mapped_column(Enum(SourceType), nullable=False)
    identifier: Mapped[str] = mapped_column(String(1000), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str | None] = mapped_column(String(200), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    added_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )


class DiscoveredSource(Base):
    """Sources the bot discovers autonomously and proposes for monitoring."""

    __tablename__ = "discovered_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_type: Mapped[str] = mapped_column(Enum(SourceType), nullable=False)
    identifier: Mapped[str] = mapped_column(String(1000), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(500), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    approved: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # None = pending
    discovered_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
