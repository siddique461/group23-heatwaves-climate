import numpy as np
import climate
def heat_index_f(temperature_c, relative_humidity):
    """WPC simple estimate and Rothfusz with adjustments and an explicit domain."""
    t, rh = np.broadcast_arrays(np.asarray(temperature_c) * 1.8 + 32,
                                np.asarray(relative_humidity, dtype=float))
    physical = np.isfinite(t) & (rh >= 0) & (rh <= 100)
    # Use safe inputs in intermediate calculations and mask invalid pairs below.
    t = np.where(physical, t, 0.)
    rh = np.where(physical, rh, 0.)
    simple = (t + 61 + (t - 68) * 1.2 + rh * .094) * .5
    preliminary = (simple + t) * .5
    use_regression = preliminary >= 80
    hi = (-42.379 + 2.04901523*t + 10.14333127*rh - .22475541*t*rh
          - .00683783*t*t - .05481717*rh*rh + .00122874*t*t*rh
          + .00085282*t*rh*rh - .00000199*t*t*rh*rh)
    low = (rh < 13) & (t >= 80) & (t <= 112)
    high = (rh > 85) & (t >= 80) & (t <= 87)
    hi -= np.where(low, (13 - rh) / 4 * np.sqrt(np.maximum(0, (17 - abs(t - 95)) / 17)), 0)
    hi += np.where(high, (rh - 85) / 10 * (87 - t) / 5, 0)
    # Study restriction for high-heat extrapolation, not a universal NOAA range.
    in_domain = (t >= 80) & (t <= 112) & (hi <= 137)
    return np.where(physical, np.where(use_regression, np.where(in_domain, hi, np.nan), preliminary), np.nan)


def tmax_metrics(frame, threshold):
    tmax = frame.tmax_used_c
    events, days = climate.heatwave_episodes(frame, threshold)
    return {"mean_tmax_c": tmax.mean(), "days_ge40c": (tmax >= 40).sum(),
            "days_ge45c": (tmax >= 45).sum(), "heatwave_events": events,
            "heatwave_days": days}
