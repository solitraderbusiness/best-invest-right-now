"""Telegram channel collector using Telethon (client API).

Monitors public and joined channels for Iran-related investment signals.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from iran_intel.collectors.base import BaseCollector, CollectedItem
from iran_intel.storage.models import SourceType

logger = logging.getLogger(__name__)


class TelegramCollector(BaseCollector):
    """Collects messages from Telegram channels via Telethon client API."""

    def __init__(self, api_id: int, api_hash: str, phone: str, session_dir: str = "data") -> None:
        super().__init__("telegram", SourceType.TELEGRAM)
        self.api_id = api_id
        self.api_hash = api_hash
        self.phone = phone
        self.session_dir = session_dir
        self._client = None

    def _get_client(self):
        """Lazy-init the Telethon client."""
        if self._client is None:
            from telethon import TelegramClient

            self._client = TelegramClient(
                f"{self.session_dir}/telegram_session",
                self.api_id,
                self.api_hash,
            )
        return self._client

    async def is_available(self) -> bool:
        if not (self.api_id and self.api_hash and self.phone):
            return False
        try:
            client = self._get_client()
            await client.connect()
            if not await client.is_user_authorized():
                logger.info(
                    "Telegram client not authorized. Run the auth flow manually first "
                    "(python -m iran_intel.scripts.telegram_auth)."
                )
                return False
            return True
        except Exception as e:
            logger.warning(f"Telegram client check failed: {e}")
            return False

    async def collect(self, sources: list[str]) -> list[CollectedItem]:
        """Collect recent messages from specified Telegram channels.

        `sources` should be channel usernames or invite links.
        """
        items: list[CollectedItem] = []
        client = self._get_client()

        try:
            await client.connect()
            if not await client.is_user_authorized():
                logger.error("Telegram client not authorized.")
                return items

            since = datetime.now(timezone.utc) - timedelta(hours=1)

            for channel_id in sources:
                try:
                    entity = await client.get_entity(channel_id)
                    async for message in client.iter_messages(
                        entity, limit=20, offset_date=None
                    ):
                        if message.date and message.date < since:
                            break
                        if not message.text:
                            continue
                        items.append(
                            CollectedItem(
                                source_type=SourceType.TELEGRAM,
                                source_name=str(channel_id),
                                content=message.text,
                                author=getattr(entity, "title", str(channel_id)),
                                source_url=None,
                                language=_detect_language(message.text),
                            )
                        )
                except Exception as e:
                    logger.error(f"Error reading Telegram channel {channel_id}: {e}")

        except Exception as e:
            logger.error(f"Telegram connection error: {e}")
        finally:
            await client.disconnect()

        logger.info(f"Telegram collector gathered {len(items)} items.")
        return items


def _detect_language(text: str) -> str:
    """Simple heuristic: if text contains Persian characters, mark as 'fa'."""
    for ch in text:
        if "\u0600" <= ch <= "\u06FF":
            return "fa"
    return "en"
