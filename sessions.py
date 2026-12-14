"""US exchange dates and a delay for delivery of the closing bar."""
from datetime import datetime, timedelta
from feed import NY

def calendar():
    import exchange_calendars as xcals
    return xcals.get_calendar("XNYS")


def session_window(cal, day):
    sessions=cal.sessions_in_range((day-timedelta(days=425)).isoformat(),
                                   (day+timedelta(days=20)).isoformat())
    all_dates=[s.date().isoformat() for s in sessions]
    pos=all_dates.index(day.isoformat())
    if pos < 265 or len(all_dates)-pos<6:
        raise RuntimeError("Calendar does not cover the requested interval")
    return all_dates[pos-265:pos+1],all_dates[pos+1:pos+6]


def eligible(cal, now, published, manual=False, lag=20):
    local=now.astimezone(NY)
    day=local.date().isoformat()
    if not cal.is_session(day):
        return False, "Market closed on "+day
    close=cal.session_close(day).astimezone(NY)
    if local<close+timedelta(minutes=lag):
        return False, "Awaiting the completed and delayed close at "+str(close)
    if published and (published>day or (published==day and not manual)):
        return False,"Already published "+published
    return True,day
