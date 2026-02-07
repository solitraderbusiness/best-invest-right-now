"""Telegram notification system.

Sends formatted alerts to the admin when high-quality signals are detected.
"""

from __future__ import annotations

import logging

from telegram import Bot
from telegram.constants import ParseMode

from iran_intel.storage.models import AnalyzedSignal

logger = logging.getLogger(__name__)

# Maximum Telegram message length
MAX_MESSAGE_LENGTH = 4096


def format_signal_alert(signal: AnalyzedSignal) -> str:
    """Format an analyzed signal into a readable Telegram notification."""
    impact_emoji = {
        "high": "🔴",
        "medium": "🟡",
        "low": "🟢",
    }

    alert_emoji = {
        "opportunity": "💰",
        "risk": "⚠️",
        "trend": "📊",
    }

    signal_label = {
        "short_term_trade": "Short-Term Trade",
        "medium_term_investment": "Medium-Term Investment",
        "long_term_strategic": "Long-Term Strategic",
    }

    impact = impact_emoji.get(signal.impact_level, "⚪")
    alert = alert_emoji.get(signal.alert_type, "📌")

    msg = (
        f"{alert} <b>ALERT: {signal.alert_type.upper()}</b> {impact}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>Impact:</b> {signal.impact_level.upper()}\n"
        f"<b>Type:</b> {signal_label.get(signal.signal_type, signal.signal_type)}\n"
        f"<b>Credibility:</b> {signal.credibility_score:.0%}\n\n"
        f"<b>Summary:</b>\n{signal.summary}\n\n"
        f"<b>Why It Matters:</b>\n{signal.why_it_matters}\n\n"
        f"<b>Possible Actions:</b>\n{signal.possible_actions}\n\n"
        f"<b>Sectors:</b> {signal.sectors}\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )
    return msg[:MAX_MESSAGE_LENGTH]


def format_opportunity_alert(opp: dict) -> str:
    """Format a creative opportunity into a Telegram notification."""
    confidence = opp.get("confidence", 0)
    msg = (
        f"💡 <b>OPPORTUNITY DETECTED</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>{opp.get('title', 'Untitled')}</b>\n\n"
        f"<b>Thesis:</b>\n{opp.get('thesis', 'N/A')}\n\n"
        f"<b>Time Horizon:</b> {opp.get('time_horizon', 'N/A')}\n"
        f"<b>Confidence:</b> {confidence:.0%}\n\n"
        f"<b>Trigger Signals:</b>\n"
    )
    for trigger in opp.get("trigger_signals", []):
        msg += f"  • {trigger}\n"
    msg += (
        f"\n<b>Risks:</b>\n{opp.get('risks', 'N/A')}\n\n"
        f"<b>Action Steps:</b>\n{opp.get('action_steps', 'N/A')}\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )
    return msg[:MAX_MESSAGE_LENGTH]


class TelegramNotifier:
    """Sends notifications to the admin via Telegram bot."""

    def __init__(self, bot_token: str, admin_chat_id: str) -> None:
        self.bot = Bot(token=bot_token)
        self.admin_chat_id = admin_chat_id

    async def send_signal_alert(self, signal: AnalyzedSignal) -> bool:
        """Send a formatted signal alert to the admin."""
        try:
            msg = format_signal_alert(signal)
            await self.bot.send_message(
                chat_id=self.admin_chat_id,
                text=msg,
                parse_mode=ParseMode.HTML,
            )
            logger.info(f"Sent signal alert: {signal.summary[:50]}...")
            return True
        except Exception as e:
            logger.error(f"Failed to send signal alert: {e}")
            return False

    async def send_opportunity_alert(self, opportunity: dict) -> bool:
        """Send a creative opportunity alert to the admin."""
        try:
            msg = format_opportunity_alert(opportunity)
            await self.bot.send_message(
                chat_id=self.admin_chat_id,
                text=msg,
                parse_mode=ParseMode.HTML,
            )
            logger.info(f"Sent opportunity: {opportunity.get('title', 'N/A')}")
            return True
        except Exception as e:
            logger.error(f"Failed to send opportunity alert: {e}")
            return False

    async def send_text(self, text: str) -> bool:
        """Send a plain text message to the admin."""
        try:
            await self.bot.send_message(
                chat_id=self.admin_chat_id,
                text=text[:MAX_MESSAGE_LENGTH],
                parse_mode=ParseMode.HTML,
            )
            return True
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
            return False
