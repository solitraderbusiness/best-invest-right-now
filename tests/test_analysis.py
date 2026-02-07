"""Tests for the signal analysis engine."""

from iran_intel.storage.models import AlertType, ImpactLevel, SignalType
from iran_intel.analysis.signal_analyzer import AnalysisResult


def test_analysis_result_creation():
    """Test that AnalysisResult dataclass works correctly."""
    result = AnalysisResult(
        is_relevant=True,
        alert_type=AlertType.OPPORTUNITY,
        impact_level=ImpactLevel.HIGH,
        signal_type=SignalType.MEDIUM_TERM_INVESTMENT,
        credibility_score=0.85,
        summary="Test signal",
        why_it_matters="Test importance",
        possible_actions="Test actions",
        sectors=["agriculture", "energy"],
    )
    assert result.is_relevant is True
    assert result.alert_type == AlertType.OPPORTUNITY
    assert result.impact_level == ImpactLevel.HIGH
    assert result.credibility_score == 0.85
    assert "agriculture" in result.sectors


def test_impact_levels():
    """Test that impact level enum values are correct."""
    assert ImpactLevel.HIGH == "high"
    assert ImpactLevel.MEDIUM == "medium"
    assert ImpactLevel.LOW == "low"


def test_signal_types():
    """Test signal type enum values."""
    assert SignalType.SHORT_TERM_TRADE == "short_term_trade"
    assert SignalType.MEDIUM_TERM_INVESTMENT == "medium_term_investment"
    assert SignalType.LONG_TERM_STRATEGIC == "long_term_strategic"


def test_alert_types():
    """Test alert type enum values."""
    assert AlertType.OPPORTUNITY == "opportunity"
    assert AlertType.RISK == "risk"
    assert AlertType.TREND == "trend"
