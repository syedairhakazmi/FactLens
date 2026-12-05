"""wikipedia lookup, the optional last step of verification

used only when the corpora (native, then pre-translated) cannot settle a claim.

why it does not simply search the claim: a claim that contains a wrong entity pulls up pages that agree
with it (confirmation bias). so it also searches with each named entity removed, which finds the page that
answers the question, and it splits page intros into single sentences so each can be judged on its own.

wikimedia rejects clients that do not say how to contact the operator, so the lookup needs
FACTLENS_WIKI_CONTACT (an email or a project url). without it, or when FACTLENS_WIKIPEDIA=0,
the lookup is switched off and returns nothing. api answers are cached on disk (FACTLENS_WIKI_CACHE=0 to skip).
"""

import json
import logging
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx

from app.retrieval.searcher import CorpusIndex
from app.verification.grounding import extract_anchors

logger = logging.getLogger (__name__)

WIKI_API_URL = "https://en.wikipedia.org/w/api.php"
REQUEST_TIMEOUT_SECONDS = 6.0
MAIN_QUERY_PAGES = 3
MASKED_QUERY_PAGES = 2
ENTITY_QUERY_PAGES = 1
MAX_PAGES = 8
MAX_SENTENCES_PER_PAGE = 8
MIN_SENTENCE_CHARS = 25
_CACHE_LIMIT = 256

_CACHE_PATH = os.path.join (os.path.dirname (__file__), "..", "..", "data", "wikipedia_cache.jsonl")
_PASSAGE_CACHE = {}
_API_CACHE = None
_WARNED_NO_CONTACT = False
_HTTP_CLIENT = None
_CLIENT_LOCK = threading.Lock ()
_CACHE_WRITE_LOCK = threading.Lock ()
# at most this many Wikipedia requests at the same time, however many claims are being checked (the live module checks several at once)
_HTTP_SLOTS = threading.BoundedSemaphore (6)

_DISAMBIGUATION_PATTERN = re.compile (r"\b(can|may) (also )?(mean|refer)\b|\brefers? to\b|\(disambiguation\)", re.I)

def is_enabled ():
    # off when switched off explicitly or when there is no contact for the user agent
    global _WARNED_NO_CONTACT
    if os.environ.get ("FACTLENS_WIKIPEDIA", "1") == "0":
        return False
    if len (os.environ.get ("FACTLENS_WIKI_CONTACT", "").strip ()) == 0:
        if not _WARNED_NO_CONTACT:
            logger.warning ("wikipedia lookup disabled: set FACTLENS_WIKI_CONTACT (email or project url) for the user agent")
            _WARNED_NO_CONTACT = True
        return False
    return True

def _user_agent ():
    contact = os.environ.get ("FACTLENS_WIKI_CONTACT", "").strip ()
    return "FactLens/1.0 (" + contact + ") python-httpx"

def _client ():
    # one shared client keeps connections open, so only the first call pays for the TLS handshake
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None:
        with _CLIENT_LOCK:
            if _HTTP_CLIENT is None:
                _HTTP_CLIENT = httpx.Client (timeout = REQUEST_TIMEOUT_SECONDS)
    return _HTTP_CLIENT

def _cache_enabled ():
    return os.environ.get ("FACTLENS_WIKI_CACHE", "1") != "0"

def _load_api_cache ():
    global _API_CACHE
    if _API_CACHE is None:
        _API_CACHE = {}
        path = os.path.abspath (_CACHE_PATH)
        if os.path.exists (path):
            with open (path, "r", encoding = "utf-8") as file:
                for line in file:
                    try:
                        record = json.loads (line)
                        _API_CACHE [record ["key"]] = record ["value"]
                    except (json.JSONDecodeError, KeyError):
                        continue
    return _API_CACHE

def _call_api (params):
    cache_key = json.dumps (params, sort_keys = True)
    if _cache_enabled () and cache_key in _load_api_cache ():
        return _load_api_cache () [cache_key]

    headers = {"User-Agent": _user_agent (), "Api-User-Agent": _user_agent ()}
    with _HTTP_SLOTS:
        response = _client ().get (WIKI_API_URL, params = params, headers = headers)
    response.raise_for_status ()
    value = response.json ()

    if _cache_enabled ():
        # claims are checked in parallel threads: one writer at a time keeps the cache file's lines whole
        with _CACHE_WRITE_LOCK:
            _load_api_cache () [cache_key] = value
            try:
                with open (os.path.abspath (_CACHE_PATH), "a", encoding = "utf-8") as file:
                    file.write (json.dumps ({"key": cache_key, "value": value}, ensure_ascii = False) + "\n")
            except OSError:
                pass
    return value

def build_queries (claim_text):
    # the claim itself, then the claim with each named entity removed (avoids confirmation bias)
    clean_claim = claim_text.strip ().rstrip (".!?")
    queries = [clean_claim]
    entities, _ = extract_anchors (clean_claim)
    for entity in entities [:3]:
        masked = re.sub (re.escape (entity), " ", clean_claim, flags = re.I)
        masked = re.sub (r"\s+", " ", masked).strip ()
        if len (masked.split ()) >= 2 and masked not in queries:
            queries.append (masked)
    return queries

def search_titles (query, limit = MAIN_QUERY_PAGES):
    # titles of the pages that best match one query
    clean_query = query.strip ().rstrip (".!?")
    if len (clean_query) == 0:
        return []
    data = _call_api ({
        "action": "query",
        "list": "search",
        "srsearch": clean_query,
        "srlimit": limit,
        "srnamespace": 0,
        "format": "json",
    })
    return [hit ["title"] for hit in data.get ("query", {}).get ("search", [])]

def find_titles (claim_text):
    # pages for the claim, for each masked version of it, and the page of each entity itself (the subject's own
    # page is the most authoritative source about it, and a long claim query often misses it).
    # the searches are independent web calls, so they run at the same time
    searches = []
    for number, query in enumerate (build_queries (claim_text)):
        searches.append ((query, MAIN_QUERY_PAGES if number == 0 else MASKED_QUERY_PAGES))
    entities, _ = extract_anchors (claim_text.strip ().rstrip (".!?"))
    for entity in entities [:3]:
        searches.append ((entity, ENTITY_QUERY_PAGES))

    with ThreadPoolExecutor (max_workers = len (searches)) as pool:
        results = list (pool.map (lambda search: search_titles (search [0], search [1]), searches))

    titles = []
    for found in results:
        for title in found:
            if title not in titles:
                titles.append (title)
    return titles [:MAX_PAGES]

def fetch_intros (titles):
    # plain-text intro section of each page, as (page_id, title, text)
    if len (titles) == 0:
        return []
    data = _call_api ({
        "action": "query",
        "prop": "extracts",
        "exintro": 1,
        "explaintext": 1,
        "redirects": 1,
        "titles": "|".join (titles),
        "format": "json",
    })
    pages = []
    for page in data.get ("query", {}).get ("pages", {}).values ():
        extract = page.get ("extract", "")
        if len (extract.strip ()) > 0:
            pages.append ((page.get ("pageid", 0), page.get ("title", ""), extract))
    return pages

def split_into_passages (page_id, title, text):
    # one passage per sentence of the intro; disambiguation and list-style pages are dropped
    flat_text = re.sub (r"\s+", " ", text).strip ()
    if _DISAMBIGUATION_PATTERN.search (flat_text [:250]):
        return []
    sentences = re.split (r"(?<=[\.\!\?])\s+(?=[A-Z0-9\"'])", flat_text)
    records = []
    for number, sentence in enumerate (sentences [:MAX_SENTENCES_PER_PAGE]):
        if len (sentence) < MIN_SENTENCE_CHARS:
            continue
        records.append ({
            "id": "wiki_" + str (page_id) + "_" + str (number),
            "title": title,
            "source": "Wikipedia: " + title,
            # the title is kept in the text so "he"/"it" style sentences still match the right page
            "text": title + ": " + sentence,
        })
    return records

def fetch_wikipedia_passages (claim_text):
    # sentence passages from the best wikipedia pages for the claim, empty when nothing is found or the lookup fails
    cache_key = claim_text.strip ().lower ()
    if cache_key in _PASSAGE_CACHE:
        return _PASSAGE_CACHE [cache_key]
    try:
        records = []
        for page_id, title, text in fetch_intros (find_titles (claim_text)):
            records.extend (split_into_passages (page_id, title, text))
    except Exception as exc:
        # offline, rate limited or blocked: the claim keeps its earlier verdict
        logger.warning ("wikipedia lookup failed: %s", exc)
        return []

    with _CACHE_WRITE_LOCK:
        if len (_PASSAGE_CACHE) >= _CACHE_LIMIT:
            _PASSAGE_CACHE.pop (next (iter (_PASSAGE_CACHE)), None)
        _PASSAGE_CACHE [cache_key] = records
    return records

def retrieve_wikipedia (claim_text, top_k = 8):
    # best wikipedia sentences for the claim, ranked like corpus passages (hybrid bm25 + embeddings)
    if not is_enabled ():
        return []
    records = fetch_wikipedia_passages (claim_text)
    if len (records) == 0:
        return []
    return CorpusIndex (records, is_urdu_corpus = False).search (claim_text, top_k = top_k)
