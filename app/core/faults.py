from threading import Lock
SCENARIOS = {"tax_null", "inventory_keyerror", "db_session_leak", "payment_timeout"}
_enabled = set()
_lock = Lock()

def enable(name):
    if name not in SCENARIOS:
        raise ValueError("unknown fault scenario")
    with _lock:
        _enabled.add(name)

def disable(name):
    with _lock:
        _enabled.discard(name)

def is_enabled(name):
    with _lock:
        return name in _enabled

def list_enabled():
    with _lock:
        return sorted(_enabled)
