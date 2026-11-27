"""Tests that the settings load correctly and that real-money trading is blocked."""

import pytest  # the test framework

from ema20_algo.broker import MoomooClient, MoomooError  # client whose safety guard we test
from ema20_algo.config import (  # settings pieces
    ConfigError,
    OpenDSettings,
    RiskSettings,
    Settings,
    StrategySettings,
    TradingSettings,
    load_settings,
)


def test_default_settings_file_loads():
    """The settings.yaml shipped with the repo must be valid."""
    s = load_settings()  # load config/settings.yaml
    assert s.trading.environment == "SIMULATE"  # paper only
    assert s.risk.risk_per_trade_pct <= 1.0  # respects the 1% rule
    assert s.strategy.ema_fast < s.strategy.ema_slow  # 20 < 50


def test_real_environment_rejected_by_config(tmp_path):
    """A settings file asking for REAL trading must be refused."""
    bad = tmp_path / "settings.yaml"  # a temporary file pytest cleans up for us
    bad.write_text("trading:\n  environment: REAL\n")  # ask for real money
    with pytest.raises(ConfigError, match="SIMULATE"):  # expect the safety error
        load_settings(bad)


def test_client_refuses_real_even_if_config_check_is_skipped():
    """Second safety layer: the client itself refuses REAL before connecting to anything."""
    s = Settings(  # build settings by hand, skipping validation
        opend=OpenDSettings(),
        trading=TradingSettings(environment="REAL"),  # dangerous value
        risk=RiskSettings(),
        strategy=StrategySettings(),
    )
    with pytest.raises(MoomooError, match="SIMULATE"):  # expect the client's own guard
        MoomooClient(s)  # no network call happens - it fails first


def test_risk_above_two_percent_rejected(tmp_path):
    """Risk per trade above 2% must be refused."""
    bad = tmp_path / "settings.yaml"  # temporary settings file
    bad.write_text("risk:\n  risk_per_trade_pct: 5\n")  # 5% is far too much
    with pytest.raises(ConfigError, match="risk_per_trade_pct"):
        load_settings(bad)
