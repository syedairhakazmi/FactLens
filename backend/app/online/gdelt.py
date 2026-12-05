"""GDELT DOC 2.0 discovery: who reported on a claim, as headline + link only

GDELT's metadata may be used freely with attribution. the articles themselves are not fetched: bbc, reuters, cnn and
al jazeera do not permit automated text extraction, so their coverage is shown as a link, never used to decide a verdict.

the api has no key but asks for at most one request every five seconds; bursts get a plain-text 429. answers are cached,
and most claims will be served from the cache.
"""

import re
import threading
import time

from app.concurrency import load_once
from app.online import config
from app.online.client import OnlineError, RateLimited, _elapsed_ms, cached, get_json

API_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
MAX_RECORDS = 8
GENERIC_TERMS = {
    "people", "year", "years", "time", "today", "week", "month", "country", "world", "government",
    "claim", "claims", "news", "report", "reports", "state", "states", "city", "countries", "according",
}

@load_once
def _get_nlp ():
    import spacy
    return spacy.load ("en_core_web_sm")

def build_query (claim_text, is_urdu = False):
    # 3-6 key terms: named entities (quoted when multi-word), numbers and dates, then the strongest nouns.
    # whole sentences rarely match because gdelt ands every term.
    try:
        doc = _get_nlp () (claim_text)
    except Exception:
        doc = None
    terms = []
    seen = set ()
    if doc is not None:
        for entity in doc.ents:
            if entity.label_ not in ("PERSON", "ORG", "GPE", "LOC", "DATE", "EVENT", "NORP", "FAC", "CARDINAL", "PERCENT"):
                continue
            term = entity.text.strip (" .,;:\"'()")
            if len (term) < 3 or term.lower () in seen:
                continue
            seen.add (term.lower ())
            terms.append ('"' + term + '"' if " " in term else term)
        for token in doc:
            if token.like_num and token.text not in seen:
                seen.add (token.text)
                terms.append (token.text)
            elif token.pos_ in ("NOUN", "PROPN") and not token.is_stop and token.lower_ not in GENERIC_TERMS and token.text not in seen:
                seen.add (token.text)
                terms.append (token.lemma_.lower () if token.lemma_ else token.lower_)
    if len (terms) == 0:
        terms = [word.strip (".,;:") for word in (claim_text or "").split ()[:4] if len (word.strip (".,;:")) > 2]
    query = " ".join (terms [:6]).strip ()
    if is_urdu:
        # the claim is English (translated); gdelt matches English terms against its machine translation of Urdu articles
        query = (query + " sourcelang:urdu").strip ()
    return query

def _strip_tracking (url):
    # drop tracking parameters and fragments so the same article is not counted twice
    if not url:
        return url
    url = url.split ("#", 1) [0]
    base, _, query = url.partition ("?")
    kept = [part for part in query.split ("&") if part and not part.lower ().startswith (("utm_", "fbclid", "gclid"))]
    return base + ("?" + "&".join (kept) if kept else "")

_SLOT_LOCK = threading.Lock ()
_LAST_REQUEST = [0.0]

def _wait_for_slot ():
    # one request per interval across the whole process, however many claims are being checked at once
    interval = config.gdelt_min_interval ()
    with _SLOT_LOCK:
        delay = _LAST_REQUEST [0] + interval - time.monotonic ()
        if delay > 0:
            time.sleep (delay)
        _LAST_REQUEST [0] = time.monotonic ()

def _articles (claim_text, is_urdu, limit):
    query = build_query (claim_text, is_urdu)
    if not query:
        return []
    params = {
        "query": query,
        "mode": "artlist",
        "format": "json",
        "maxrecords": MAX_RECORDS,
        "timespan": config.gdelt_timespan (),
        "sort": "hybridrel",
    }
    _wait_for_slot ()
    data = get_json (API_URL, params, config.request_timeout ())
    articles = data.get ("articles", []) if isinstance (data, dict) else []
    items = []
    seen = set ()
    for article in articles or []:
        title = (article.get ("title") or "").strip ()
        url = _strip_tracking ((article.get ("url") or "").strip ())
        if not title or not url:
            continue
        key = (url, re.sub (r"\s+", " ", title).lower ())
        if key in seen:
            continue
        seen.add (key)
        items.append ({
            "kind": "coverage",
            "title": title,
            "url": url,
            "publisher": article.get ("domain") or None,
            "rating": None,
            "date": article.get ("seendate") or None,
            "language": article.get ("language") or None,
            "country": article.get ("sourcecountry") or None,
            "note": "Discovered via GDELT (gdeltproject.org) - headline and link only; not used for the verdict.",
        })
        if len (items) >= limit:
            break
    return items

def search (claim_text, is_urdu = False, limit = 5):
    # {"items": [...], "error": None or str, "elapsed_ms": int}; never raises
    started = time.perf_counter ()
    cache_key = ("gdelt", claim_text.strip ().lower (), bool (is_urdu), config.gdelt_timespan (), limit)
    try:
        items = cached (cache_key, config.cache_ttl (), lambda: _articles (claim_text, is_urdu, limit))
        return {"items": items, "error": None, "elapsed_ms": _elapsed_ms (started)}
    except RateLimited as exc:
        return {"items": [], "error": "GDELT is rate-limiting requests: " + str (exc) + ". Try again in a few seconds.", "elapsed_ms": _elapsed_ms (started)}
    except OnlineError as exc:
        return {"items": [], "error": "GDELT discovery was unavailable: " + str (exc), "elapsed_ms": _elapsed_ms (started)}
    except Exception as exc:
        return {"items": [], "error": "GDELT discovery failed: " + type (exc).__name__, "elapsed_ms": _elapsed_ms (started)}
