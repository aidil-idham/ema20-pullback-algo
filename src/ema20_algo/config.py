"""Loads config/settings.yaml into typed Python objects and checks the values make sense."""

from __future__ import annotations  # lets us use modern type hints (like list[str]) on older Python

from dataclasses import dataclass, field  # dataclass = a quick way to make a class that just holds data
from pathlib import Path  # Path = a safe, Windows-friendly way to handle file paths

import yaml  # PyYAML reads .yaml files into Python dictionaries

# Folder that contains this project (two levels up from this file: src/ema20_algo/config.py -> project root)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Default location of the settings file inside the project
DEFAULT_SETTINGS_PATH = PROJECT_ROOT / "config" / "settings.yaml"


class ConfigError(ValueError):
    """Raised when a setting is missing or has a bad value."""


@dataclass(frozen=True)  # frozen=True means settings can't be changed by accident while running
class OpenDSettings:
    host: str = "127.0.0.1"  # where OpenD runs
    port: int = 11111  # OpenD's API port


@dataclass(frozen=True)
class TradingSettings:
    environment: str = "SIMULATE"  # paper or real; we only allow SIMULATE
    market: str = "US"  # which market to trade
    security_firm: str | None = None  # broker entity name, or None to auto-detect
    acc_id: int | None = None  # exact paper account to use; None = use the first paper account found


@dataclass(frozen=True)
class RiskSettings:
    risk_per_trade_pct: float = 1.0  # % of equity risked per trade
    min_reward_risk: float = 2.0  # minimum reward-to-risk ratio


@dataclass(frozen=True)
class StrategySettings:
    ema_fast: int = 20  # fast EMA length
    ema_slow: int = 50  # slow EMA length
    slope_lookback: int = 5  # bars used to measure slope
    volume_avg_period: int = 20  # bars used for average volume


@dataclass(frozen=True)
class Settings:
    opend: OpenDSettings  # OpenD connection settings
    trading: TradingSettings  # account settings
    risk: RiskSettings  # risk rules
    strategy: StrategySettings  # strategy parameters
    watchlist: list[str] = field(default_factory=list)  # tickers to scan (default_factory avoids a shared list bug)
    test_ticker: str = "US.EOG"  # ticker for the connection test


def _validate(s: Settings) -> None:
    """Checks every rule; raises ConfigError with a clear message if something is wrong."""
    if s.trading.environment != "SIMULATE":  # safety rule: paper trading only for now
        raise ConfigError("trading.environment must be SIMULATE (paper). Real trading is disabled.")
    if not 0 < s.risk.risk_per_trade_pct <= 2:  # risk must be positive and at most 2%
        raise ConfigError("risk.risk_per_trade_pct must be > 0 and <= 2.")
    if s.risk.min_reward_risk < 1:  # a reward smaller than the risk makes no sense here
        raise ConfigError("risk.min_reward_risk must be >= 1.")
    if s.strategy.ema_fast >= s.strategy.ema_slow:  # the fast EMA must be shorter than the slow one
        raise ConfigError("strategy.ema_fast must be smaller than strategy.ema_slow.")
    for code in s.watchlist:  # check each ticker in the watchlist
        if "." not in code:  # moomoo codes always look like "US.EOG"
            raise ConfigError(f"Watchlist code '{code}' must look like MARKET.SYMBOL, e.g. US.EOG")


def load_settings(path: str | Path = DEFAULT_SETTINGS_PATH) -> Settings:
    """Reads the YAML file, builds a Settings object, validates it and returns it."""
    path = Path(path)  # make sure we have a Path object
    if not path.exists():  # stop early if the file is missing
        raise ConfigError(f"Settings file not found: {path}")
    with path.open("r", encoding="utf-8") as f:  # open the file for reading as text
        raw = yaml.safe_load(f) or {}  # parse YAML into a dict ({} if the file is empty)

    settings = Settings(  # build the Settings object section by section
        opend=OpenDSettings(**raw.get("opend", {})),  # ** unpacks the dict into keyword arguments
        trading=TradingSettings(**raw.get("trading", {})),
        risk=RiskSettings(**raw.get("risk", {})),
        strategy=StrategySettings(**raw.get("strategy", {})),
        watchlist=list(raw.get("watchlist", [])),  # copy the list of tickers
        test_ticker=raw.get("test_ticker", "US.EOG"),  # fall back to US.EOG if not set
    )
    _validate(settings)  # run all the safety/sanity checks
    return settings  # hand back the ready-to-use settings
