"""Base collector interface that all source collectors implement."""

from __future__ import annotations

import abc
import logging
from dataclasses import dataclass

from iran_intel.storage.models import SourceType


@dataclass
class CollectedItem:
    """A single piece of raw content collected from any source."""

    source_type: SourceType
    source_name: str
    content: str
    author: str | None = None
    source_url: str | None = None
    language: str | None = None


class BaseCollector(abc.ABC):
    """Interface for all data source collectors."""

    def __init__(self, name: str, source_type: SourceType) -> None:
        self.name = name
        self.source_type = source_type
        self.logger = logging.getLogger(f"collector.{name}")

    @abc.abstractmethod
    async def collect(self, sources: list[str]) -> list[CollectedItem]:
        """Collect items from the configured sources. Returns list of collected items."""
        ...

    @abc.abstractmethod
    async def is_available(self) -> bool:
        """Check if this collector is properly configured and reachable."""
        ...
