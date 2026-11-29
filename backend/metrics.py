"""Core Aftershock calculations, kept free of I/O so they are easy to test.

All inputs are sorted lists of (date_str, adj_close) as returned by db.closes().
"""
import bisect
import math
from datetime import date

# Trading-day offsets from the last close BEFORE the event, matching the mock's
# four windows: event day, +1 day, +1 week, +1 month.
WINDOW_OFFSETS = (1, 2, 6, 22)
WINDOW_LABELS = ("Event day", "+1 day", "+1 week", "+1 month")
VOL_LOOKBACK = 252  # trading days used for "normal daily swing"


def daily_returns(series):
    """List of (date, pct_return) in percent, from consecutive closes."""
    out = []
    for (_, p0), (d1, p1) in zip(series, series[1:]):
        if p0:
            out.append((d1, (p1 / p0 - 1.0) * 100.0))
    return out


def typical_daily_vol(series, event_date, lookback=VOL_LOOKBACK):
    """Std dev (in percent) of daily returns over the lookback BEFORE event_date.

    Returns None if there is not enough history (needs at least 60 returns).
    """
    rets = [r for d, r in daily_returns(series) if d < event_date][-lookback:]
    if len(rets) < 60:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    return math.sqrt(var)


def window_moves(series, event_date, offsets=WINDOW_OFFSETS):
    """Percent move from the last close before event_date to each window end.

    Returns a list aligned with offsets; entries are None if data is missing.
    """
    dates = [d for d, _ in series]
    i0 = bisect.bisect_left(dates, event_date) - 1  # last close strictly before the event
    if i0 < 0:
        return [None] * len(offsets)
    base = series[i0][1]
    out = []
    for k in offsets:
        j = i0 + k
        out.append((series[j][1] / base - 1.0) * 100.0 if j < len(series) and base else None)
    return out


def window_dates(series, event_date, offsets=WINDOW_OFFSETS):
    """(base date, [end date per offset]) of the windows `window_moves` measures on this series.

    The end date is None if the series does not reach that far."""
    dates = [d for d, _ in series]
    i0 = bisect.bisect_left(dates, event_date) - 1
    if i0 < 0:
        return None, [None] * len(offsets)
    return dates[i0], [dates[i0 + k] if i0 + k < len(dates) else None for k in offsets]


MAX_BASE_AGE_DAYS = 10  # longest holiday closure (e.g. Lunar New Year) a company's base close may span


LONG_WINDOW_OFFSET = 5  # windows of at least this many trading days tolerate a closed end date
LONG_WINDOW_END_SLACK_DAYS = 5  # ...by using the last close up to this many days earlier (a long weekend)


def move_between(series, base_date, end_date, end_slack_days=0):
    """Percent move of another series over the same dates as a reference window.

    The start is the last close on or before `base_date`. The end is the close ON `end_date`, or, if
    `end_slack_days` allows, the last close up to that many days earlier. With no slack, a company that did
    not trade that day has no move for the window, rather than one stretched across its holiday. None if
    either price is missing, the start close is more than MAX_BASE_AGE_DAYS old, or the end close is not
    after the start close."""
    if base_date is None or end_date is None:
        return None
    dates = [d for d, _ in series]
    j = bisect.bisect_right(dates, end_date) - 1
    i = bisect.bisect_right(dates, base_date) - 1
    if i < 0 or j <= i:
        return None
    if (date.fromisoformat(end_date) - date.fromisoformat(dates[j])).days > end_slack_days:
        return None
    if (date.fromisoformat(base_date) - date.fromisoformat(dates[i])).days > MAX_BASE_AGE_DAYS:
        return None
    base = series[i][1]
    return (series[j][1] / base - 1.0) * 100.0 if base else None


def unusualness(move_pct, vol_pct, offset):
    """Move divided by normal swing, scaled for the window length (sqrt of trading days)."""
    if move_pct is None or not vol_pct:
        return None
    return move_pct / (vol_pct * math.sqrt(offset))


def country_reaction(series, event_date):
    """Everything the UI needs for one country and one event."""
    vol = typical_daily_vol(series, event_date)
    moves = window_moves(series, event_date)
    zs = [unusualness(m, vol, k) for m, k in zip(moves, WINDOW_OFFSETS)]
    return {"vol": vol, "moves": moves, "z": zs}


def event_magnitude(event_day_zs):
    """Earthquake-style number from the mean |unusualness| across countries on event day."""
    vals = [abs(z) for z in event_day_zs if z is not None]
    if not vals:
        return None
    return min(9.9, 3.6 + 1.5 * (sum(vals) / len(vals)))


def magnitude_label(m):
    if m is None:
        return None
    return ("Minor" if m < 5 else "Moderate" if m < 6 else "Strong" if m < 7
            else "Major" if m < 8 else "Great")


def daily_trace(series, event_date, vol, before=10, after=30):
    """Per-trading-day points around the event for the seismograph and reaction charts.

    offset 0 is the first trading day on or after event_date. Each point has:
      z   : that day's return divided by the country's typical daily swing (signed)
      cum : percent move since the last close before the event (0 before the event)
    """
    dates = [d for d, _ in series]
    i_event = bisect.bisect_left(dates, event_date)
    if i_event == 0 or i_event >= len(series):
        return []
    base = series[i_event - 1][1]
    out = []
    for i in range(max(1, i_event - before), min(len(series), i_event + after + 1)):
        p0, p1 = series[i - 1][1], series[i][1]
        ret = (p1 / p0 - 1.0) * 100.0 if p0 else None
        out.append({
            "offset": i - i_event,
            "date": series[i][0],
            "z": ret / vol if (ret is not None and vol) else None,
            "cum": (p1 / base - 1.0) * 100.0 if (i >= i_event and base) else 0.0,
        })
    return out


def world_trace(traces):
    """Mean |z| per offset across countries (each trace is a daily_trace list)."""
    by_offset = {}
    for t in traces:
        for pt in t:
            if pt["z"] is not None:
                by_offset.setdefault(pt["offset"], []).append(abs(pt["z"]))
    return [{"offset": k, "z": sum(v) / len(v)} for k, v in sorted(by_offset.items())]
