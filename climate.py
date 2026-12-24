from __future__ import annotations
from pathlib import Path
import datetime as dt
import calendar
import numpy as np
import pandas as pd
CITIES = {"Karachi": (24.8607, 67.0011), "Faisalabad": (31.4504, 73.1350)}
CITY_LOCATIONS = {**CITIES, "Jacobabad": (28.28187, 68.43761),
                  "Sibi": (29.54299, 67.87726)}
MODELS = ("ACCESS-CM2", "CanESM5", "MIROC6", "MRI-ESM2-0")
SSPS = ("ssp126", "ssp245", "ssp370", "ssp585")
MODEL_VARIANTS = {m: "r1i1p1f1" for m in MODELS}
BASELINE = (1995, 2014)
TZ = "Asia/Karachi"
# CanESM5 is provided on a no-leap (365-day) calendar in the source CMIP6 series;
# do not fabricate 29 February when converting to a Gregorian indexed CSV.

def expected_nasa_dates(model: str, year: int) -> pd.DatetimeIndex:
    """Calendar-aware expected daily timestamps, without fabricated leap days."""
    dates = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D")
    return dates[~((dates.month == 2) & (dates.day == 29))] if model in NO_LEAP_MODELS else dates

def saturation_vapour_pressure_hpa(t_c):
    """Bolton-type Magnus formula (hPa), for water above ~0°C."""
    x = np.asarray(t_c, dtype=float)
    return 6.112 * np.exp(17.67 * x / (x + 243.5))

def rh_from_dewpoint(t_c, td_c):
    """Relative humidity in percent from same-hour dry bulb and dew point."""
    raw = 100.0 * saturation_vapour_pressure_hpa(td_c) / saturation_vapour_pressure_hpa(t_c)
    return np.clip(raw, 0, 100)

def wetbulb_stull(t_c, rh_percent):
    """Stull (2011) analytic approximation; return NaN outside validity.

    Input dry-bulb degC and RH as 0-100 (not 0-1).
    Valid: -20..50 degC and RH 5..99% (not cold and very dry).
    Published errors ~[-1.0, +0.65] degC; MAE <0.3 degC compared with
    standard-pressure psychrometric reference INSIDE valid domain only.
    Does not incorporate station pressure and is not WBGT.
    """
    t = np.asarray(t_c, dtype=float)
    rh = np.asarray(rh_percent, dtype=float)
    valid = np.isfinite(t) & np.isfinite(rh) & (t >= -20) & (t <= 50) & (rh >= 5) & (rh <= 99)
    # Note: <=99 limit specifically avoids pretending to establish error for RH=100.
    with np.errstate(invalid="ignore"):
        tw = (t * np.arctan(0.151977 * np.sqrt(rh + 8.313659))
              + np.arctan(t + rh) - np.arctan(rh - 1.676331)
              + 0.00391838 * rh ** 1.5 * np.arctan(0.023101 * rh)
              - 4.686035)
    return np.where(valid, tw, np.nan)

def wetbulb_pressure_aware(t_c, td_c, pressure_pa, n_iter=36):
    """Pressure-aware, aspirated-psychrometer approximation (degC).

    Solves e(Td)=e(Tw)-0.00066*(1+0.00115*Tw)*p_hPa*(T-Tw)
    by bisection; p is actual surface pressure. This is NOT an instrument-
    validated natural wet-bulb or an occupational WBGT assessment.
    """
    t = np.asarray(t_c, dtype=float)
    td = np.asarray(td_c, dtype=float)
    p = np.asarray(pressure_pa, dtype=float) / 100.0
    valid = np.isfinite(t) & np.isfinite(td) & np.isfinite(p) & (td <= t + 0.01) & (p > 500) & (p < 1150)
    lo = np.minimum(td, t).copy()
    hi = t.copy()
    vapour = saturation_vapour_pressure_hpa(td)
    for _ in range(n_iter):
        mid = (lo + hi) / 2.0
        predicted = saturation_vapour_pressure_hpa(mid) - 0.00066 * (1.0 + 0.00115 * mid) * p * (t - mid)
        higher = predicted > vapour
        hi = np.where(higher, mid, hi)
        lo = np.where(~higher, mid, lo)
    return np.where(valid, (lo + hi) / 2.0, np.nan)

def wbgt_shade_proxy(t_c, tw_c):
    """0.7*Tw+0.3*T shade proxy. NOT measured/ISO 7243 WBGT."""
    return 0.7 * np.asarray(tw_c, dtype=float) + 0.3 * np.asarray(t_c, dtype=float)

def _kelvin_to_celsius(s: pd.Series, unit_hint: str | None = None) -> pd.Series:
    s = pd.to_numeric(s, errors="raise")
    # Require explicit unit information; do not guess from a sample.
    if unit_hint and unit_hint.lower().replace(" ", "") in ("k", "kelvin"):
        return s - 273.15
    if unit_hint and unit_hint.lower().replace(" ", "") in ("c", "degc", "celsius", "degree_celsius", "degrees_c"):
        return s
    raise ValueError(f"Temperature unit must be explicitly K or °C, not {unit_hint!r}")

def expected_local_hour_counts(start_date, end_date, tz=TZ) -> pd.Series:
    """Expected real UTC hours in each Asia/Karachi civil calendar day.

    Pakistan's DST transitions in 2002, 2008 and 2009 create legitimate
    23-hour and 25-hour days. Construct the reference from the IANA timezone
    database, rather than hard-coding 24 hours or treating them as missing.

    Returns an integer Series indexed by timezone-naive local dates.
    """
    start = pd.Timestamp(start_date).normalize().tz_localize(None)
    end = pd.Timestamp(end_date).normalize().tz_localize(None)
    if end < start:
        raise ValueError("End local day precedes start local day")
    # A UTC buffer avoids ambiguous or nonexistent local midnights on DST days.
    utc_hours = pd.date_range(start - pd.Timedelta(2, unit="D"),
                              end + pd.Timedelta(3, unit="D"),
                              freq="h", inclusive="left", tz="UTC")
    local_dates = utc_hours.tz_convert(tz).tz_localize(None).normalize()
    counts = pd.Series(1, index=local_dates).groupby(level=0).sum()
    index = pd.date_range(start, end, freq="D")
    expected = counts.reindex(index)
    if expected.isna().any() or not expected.isin([23, 24, 25]).all():
        raise ValueError("Unexpected number of civil-day hours in timezone data")
    return expected.astype(int)

def read_era5_standard_csv(csv_path: Path) -> pd.DataFrame:
    """Read an *actual* ERA5 export; required: city,time_utc,t2m_k,d2m_k,sp_pa."""
    df = pd.read_csv(csv_path)
    needed = {"city", "time_utc", "t2m_k", "d2m_k", "sp_pa"}
    if not needed.issubset(df.columns):
        raise ValueError(f"{csv_path} missing {sorted(needed-set(df.columns))}")
    if not df.city.isin(CITY_LOCATIONS).all():
        raise ValueError("Unexpected city label in ERA5 CSV")
    df["utc"] = pd.to_datetime(df.time_utc, utc=True, errors="raise")
    if df.duplicated(["city", "utc"]).any():
        raise ValueError("ERA5 repeated city-hour time stamps")
    df["temperature_c"] = _kelvin_to_celsius(df.t2m_k, "K")
    df["dewpoint_c"] = _kelvin_to_celsius(df.d2m_k, "K")
    df["pressure_pa"] = pd.to_numeric(df.sp_pa, errors="raise")
    if not df.pressure_pa.between(60000, 115000).all():
        raise ValueError("ERA5 surface pressure outside plausible diagnostic range (Pa)")
    if (df.dewpoint_c > df.temperature_c + 0.5).any():
        raise ValueError("ERA5 dewpoint above dry bulb; check units/timestamps")
    df["relative_humidity_pct"] = rh_from_dewpoint(df.temperature_c, df.dewpoint_c)
    df["wetbulb_pressure_c"] = wetbulb_pressure_aware(df.temperature_c, df.dewpoint_c, df.pressure_pa)
    df["wetbulb_stull_c"] = wetbulb_stull(df.temperature_c, df.relative_humidity_pct)
    df["wbgt_shade_proxy_c"] = wbgt_shade_proxy(df.temperature_c, df.wetbulb_pressure_c)
    df["local_time"] = df.utc.dt.tz_convert(TZ)
    df["date"] = df.local_time.dt.tz_localize(None).dt.normalize()
    df["hour_local"] = df.local_time.dt.hour
    return df.sort_values(["city", "utc"]).reset_index(drop=True)

def heatwave_episodes(day_df:pd.DataFrame, threshold_c:float):
    """>=3 consecutive May-Sep days above fixed local baseline P95 Tmax."""
    d=day_df.sort_values("date").copy()
    hot=(d.date.dt.month.between(5,9) & (d.tmax_used_c>=threshold_c)).to_numpy()
    date=d.date.dt.normalize().to_numpy(dtype="datetime64[D]")
    events,days=0,0
    run=0
    for i,ishot in enumerate(hot):
        isconsecutive=(i>0 and (date[i]-date[i-1])==np.timedelta64(1,"D"))
        if not isconsecutive:
            if run>=3:events+=1;days+=run
            run=0
        if ishot: run+=1
        else:
            if run>=3:events+=1;days+=run
            run=0
    if run>=3:events+=1;days+=run
    return events,days
NO_LEAP_MODELS = frozenset({"CanESM5"})
