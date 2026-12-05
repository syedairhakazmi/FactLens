"""Google Fact Check Tools: existing reviews of a claim

the api is free and needs a google cloud api key. a ClaimReview is a fact-checker's published rating: it is shown with
its publisher, rating, date and link. in enhanced mode a clear rating (true/false and their direct synonyms) can decide
the claim when it disagrees with the local verdict; caveated ratings (mostly true, half true, misleading, unsupported)
and the links themselves are context only. without a key the service is skipped with a short note; no request is made.
"""

import time

from app.online import config
from app.online.client import OnlineError, RateLimited, _elapsed_ms, cached, get_json

API_URL = "https://factchecktools.googleapis.com/v1alpha1/claims:search"
MAX_REVIEWS = 3

def _reviews (claim_text, language, limit):
    key = config.factcheck_api_key ()
    if not key:
        raise OnlineError ("not configured (set FACTLENS_GOOGLE_FACTCHECK_KEY to enable it)")
    params = {"query": (claim_text or "").strip () [:400], "pageSize": limit, "key": key}
    if language in ("en", "ur"):
        params ["languageCode"] = language
    data = get_json (API_URL, params, config.request_timeout ())
    claims = data.get ("claims", []) if isinstance (data, dict) else []
    items = []
    seen = set ()
    for claim in claims or []:
        for review in (claim.get ("claimReview") or []) [:2]:
            url = (review.get ("url") or "").strip ()
            title = (review.get ("title") or claim.get ("text") or "").strip ()
            if not title or url in seen:
                continue
            seen.add (url)
            publisher = ((review.get ("publisher") or {}).get ("name") or "").strip () or None
            items.append ({
                "kind": "fact_check",
                "title": title,
                "url": url or None,
                "publisher": publisher,
                "rating": (review.get ("textualRating") or "").strip () or None,
                "date": review.get ("reviewDate") or claim.get ("claimDate") or None,
                "language": claim.get ("languageCode") or None,
                "country": None,
                "note": "Existing fact-check: a clear rating is used by enhanced mode, other ratings are context.",
            })
            if len (items) >= limit:
                return items
    return items

def search (claim_text, is_urdu = False, limit = MAX_REVIEWS):
    # {"items": [...], "error": None or str, "elapsed_ms": int}; never raises
    started = time.perf_counter ()
    language = "ur" if is_urdu else "en"
    cache_key = ("factcheck", claim_text.strip ().lower (), language, limit)
    try:
        items = cached (cache_key, config.factcheck_cache_ttl (), lambda: _reviews (claim_text, language, limit))
        return {"items": items, "error": None, "elapsed_ms": _elapsed_ms (started)}
    except RateLimited as exc:
        return {"items": [], "error": "Google Fact Check Tools is rate-limiting requests: " + str (exc), "elapsed_ms": _elapsed_ms (started)}
    except OnlineError as exc:
        return {"items": [], "error": "Google Fact Check Tools: " + str (exc), "elapsed_ms": _elapsed_ms (started)}
    except Exception as exc:
        return {"items": [], "error": "Google Fact Check Tools failed: " + type (exc).__name__, "elapsed_ms": _elapsed_ms (started)}
