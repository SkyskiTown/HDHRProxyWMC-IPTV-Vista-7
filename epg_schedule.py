"""Four local-time download slots; only pending imports can cause extra work."""
import datetime as dt
from epg.legacy_compat import parse_iso

SLOTS = (0, 6, 12, 18)
PENDING_RETRY_SECONDS = 300
DOWNLOAD_RETRY_MINUTES = (10, 20)
MAX_DOWNLOAD_ATTEMPTS = 1 + len(DOWNLOAD_RETRY_MINUTES)


def slot(now):
    candidates = [now.replace(hour=h, minute=15, second=0, microsecond=0) for h in SLOTS]
    return max([x for x in candidates if x <= now] + [candidates[-1] - dt.timedelta(days=1)]).isoformat(timespec='minutes')


def download_due(state, now, guide_exists):
    current = slot(now)
    if state.get('download_slot') == current and guide_exists:
        return False
    if state.get('last_scheduled_slot') != current:
        return True
    attempts = state.get('download_attempts')
    if type(attempts) is not int or not 1 <= attempts < MAX_DOWNLOAD_ATTEMPTS:
        return False
    try:
        return now >= parse_iso(state['download_retry_at'])
    except (KeyError, ValueError, TypeError):
        return False


def reserve_download(state, now):
    current = slot(now)
    previous = state.get('download_attempts', 0) if state.get('last_scheduled_slot') == current else 0
    attempts = previous + 1
    state.update(last_scheduled_slot=current, download_attempts=attempts)
    defer_download(state, now)
    return attempts


def defer_download(state, now):
    attempts = state['download_attempts']
    state['download_retry_at'] = ((now + dt.timedelta(minutes=DOWNLOAD_RETRY_MINUTES[attempts-1])).isoformat(timespec='seconds') if attempts < MAX_DOWNLOAD_ATTEMPTS else None)


def action(state, now, guide_exists):
    """Return a due operation, never a periodic idle EPG tick.

    A failed download gets at most two delayed retries in its own slot.
    A V2 state without a pending flag is reconciled once if a guide exists.
    """
    if not state.get('enabled') or state.get('inflight'):
        return None
    current = slot(now)
    if download_due(state, now, guide_exists):
        return 'tick'
    if guide_exists and state.get('import_retry_after_slot') != current and state.get('pending_import', True):
        return 'pending'
    return None
