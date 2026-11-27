"""Unit tests for indicators.py - run with:  pytest"""

import numpy as np  # used to build fake price data
import pandas as pd  # used to build fake candle tables
import pytest  # the test framework

from ema20_algo.indicators import add_indicators, ema, slope_pct, volume_ratio  # functions under test


def test_ema_matches_hand_formula():
    """EMA must follow the classic formula: ema = alpha*price + (1-alpha)*previous_ema."""
    close = pd.Series([10.0, 11.0, 12.0, 13.0, 14.0])  # simple rising prices
    result = ema(close, period=3)  # 3-period EMA
    alpha = 2 / (3 + 1)  # alpha for span=3 is 0.5
    expected = [10.0]  # the recursion starts from the first price
    for p in close[1:]:  # apply the formula bar by bar
        expected.append(alpha * p + (1 - alpha) * expected[-1])
    assert result.isna().sum() == 2  # first 2 values are blank (min_periods=3)
    assert result.iloc[2:].tolist() == pytest.approx(expected[2:])  # the rest match the hand calculation


def test_ema_rejects_bad_period():
    """A period below 1 must raise an error instead of returning nonsense."""
    with pytest.raises(ValueError):  # expect a ValueError
        ema(pd.Series([1.0, 2.0]), period=0)  # period 0 is invalid


def test_slope_positive_for_rising_line():
    """A rising line must have a positive slope."""
    s = pd.Series(np.arange(1, 11, dtype=float))  # 1, 2, ..., 10
    assert (slope_pct(s, 3).dropna() > 0).all()  # every defined slope is above zero


def test_volume_ratio_excludes_today():
    """Today's volume must be compared with the PREVIOUS bars only."""
    vol = pd.Series([100, 100, 100, 300])  # 3 normal days, then a 3x spike
    ratio = volume_ratio(vol, period=3)  # average of the previous 3 bars = 100
    assert ratio.iloc[-1] == pytest.approx(3.0)  # 300 / 100 = 3.0


def test_trend_healthy_in_uptrend_and_not_in_downtrend():
    """Checkpoint 1 must be True in a clean uptrend and False in a downtrend."""
    up = pd.DataFrame({"close": np.linspace(50, 150, 120), "volume": 1_000})  # steady rise over 120 bars
    down = pd.DataFrame({"close": np.linspace(150, 50, 120), "volume": 1_000})  # steady fall over 120 bars
    assert add_indicators(up)["trend_healthy"].iloc[-1]  # uptrend -> healthy
    assert not add_indicators(down)["trend_healthy"].iloc[-1]  # downtrend -> not healthy


def test_add_indicators_needs_columns():
    """A table without close/volume must raise a clear error."""
    with pytest.raises(ValueError, match="missing columns"):  # expect our specific message
        add_indicators(pd.DataFrame({"open": [1.0]}))  # no close or volume columns
