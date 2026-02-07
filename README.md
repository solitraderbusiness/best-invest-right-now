# Iran Investment Intelligence Agent

Autonomous AI bot that continuously scans the internet for economic and investment signals about Iran, analyzes them with GPT-4, and proactively notifies you when a high-quality opportunity or risk emerges.

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                   ORCHESTRATOR                       │
│              (APScheduler, runs 24/7)                │
│                                                      │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │
│  │ Twitter  │ │ Telegram │ │   News   │ │  RSS   │ │
│  │Collector │ │Collector │ │Collector │ │Collect.│ │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └───┬────┘ │
│       │             │            │            │      │
│       └─────────────┴────────────┴────────────┘      │
│                         │                            │
│                    ┌────▼─────┐                      │
│                    │ SQLite   │                      │
│                    │ Storage  │                      │
│                    └────┬─────┘                      │
│                         │                            │
│              ┌──────────▼──────────┐                 │
│              │  GPT-4 Analysis     │                 │
│              │  ┌────────────────┐ │                 │
│              │  │Signal Analyzer │ │                 │
│              │  │ • Credibility  │ │                 │
│              │  │ • Impact Level │ │                 │
│              │  │ • Classification│ │                │
│              │  └────────────────┘ │                 │
│              │  ┌────────────────┐ │                 │
│              │  │ Opportunity    │ │                 │
│              │  │ Detector       │ │                 │
│              │  │ • Second-order │ │                 │
│              │  │ • Contrarian   │ │                 │
│              │  └────────────────┘ │                 │
│              └──────────┬──────────┘                 │
│                         │                            │
│              ┌──────────▼──────────┐                 │
│              │  Telegram Bot       │                 │
│              │  ┌────────────────┐ │                 │
│              │  │ Notifications  │ │                 │
│              │  │ Admin Commands │ │                 │
│              │  │ Q&A Interface  │ │                 │
│              │  └────────────────┘ │                 │
│              └─────────────────────┘                 │
└─────────────────────────────────────────────────────┘
```

## What It Does

### 1. Multi-Source Monitoring
- **Twitter/X** — economists, Iranian market analysts, macro influencers, policy makers, commodity analysts
- **Telegram** — Iranian finance channels, market signals, real estate, agriculture, export/import
- **News websites** — IRNA, ISNA, Financial Tribune, Al-Monitor, and more
- **RSS feeds** — Reuters, BBC Business, OilPrice, and more
- Auto-discovers new relevant sources over time

### 2. AI Signal Analysis (GPT-4)
Every collected signal goes through GPT-4 analysis that evaluates:
- **Credibility** of the source (0-100%)
- **Impact level** — High / Medium / Low
- **Signal type** — Short-term trade / Medium-term investment / Long-term strategic
- **Alert type** — Opportunity / Risk / Trend

### 3. Creative Opportunity Detection
Goes beyond news forwarding. Connects dots between signals to find non-obvious opportunities:
- Water scarcity → solar irrigation tech
- Export growth → export-oriented asset plays
- Cold storage shortage → infrastructure investment
- Sanctions easing → first-mover advantage sectors

### 4. Notification Format
```
ALERT TYPE: Opportunity
SOURCE: News / Financial Tribune
SUMMARY: Iran removes import duties on solar panel components
WHY IT MATTERS: Could accelerate renewable energy sector growth
POSSIBLE ACTIONS: Research solar distributors and installers in Iran
```

### 5. Admin Control (via Telegram Bot)
- `/status` — Bot statistics
- `/sources` — List monitored sources
- `/add <type> <id> <name>` — Add a source
- `/remove <id>` — Remove a source
- `/sensitivity <low|medium|high>` — Adjust alert frequency
- `/recent` — Recent analyzed signals
- **Freeform questions** — Just type any question:
  - "What is happening with agriculture in Iran?"
  - "Where is smart money moving?"
  - "What are the biggest risks next month?"

## Quick Start

### Prerequisites
- Python 3.11+
- Docker (recommended for deployment)

### 1. Clone and configure

```bash
git clone <repo-url>
cd best-invest-right-now
cp .env.example .env
```

Edit `.env` and fill in your API keys:

| Key | Required | Source |
|-----|----------|--------|
| `OPENAI_API_KEY` | Yes | [platform.openai.com](https://platform.openai.com) |
| `TELEGRAM_BOT_TOKEN` | Yes | [@BotFather](https://t.me/BotFather) on Telegram |
| `TELEGRAM_ADMIN_CHAT_ID` | Yes | Send `/start` to [@userinfobot](https://t.me/userinfobot) |
| `TELEGRAM_API_ID` | Optional | [my.telegram.org](https://my.telegram.org) |
| `TELEGRAM_API_HASH` | Optional | [my.telegram.org](https://my.telegram.org) |
| `TELEGRAM_PHONE` | Optional | Your phone number |
| `TWITTER_BEARER_TOKEN` | Optional | [developer.twitter.com](https://developer.twitter.com) |

### 2. Run with Docker (recommended)

```bash
docker compose up -d
```

### 3. Run locally

```bash
pip install -e .
export PYTHONPATH=src
python -m iran_intel
```

### 4. Telegram channel monitoring (optional)

If you want to monitor Telegram channels, authenticate once:

```bash
python scripts/telegram_auth.py
```

This creates a session file in `data/` that persists across restarts.

## Configuration

### Alert Sensitivity

| Level | Behavior |
|-------|----------|
| `low` | Only high-impact, high-credibility signals (very few alerts) |
| `medium` | Notable signals with decent credibility (default) |
| `high` | More signals including weaker ones (more frequent alerts) |

### Scan Intervals

Default intervals (configurable in `.env`):
- Twitter: every 5 minutes
- Telegram: every 3 minutes
- News: every 10 minutes
- RSS: every 15 minutes
- Analysis: every 2 minutes
- Opportunity detection: every 1 hour

## Project Structure

```
src/iran_intel/
├── __init__.py
├── __main__.py              # Entry point
├── config.py                # Settings from .env
├── orchestrator.py          # Main coordinator (scheduler + lifecycle)
├── collectors/
│   ├── base.py              # Collector interface
│   ├── twitter_collector.py # Twitter/X via Tweepy
│   ├── telegram_collector.py# Telegram channels via Telethon
│   ├── news_collector.py    # Web scraping via httpx + BeautifulSoup
│   └── rss_collector.py     # RSS/Atom via feedparser
├── analysis/
│   ├── signal_analyzer.py   # GPT-4 signal analysis
│   └── opportunity_detector.py # Creative opportunity detection
├── notifications/
│   └── telegram_notifier.py # Alert delivery via Telegram bot
├── storage/
│   ├── database.py          # SQLite + SQLAlchemy async
│   └── models.py            # Data models
└── admin/
    └── bot_commands.py      # Telegram bot admin interface
```

## Tech Stack

| Component | Technology | Why |
|-----------|-----------|-----|
| Runtime | Python 3.11+ | Best ecosystem for scraping, NLP, AI |
| AI Analysis | OpenAI GPT-4 | Most capable reasoning model for signal analysis |
| Scheduling | APScheduler | Reliable async job scheduling |
| Twitter | Tweepy | Official Twitter/X API client |
| Telegram monitoring | Telethon | Client API for reading channels |
| Telegram bot | python-telegram-bot | Bot API for notifications + admin |
| News scraping | httpx + BeautifulSoup | Async HTTP + HTML parsing |
| RSS | feedparser | Standard RSS/Atom parser |
| Database | SQLite + SQLAlchemy | Lightweight, zero-config persistence |
| Deployment | Docker | Single-command deployment |

## License

Private — for personal use.
