"""Tests for notification formatting."""

from iran_intel.notifications.telegram_notifier import (
    format_opportunity_alert,
    format_signal_alert,
)
from iran_intel.storage.models import AnalyzedSignal


def test_format_signal_alert():
    """Test signal alert formatting produces valid text."""
    signal = AnalyzedSignal(
        id=1,
        raw_signal_id=1,
        alert_type="opportunity",
        impact_level="high",
        signal_type="medium_term_investment",
        credibility_score=0.85,
        summary="Iran lifts import restrictions on solar panels",
        why_it_matters="Could accelerate renewable energy investment",
        possible_actions="Research solar panel distributors in Iran",
        sectors='["energy", "solar"]',
        notified=False,
    )
    msg = format_signal_alert(signal)
    assert "OPPORTUNITY" in msg
    assert "solar panels" in msg
    assert "85%" in msg


def test_format_opportunity_alert():
    """Test opportunity alert formatting."""
    opp = {
        "title": "Solar irrigation opportunity",
        "thesis": "Water scarcity + solar panel deregulation = opportunity",
        "trigger_signals": ["Import restrictions lifted", "Drought in southern provinces"],
        "time_horizon": "medium_term",
        "confidence": 0.75,
        "risks": "Regulatory uncertainty",
        "action_steps": "Contact solar distributors",
    }
    msg = format_opportunity_alert(opp)
    assert "OPPORTUNITY DETECTED" in msg
    assert "Solar irrigation" in msg
    assert "75%" in msg


def test_format_signal_alert_truncation():
    """Test that very long messages are truncated."""
    signal = AnalyzedSignal(
        id=1,
        raw_signal_id=1,
        alert_type="trend",
        impact_level="low",
        signal_type="long_term_strategic",
        credibility_score=0.5,
        summary="x" * 5000,
        why_it_matters="y" * 5000,
        possible_actions="z" * 5000,
        sectors='["test"]',
        notified=False,
    )
    msg = format_signal_alert(signal)
    assert len(msg) <= 4096
