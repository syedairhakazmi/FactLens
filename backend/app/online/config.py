"""settings for the online retrieval services (all optional, all from the environment)

the keys are read on every call, so a test can set or remove them without reloading the module.
"""

import os

SERVICES = ("gdelt", "factcheck")
DEFAULT_SERVICES = "gdelt,factcheck"

def _float_env (name, default):
    try:
        value = float (os.environ.get (name, "").strip ())
    except ValueError:
        return default
    return value if value >= 0 else default

def enabled_services ():
    # the services the enhanced mode may call, in the order they are configured. unknown names are ignored.
    raw = os.environ.get ("FACTLENS_ONLINE_SERVICES", DEFAULT_SERVICES)
    names = [name.strip ().lower () for name in raw.split (",") if name.strip ()]
    chosen = []
    for name in names:
        if name in SERVICES and name not in chosen:
            chosen.append (name)
    return chosen

def factcheck_api_key ():
    return os.environ.get ("FACTLENS_GOOGLE_FACTCHECK_KEY", "").strip ()

def request_timeout ():
    return _float_env ("FACTLENS_ONLINE_TIMEOUT", 12.0)

def gdelt_timespan ():
    # how far back gdelt is searched: the doc api keeps a rolling window (roughly three months)
    value = os.environ.get ("FACTLENS_GDELT_TIMESPAN", "30d").strip ()
    return value or "30d"

def gdelt_min_interval ():
    # gdelt asks clients to send at most one request every 5 seconds
    return _float_env ("FACTLENS_GDELT_MIN_INTERVAL", 5.0)

def cache_ttl ():
    return _float_env ("FACTLENS_ONLINE_CACHE_TTL", 3600.0)

def factcheck_cache_ttl ():
    return _float_env ("FACTLENS_FACTCHECK_CACHE_TTL", 21600.0)
