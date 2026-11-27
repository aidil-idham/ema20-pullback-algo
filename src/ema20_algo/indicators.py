"""Pure indicator maths. No moomoo code here, so everything can be unit-tested offline."""

from __future__ import annotations  # modern type hints on older Python

import pandas as pd  # pandas does the rolling/EMA maths for us


def ema(close: pd.Series, period: int) -> pd.Series:
    """Exponential moving average of closing prices.

    adjust=False uses the classic recursive EMA formula that charting platforms use.
    min_periods=period leaves the first (period-1) values empty, because an EMA
    built from too few bars isn't trustworthy yet.
    """
    if period < 1:  # a period of 0 or less is meaningless
        raise ValueError("period must be >= 1")
    return close.ewm(span=period, adjust=False, min_periods=period).mean()  # span=period gives alpha = 2/(period+1)


def slope_pct(series: pd.Series, lookback: int) -> pd.Series:
    """% change of a line over the last `lookback` bars. Positive = sloping up."""
    return series.pct_change(periods=lookback, fill_method=None) * 100  # compare each value with the one lookback bars ago


def volume_ratio(volume: pd.Series, period: int) -> pd.Series:
    """Today's volume divided by the average of the PREVIOUS `period` bars.

    > 1.0 means heavier than normal (impulse), < 1.0 means quieter (drying up).
    shift(1) makes sure today's bar isn't included in its own average.
    """
    avg = volume.rolling(window=period, min_periods=period).mean().shift(1)  # average of the bars before today
    return volume / avg  # ratio of today vs that average


def add_indicators(
    df: pd.DataFrame, ema_fast: int = 20, ema_slow: int = 50, slope_lookback: int = 5, volume_avg_period: int = 20
) -> pd.DataFrame:
    """Returns a copy of a candle table (needs 'close' and 'volume' columns) with indicator columns added."""
    missing = {"close", "volume"} - set(df.columns)  # find any required columns that aren't there
    if missing:  # if something is missing...
        raise ValueError(f"DataFrame is missing columns: {sorted(missing)}")  # ...say exactly what
    out = df.copy()  # work on a copy so we never change the caller's data
    out["ema_fast"] = ema(out["close"], ema_fast)  # e.g. 20 EMA
    out["ema_slow"] = ema(out["close"], ema_slow)  # e.g. 50 EMA
    out["ema_fast_slope"] = slope_pct(out["ema_fast"], slope_lookback)  # is the 20 EMA rising?
    out["ema_slow_slope"] = slope_pct(out["ema_slow"], slope_lookback)  # is the 50 EMA rising?
    out["vol_ratio"] = volume_ratio(out["volume"], volume_avg_period)  # volume vs its recent average
    out["trend_healthy"] = (  # CHECKPOINT 1: trend health
        (out["ema_fast"] > out["ema_slow"])  # 20 EMA stacked above 50 EMA
        & (out["ema_fast_slope"] > 0)  # 20 EMA sloping up
        & (out["ema_slow_slope"] > 0)  # 50 EMA sloping up
    )
    return out  # the table with new columns
