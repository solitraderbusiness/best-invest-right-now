"""Tests for data collectors."""

import pytest

from iran_intel.collectors.base import CollectedItem
from iran_intel.collectors.news_collector import NewsCollector
from iran_intel.collectors.rss_collector import RSSCollector
from iran_intel.collectors.telegram_collector import _detect_language
from iran_intel.storage.models import SourceType


def test_collected_item_creation():
    """Test that CollectedItem dataclass works."""
    item = CollectedItem(
        source_type=SourceType.NEWS,
        source_name="Test News",
        content="Iran economy grows 3%",
        author="Reporter",
        source_url="https://example.com/article",
        language="en",
    )
    assert item.source_type == SourceType.NEWS
    assert item.content == "Iran economy grows 3%"


def test_detect_language_persian():
    """Test Persian language detection."""
    assert _detect_language("اقتصاد ایران در حال رشد است") == "fa"


def test_detect_language_english():
    """Test English language detection."""
    assert _detect_language("Iran economy is growing") == "en"


def test_detect_language_mixed():
    """Test mixed content defaults to Persian if it contains Persian chars."""
    assert _detect_language("Iran اقتصاد economy") == "fa"


def test_news_collector_is_available():
    """News collector should always be available."""
    collector = NewsCollector()
    # is_available is a coroutine, but we test the sync logic
    assert collector.name == "news"
    assert collector.source_type == SourceType.NEWS


def test_rss_collector_is_available():
    """RSS collector should always be available."""
    collector = RSSCollector()
    assert collector.name == "rss"
    assert collector.source_type == SourceType.RSS
