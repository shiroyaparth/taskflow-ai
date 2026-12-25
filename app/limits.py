import time
from fastapi import HTTPException

# In memory: resets on restart and is not shared between instances.
_hits = {}


def check(key: str, limit: int, seconds: int = 60):
    now = time.monotonic()
    recent = [t for t in _hits.get(key, []) if now - t < seconds]
    if len(recent) >= limit:
        raise HTTPException(status_code=429, detail="Too many requests. Wait a minute and try again.")
    _hits[key] = recent + [now]
