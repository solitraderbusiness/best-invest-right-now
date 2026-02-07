"""Tests for configuration module."""

from iran_intel.config import AlertSensitivity, Settings


def test_default_settings():
    """Test that default settings load without errors."""
    settings = Settings(
        _env_file=None,  # Don't try to load .env in tests
    )
    assert settings.openai_model == "gpt-4o"
    assert settings.alert_sensitivity == AlertSensitivity.MEDIUM
    assert settings.scan_interval_twitter == 5
    assert settings.scan_interval_telegram == 3
    assert settings.log_level == "INFO"


def test_sensitivity_values():
    """Test alert sensitivity enum."""
    assert AlertSensitivity.LOW == "low"
    assert AlertSensitivity.MEDIUM == "medium"
    assert AlertSensitivity.HIGH == "high"


def test_twitter_not_configured():
    """Test that unconfigured services are detected."""
    settings = Settings(_env_file=None)
    assert settings.is_twitter_configured() is False
    assert settings.is_telegram_client_configured() is False
    assert settings.is_telegram_bot_configured() is False
    assert settings.is_openai_configured() is False


def test_twitter_configured():
    """Test that configured services are detected."""
    settings = Settings(
        _env_file=None,
        twitter_bearer_token="test-token",
    )
    assert settings.is_twitter_configured() is True
