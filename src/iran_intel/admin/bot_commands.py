"""Telegram bot command handlers for admin control.

Allows the admin to:
- Add/remove sources
- Change alert sensitivity
- Ask freeform questions about Iranian markets
- View bot status and recent signals
"""

from __future__ import annotations

import json
import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from iran_intel.analysis.signal_analyzer import SignalAnalyzer
from iran_intel.config import AlertSensitivity, Settings
from iran_intel.storage.database import Database
from iran_intel.storage.models import SourceType

logger = logging.getLogger(__name__)


class AdminBot:
    """Telegram bot for admin control of the intelligence agent."""

    def __init__(
        self,
        settings: Settings,
        database: Database,
        analyzer: SignalAnalyzer | None = None,
    ) -> None:
        self.settings = settings
        self.db = database
        self.analyzer = analyzer
        self.app: Application | None = None

    def build_app(self) -> Application:
        """Build and return the Telegram bot application."""
        self.app = (
            Application.builder()
            .token(self.settings.telegram_bot_token)
            .build()
        )

        # Register command handlers
        self.app.add_handler(CommandHandler("start", self._cmd_start))
        self.app.add_handler(CommandHandler("status", self._cmd_status))
        self.app.add_handler(CommandHandler("sources", self._cmd_sources))
        self.app.add_handler(CommandHandler("add", self._cmd_add_source))
        self.app.add_handler(CommandHandler("remove", self._cmd_remove_source))
        self.app.add_handler(CommandHandler("sensitivity", self._cmd_sensitivity))
        self.app.add_handler(CommandHandler("recent", self._cmd_recent))
        self.app.add_handler(CommandHandler("help", self._cmd_help))

        # Freeform question handler (any text that isn't a command)
        self.app.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self._handle_question)
        )

        return self.app

    def _is_admin(self, update: Update) -> bool:
        """Check if the message is from the authorized admin."""
        if not update.effective_chat:
            return False
        return str(update.effective_chat.id) == self.settings.telegram_admin_chat_id

    async def _cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_admin(update):
            return
        await update.message.reply_text(
            "🤖 <b>Iran Investment Intelligence Agent</b>\n\n"
            "I'm your autonomous investment intelligence bot.\n"
            "I continuously scan Twitter, Telegram, news sites, and RSS feeds "
            "for signals relevant to investment in Iran.\n\n"
            "Use /help to see available commands.",
            parse_mode="HTML",
        )

    async def _cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_admin(update):
            return
        await update.message.reply_text(
            "<b>Available Commands:</b>\n\n"
            "/status — Bot status and statistics\n"
            "/sources — List active monitored sources\n"
            "/add &lt;type&gt; &lt;identifier&gt; &lt;name&gt; — Add a source\n"
            "  Types: twitter, telegram, news, rss\n"
            "  Example: /add twitter elikiamehr Eli Kiamehr\n"
            "/remove &lt;identifier&gt; — Deactivate a source\n"
            "/sensitivity &lt;low|medium|high&gt; — Set alert sensitivity\n"
            "/recent — Show recent analyzed signals\n\n"
            "<b>Freeform Questions:</b>\n"
            "Just type any question and I'll answer using my intelligence:\n"
            "  • What is happening with agriculture in Iran?\n"
            "  • Where is smart money moving?\n"
            "  • What are the biggest risks next month?",
            parse_mode="HTML",
        )

    async def _cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_admin(update):
            return
        stats = await self.db.get_signal_stats()
        await update.message.reply_text(
            f"📊 <b>Bot Status</b>\n\n"
            f"Raw signals collected: {stats['total_raw_signals']}\n"
            f"Analyzed signals: {stats['total_analyzed_signals']}\n"
            f"Active sources: {stats['active_sources']}\n"
            f"Alert sensitivity: {self.settings.alert_sensitivity.value}\n"
            f"Scan intervals:\n"
            f"  Twitter: every {self.settings.scan_interval_twitter} min\n"
            f"  Telegram: every {self.settings.scan_interval_telegram} min\n"
            f"  News: every {self.settings.scan_interval_news} min\n"
            f"  RSS: every {self.settings.scan_interval_rss} min",
            parse_mode="HTML",
        )

    async def _cmd_sources(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_admin(update):
            return
        sources = await self.db.get_active_sources()
        if not sources:
            await update.message.reply_text("No active sources configured yet.")
            return

        lines = ["<b>Active Sources:</b>\n"]
        for src in sources:
            lines.append(
                f"• [{src.source_type}] <code>{src.identifier}</code> — {src.display_name}"
            )
        await update.message.reply_text("\n".join(lines), parse_mode="HTML")

    async def _cmd_add_source(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        if not self._is_admin(update):
            return
        args = context.args or []
        if len(args) < 3:
            await update.message.reply_text(
                "Usage: /add <type> <identifier> <display_name>\n"
                "Types: twitter, telegram, news, rss\n"
                "Example: /add twitter PeterSchiff Peter Schiff"
            )
            return

        source_type_str = args[0].lower()
        identifier = args[1]
        display_name = " ".join(args[2:])

        type_map = {
            "twitter": SourceType.TWITTER,
            "telegram": SourceType.TELEGRAM,
            "news": SourceType.NEWS,
            "rss": SourceType.RSS,
        }
        source_type = type_map.get(source_type_str)
        if not source_type:
            await update.message.reply_text(f"Unknown type: {source_type_str}")
            return

        try:
            await self.db.add_source(source_type, identifier, display_name)
            await update.message.reply_text(
                f"✅ Added: [{source_type_str}] {identifier} — {display_name}"
            )
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {e}")

    async def _cmd_remove_source(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        if not self._is_admin(update):
            return
        args = context.args or []
        if not args:
            await update.message.reply_text("Usage: /remove <identifier>")
            return

        identifier = args[0]
        removed = await self.db.remove_source(identifier)
        if removed:
            await update.message.reply_text(f"✅ Deactivated source: {identifier}")
        else:
            await update.message.reply_text(f"❌ Source not found: {identifier}")

    async def _cmd_sensitivity(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        if not self._is_admin(update):
            return
        args = context.args or []
        if not args or args[0] not in ("low", "medium", "high"):
            await update.message.reply_text(
                f"Current sensitivity: {self.settings.alert_sensitivity.value}\n"
                f"Usage: /sensitivity <low|medium|high>"
            )
            return

        self.settings.alert_sensitivity = AlertSensitivity(args[0])
        await update.message.reply_text(
            f"✅ Alert sensitivity changed to: {args[0]}"
        )

    async def _cmd_recent(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_admin(update):
            return
        signals = await self.db.get_recent_analyzed(limit=5)
        if not signals:
            await update.message.reply_text("No analyzed signals yet.")
            return

        for sig in signals:
            impact_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(
                sig.impact_level, "⚪"
            )
            msg = (
                f"{impact_emoji} <b>{sig.alert_type.upper()}</b> | "
                f"{sig.impact_level} impact\n"
                f"{sig.summary}\n"
                f"<i>{sig.analyzed_at.strftime('%Y-%m-%d %H:%M')}</i>"
            )
            await update.message.reply_text(msg, parse_mode="HTML")

    async def _handle_question(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Handle freeform questions from the admin."""
        if not self._is_admin(update):
            return
        if not self.analyzer:
            await update.message.reply_text(
                "AI analysis is not configured (missing OpenAI API key)."
            )
            return

        question = update.message.text
        await update.message.reply_text("🔍 Analyzing... please wait.")

        # Build context from recent signals
        recent = await self.db.get_recent_analyzed(limit=20)
        context_lines = []
        for sig in recent:
            context_lines.append(
                f"[{sig.alert_type}/{sig.impact_level}] {sig.summary}"
            )
        context_str = "\n".join(context_lines)

        answer = await self.analyzer.answer_question(question, context_str)
        await update.message.reply_text(answer, parse_mode="HTML")
