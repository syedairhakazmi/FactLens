"""shared http and cache helpers for the online services

errors are deliberately short and never include the request url: a fact check tools url carries the api key in its query.
"""

import threading
import time

class OnlineError (RuntimeError):
    # the service could not be reached, refused the request, or answered with something that is not json
    pass

class RateLimited (OnlineError):
    # the service asked the client to slow down (gdelt answers a burst with a plain-text 429)
    pass

def get_json (url, params, timeout):
    import httpx
    try:
        response = httpx.get (url, params = params, timeout = timeout)
    except httpx.HTTPError as exc:
        raise OnlineError (type (exc).__name__ + " while contacting the service") from exc
    if response.status_code == 429:
        raise RateLimited ("the service asked for fewer requests (HTTP 429)")
    if response.status_code >= 400:
        raise OnlineError ("the service answered HTTP " + str (response.status_code))
    content_type = response.headers.get ("content-type", "")
    if not content_type.startswith ("application/json"):
        # gdelt sends a plain-text throttle notice instead of json when it is overloaded
        raise OnlineError ("the service answered with a non-JSON response (likely throttled)")
    try:
        return response.json ()
    except ValueError as exc:
        raise OnlineError ("the service answered with invalid JSON") from exc

_CACHE = {}
_CACHE_LOCK = threading.Lock ()

def cached (key, ttl, produce):
    # memoize a successful service answer for ttl seconds. errors are never cached.
    now = time.time ()
    with _CACHE_LOCK:
        entry = _CACHE.get (key)
    if entry is not None and now - entry [0] < ttl:
        return entry [1]
    value = produce ()
    with _CACHE_LOCK:
        _CACHE [key] = (time.time (), value)
    return value

def clear_cache ():
    with _CACHE_LOCK:
        _CACHE.clear ()

def _elapsed_ms (started):
    return int (round ((time.perf_counter () - started) * 1000))
