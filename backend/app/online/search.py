"""run the configured online services for one claim and merge their results

the services are independent, so they run at the same time. each one returns its own error instead of raising, so a
missing key, a refused request or an empty result never breaks the analysis: the claim keeps its current verdict.
"""

import time
from concurrent.futures import ThreadPoolExecutor

from app.online import config, factcheck, gdelt

def configured_services ():
    return config.enabled_services ()

def _run (name, claim_text, is_urdu):
    if name == "gdelt":
        return gdelt.search (claim_text, is_urdu = is_urdu)
    if name == "factcheck":
        return factcheck.search (claim_text, is_urdu = is_urdu)
    return {"items": [], "error": "Unknown online service: " + name, "elapsed_ms": 0}

def search_online (claim_text, is_urdu = False, services = None):
    # {"checked", "services", "items", "fact_checks", "coverage", "errors", "elapsed_ms"}; never raises
    started = time.perf_counter ()
    names = configured_services () if services is None else [name for name in services if name in config.SERVICES]
    if not names:
        return {"checked": False, "services": [], "items": [], "fact_checks": [], "coverage": [],
                "errors": ["Online retrieval is not configured (FACTLENS_ONLINE_SERVICES)."], "elapsed_ms": 0}

    results = {}
    errors = []
    with ThreadPoolExecutor (max_workers = len (names), thread_name_prefix = "online") as pool:
        futures = {name: pool.submit (_run, name, claim_text, is_urdu) for name in names}
        for name, future in futures.items ():
            try:
                results [name] = future.result (timeout = config.request_timeout () + 10.0)
            except Exception as exc:
                results [name] = {"items": [], "error": name + " failed: " + type (exc).__name__, "elapsed_ms": 0}

    items = []
    for name in names:
        result = results.get (name) or {}
        items.extend (result.get ("items") or [])
        if result.get ("error"):
            errors.append (str (result ["error"]))
    fact_checks = [item for item in items if item.get ("kind") == "fact_check"]
    coverage = [item for item in items if item.get ("kind") == "coverage"]
    ordered = fact_checks + coverage
    return {
        "checked": True,
        "services": names,
        "items": ordered,
        "fact_checks": fact_checks,
        "coverage": coverage,
        "errors": errors,
        "elapsed_ms": int (round ((time.perf_counter () - started) * 1000)),
    }
