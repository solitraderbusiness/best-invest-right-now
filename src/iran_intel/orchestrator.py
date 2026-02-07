"""Main orchestrator — the brain that runs 24/7.

Coordinates:
1. Scheduled collection from all sources
2. AI analysis of raw signals
3. Creative opportunity detection
4. Notification delivery
5. Telegram bot for admin commands
"""

from __future__ import annotations

import asyncio
import json
import logging
import signal
import sys

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from iran_intel.analysis.opportunity_detector import OpportunityDetector
from iran_intel.analysis.signal_analyzer import SignalAnalyzer
from iran_intel.collectors.news_collector import NewsCollector
from iran_intel.collectors.rss_collector import RSSCollector
from iran_intel.collectors.telegram_collector import TelegramCollector
from iran_intel.collectors.twitter_collector import TwitterCollector
from iran_intel.config import Settings, load_settings
from iran_intel.notifications.telegram_notifier import TelegramNotifier
from iran_intel.storage.database import Database
from iran_intel.storage.models import AnalyzedSignal, SourceType

logger = logging.getLogger(__name__)


class Orchestrator:
    """Main orchestrator that coordinates all subsystems."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.db = Database(settings.database_url)
        self.scheduler = AsyncIOScheduler()

        # Collectors
        self.twitter: TwitterCollector | None = None
        self.telegram: TelegramCollector | None = None
        self.news = NewsCollector()
        self.rss = RSSCollector()

        # Analysis
        self.analyzer: SignalAnalyzer | None = None
        self.opportunity_detector: OpportunityDetector | None = None

        # Notifications
        self.notifier: TelegramNotifier | None = None

        # Admin bot
        self.admin_bot = None

    async def initialize(self) -> None:
        """Initialize all subsystems."""
        logger.info("Initializing Iran Investment Intelligence Agent...")

        # Database
        await self.db.init_db()
        logger.info("Database initialized.")

        # Seed default sources if empty
        await self._seed_default_sources()

        # Twitter
        if self.settings.is_twitter_configured():
            self.twitter = TwitterCollector(self.settings.twitter_bearer_token)
            if await self.twitter.is_available():
                logger.info("Twitter collector: ACTIVE")
            else:
                logger.warning("Twitter collector: configured but not reachable")
                self.twitter = None
        else:
            logger.info("Twitter collector: SKIPPED (not configured)")

        # Telegram channel monitoring
        if self.settings.is_telegram_client_configured():
            self.telegram = TelegramCollector(
                api_id=self.settings.telegram_api_id,
                api_hash=self.settings.telegram_api_hash,
                phone=self.settings.telegram_phone,
                session_dir=str(self.settings.data_dir),
            )
            if await self.telegram.is_available():
                logger.info("Telegram collector: ACTIVE")
            else:
                logger.warning("Telegram collector: configured but not authorized")
                self.telegram = None
        else:
            logger.info("Telegram collector: SKIPPED (not configured)")

        # News + RSS are always available
        logger.info("News collector: ACTIVE")
        logger.info("RSS collector: ACTIVE")

        # OpenAI analysis
        if self.settings.is_openai_configured():
            self.analyzer = SignalAnalyzer(
                api_key=self.settings.openai_api_key,
                model=self.settings.openai_model,
            )
            self.opportunity_detector = OpportunityDetector(
                api_key=self.settings.openai_api_key,
                model=self.settings.openai_model,
            )
            logger.info("AI analysis engine: ACTIVE")
        else:
            logger.warning("AI analysis: DISABLED (no OpenAI key)")

        # Telegram bot for notifications
        if self.settings.is_telegram_bot_configured():
            self.notifier = TelegramNotifier(
                bot_token=self.settings.telegram_bot_token,
                admin_chat_id=self.settings.telegram_admin_chat_id,
            )
            logger.info("Telegram notifier: ACTIVE")
        else:
            logger.info("Telegram notifier: SKIPPED (not configured)")

        logger.info("Initialization complete.")

    async def _seed_default_sources(self) -> None:
        """Add default monitored sources if the sources table is empty."""
        existing = await self.db.get_active_sources()
        if existing:
            return

        logger.info("Seeding default monitored sources...")
        default_sources = [
            # Twitter accounts — economists, analysts, macro influencers
            (SourceType.TWITTER, "PeterSchiff", "Peter Schiff", "macro"),
            (SourceType.TWITTER, "RealJimRogers", "Jim Rogers", "macro"),
            (SourceType.TWITTER, "zaborski", "Piotr Zaborski", "iran_analyst"),
            (SourceType.TWITTER, "IranIntl", "Iran International", "iran_news"),
            (SourceType.TWITTER, "baborbamdad", "Babor Bamdad", "iran_economy"),
            (SourceType.TWITTER, "faborjali", "Iran Economy Watch", "iran_economy"),
            (SourceType.TWITTER, "GoldTelegraph_", "Gold Telegraph", "commodities"),
            (SourceType.TWITTER, "OilPrice_com", "OilPrice", "commodities"),
            (SourceType.TWITTER, "business", "Bloomberg Business", "macro"),
            # Telegram channels — Iranian finance, markets, agriculture
            (SourceType.TELEGRAM, "eghtesadnews", "Eghtesad News", "iran_economy"),
            (SourceType.TELEGRAM, "boursetelegram", "Bourse Telegram", "iran_stocks"),
            (SourceType.TELEGRAM, "taborseiran", "Taborse Iran", "iran_stocks"),
            (SourceType.TELEGRAM, "agikiamehr", "Agriculture Iran", "iran_agriculture"),
            (SourceType.TELEGRAM, "iranecon", "Iran Economy Channel", "iran_economy"),
            (SourceType.TELEGRAM, "realestateirn", "Real Estate Iran", "iran_realestate"),
            (SourceType.TELEGRAM, "iranexport", "Iran Export Channel", "iran_trade"),
            # News websites
            (SourceType.NEWS, "https://www.irna.ir/service/economic", "IRNA Economy", "iran_news"),
            (SourceType.NEWS, "https://financialtribune.com/", "Financial Tribune", "iran_news"),
            (
                SourceType.NEWS,
                "https://www.al-monitor.com/iran",
                "Al-Monitor Iran",
                "iran_news",
            ),
            # RSS feeds
            (
                SourceType.RSS,
                "https://feeds.reuters.com/reuters/businessNews",
                "Reuters Business",
                "global_news",
            ),
            (
                SourceType.RSS,
                "https://oilprice.com/rss/main",
                "OilPrice RSS",
                "commodities",
            ),
        ]

        for src_type, identifier, name, category in default_sources:
            try:
                await self.db.add_source(src_type, identifier, name, category)
            except Exception as e:
                logger.warning(f"Could not seed source {identifier}: {e}")

        logger.info(f"Seeded {len(default_sources)} default sources.")

    # ------------------------------------------------------------------
    # Scheduled jobs
    # ------------------------------------------------------------------

    async def _collect_twitter(self) -> None:
        """Scheduled job: collect from Twitter."""
        if not self.twitter:
            return
        sources = await self.db.get_active_sources(SourceType.TWITTER)
        identifiers = [s.identifier for s in sources]
        if not identifiers:
            return
        items = await self.twitter.collect(identifiers)
        stored = 0
        for item in items:
            result = await self.db.store_raw_signal(
                source_type=item.source_type,
                source_name=item.source_name,
                content=item.content,
                author=item.author,
                source_url=item.source_url,
                language=item.language,
            )
            if result:
                stored += 1
        if stored:
            logger.info(f"Twitter: stored {stored} new signals.")

    async def _collect_telegram(self) -> None:
        """Scheduled job: collect from Telegram channels."""
        if not self.telegram:
            return
        sources = await self.db.get_active_sources(SourceType.TELEGRAM)
        identifiers = [s.identifier for s in sources]
        if not identifiers:
            return
        items = await self.telegram.collect(identifiers)
        stored = 0
        for item in items:
            result = await self.db.store_raw_signal(
                source_type=item.source_type,
                source_name=item.source_name,
                content=item.content,
                author=item.author,
                source_url=item.source_url,
                language=item.language,
            )
            if result:
                stored += 1
        if stored:
            logger.info(f"Telegram: stored {stored} new signals.")

    async def _collect_news(self) -> None:
        """Scheduled job: collect from news websites."""
        sources = await self.db.get_active_sources(SourceType.NEWS)
        identifiers = [s.identifier for s in sources]
        items = await self.news.collect(identifiers)
        stored = 0
        for item in items:
            result = await self.db.store_raw_signal(
                source_type=item.source_type,
                source_name=item.source_name,
                content=item.content,
                author=item.author,
                source_url=item.source_url,
                language=item.language,
            )
            if result:
                stored += 1
        if stored:
            logger.info(f"News: stored {stored} new signals.")

    async def _collect_rss(self) -> None:
        """Scheduled job: collect from RSS feeds."""
        sources = await self.db.get_active_sources(SourceType.RSS)
        identifiers = [s.identifier for s in sources]
        items = await self.rss.collect(identifiers)
        stored = 0
        for item in items:
            result = await self.db.store_raw_signal(
                source_type=item.source_type,
                source_name=item.source_name,
                content=item.content,
                author=item.author,
                source_url=item.source_url,
                language=item.language,
            )
            if result:
                stored += 1
        if stored:
            logger.info(f"RSS: stored {stored} new signals.")

    async def _run_analysis(self) -> None:
        """Scheduled job: analyze unprocessed signals."""
        if not self.analyzer:
            return

        signals = await self.db.get_unprocessed_signals(limit=30)
        if not signals:
            return

        logger.info(f"Analyzing {len(signals)} unprocessed signals...")

        # Prepare batch for analysis
        batch = [
            {
                "id": s.id,
                "content": s.content,
                "source_name": s.source_name,
                "source_type": s.source_type,
                "author": s.author or "unknown",
            }
            for s in signals
        ]

        results = await self.analyzer.analyze_batch(
            batch, self.settings.alert_sensitivity
        )

        analyzed_count = 0
        for signal, result in zip(signals, results):
            await self.db.mark_signal_processed(signal.id)
            if result and result.is_relevant:
                # Apply sensitivity filter
                if not self._passes_sensitivity(result):
                    continue

                analyzed = AnalyzedSignal(
                    raw_signal_id=signal.id,
                    alert_type=result.alert_type,
                    impact_level=result.impact_level,
                    signal_type=result.signal_type,
                    credibility_score=result.credibility_score,
                    summary=result.summary,
                    why_it_matters=result.why_it_matters,
                    possible_actions=result.possible_actions,
                    sectors=json.dumps(result.sectors),
                )
                await self.db.store_analyzed_signal(analyzed)
                analyzed_count += 1

        if analyzed_count:
            logger.info(f"Analysis: {analyzed_count} signals flagged as relevant.")

    def _passes_sensitivity(self, result) -> bool:
        """Filter signals based on current sensitivity setting."""
        sensitivity = self.settings.alert_sensitivity
        if sensitivity == "low":
            return result.impact_level == "high" and result.credibility_score >= 0.7
        elif sensitivity == "medium":
            return (
                result.impact_level in ("high", "medium")
                and result.credibility_score >= 0.5
            )
        else:  # high
            return result.credibility_score >= 0.3

    async def _send_notifications(self) -> None:
        """Scheduled job: send unnotified analyzed signals to admin."""
        if not self.notifier:
            return

        signals = await self.db.get_unnotified_signals()
        for sig in signals:
            sent = await self.notifier.send_signal_alert(sig)
            if sent:
                await self.db.mark_signal_notified(sig.id)
                await asyncio.sleep(1)  # Rate limit

    async def _run_opportunity_detection(self) -> None:
        """Scheduled job: run creative opportunity detection on recent signals."""
        if not self.opportunity_detector or not self.notifier:
            return

        recent = await self.db.get_recent_analyzed(limit=30)
        if len(recent) < 3:  # Need enough context
            return

        summary_lines = []
        for sig in recent:
            summary_lines.append(
                f"[{sig.alert_type}/{sig.impact_level}] {sig.summary}"
            )
        summary = "\n".join(summary_lines)

        opportunities = await self.opportunity_detector.detect_opportunities(summary)
        for opp in opportunities:
            await self.notifier.send_opportunity_alert(opp)
            await asyncio.sleep(1)

    # ------------------------------------------------------------------
    # Main run loop
    # ------------------------------------------------------------------

    def _schedule_jobs(self) -> None:
        """Register all periodic jobs with the scheduler."""
        s = self.settings

        self.scheduler.add_job(
            self._collect_twitter,
            IntervalTrigger(minutes=s.scan_interval_twitter),
            id="collect_twitter",
            name="Twitter collection",
        )
        self.scheduler.add_job(
            self._collect_telegram,
            IntervalTrigger(minutes=s.scan_interval_telegram),
            id="collect_telegram",
            name="Telegram collection",
        )
        self.scheduler.add_job(
            self._collect_news,
            IntervalTrigger(minutes=s.scan_interval_news),
            id="collect_news",
            name="News collection",
        )
        self.scheduler.add_job(
            self._collect_rss,
            IntervalTrigger(minutes=s.scan_interval_rss),
            id="collect_rss",
            name="RSS collection",
        )
        self.scheduler.add_job(
            self._run_analysis,
            IntervalTrigger(minutes=2),
            id="run_analysis",
            name="Signal analysis",
        )
        self.scheduler.add_job(
            self._send_notifications,
            IntervalTrigger(minutes=1),
            id="send_notifications",
            name="Notification delivery",
        )
        self.scheduler.add_job(
            self._run_opportunity_detection,
            IntervalTrigger(hours=1),
            id="opportunity_detection",
            name="Opportunity detection",
        )

    async def run(self) -> None:
        """Start the orchestrator — runs forever until interrupted."""
        await self.initialize()

        # Schedule all periodic jobs
        self._schedule_jobs()
        self.scheduler.start()
        logger.info("Scheduler started. All collection and analysis jobs active.")

        # Run initial collection immediately
        logger.info("Running initial data collection...")
        await asyncio.gather(
            self._collect_news(),
            self._collect_rss(),
            return_exceptions=True,
        )
        if self.twitter:
            await self._collect_twitter()
        if self.telegram:
            await self._collect_telegram()

        # Run initial analysis
        await self._run_analysis()
        await self._send_notifications()

        # Start admin bot if configured
        if self.settings.is_telegram_bot_configured():
            from iran_intel.admin.bot_commands import AdminBot

            self.admin_bot = AdminBot(self.settings, self.db, self.analyzer)
            app = self.admin_bot.build_app()
            logger.info("Admin bot started. Send /help to your bot.")

            # Run bot polling (this blocks, but scheduler runs in background)
            await app.initialize()
            await app.start()
            await app.updater.start_polling(drop_pending_updates=True)

            # Keep running until interrupted
            stop_event = asyncio.Event()

            def handle_signal(sig, frame):
                logger.info(f"Received signal {sig}, shutting down...")
                stop_event.set()

            signal.signal(signal.SIGINT, handle_signal)
            signal.signal(signal.SIGTERM, handle_signal)

            await stop_event.wait()

            # Cleanup
            await app.updater.stop()
            await app.stop()
            await app.shutdown()
        else:
            # No admin bot — just run scheduler forever
            logger.info("No Telegram bot configured. Running in headless mode.")
            stop_event = asyncio.Event()

            def handle_signal(sig, frame):
                stop_event.set()

            signal.signal(signal.SIGINT, handle_signal)
            signal.signal(signal.SIGTERM, handle_signal)

            await stop_event.wait()

        # Shutdown
        self.scheduler.shutdown()
        await self.db.close()
        logger.info("Shutdown complete.")


async def main() -> None:
    """Entry point."""
    settings = load_settings()

    # Configure logging
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(name)-30s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(settings.data_dir / "agent.log"),
        ],
    )

    orchestrator = Orchestrator(settings)
    await orchestrator.run()


if __name__ == "__main__":
    asyncio.run(main())
