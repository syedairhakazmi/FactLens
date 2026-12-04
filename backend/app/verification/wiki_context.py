"""wikipedia evidence read in the context it was written in

a wikipedia sentence such as "It lies in the Mahalangur Himal and marks part of the China-Nepal border at its summit"
cannot be judged on its own: the nli model does not know what "It" is. this module resolves references inside a
candidate sentence with the trained coreference model (fastcoref), run over the page text up to that sentence:

- a mention is replaced only by a mention of the same cluster that the page text itself names earlier, never from the
  page title alone and never with anything the model did not link
- pronouns ("it", "its") and descriptions ("the mountain", "the country") are resolved; mentions that already
  contain a name are left alone
- the resolved sentence is only used for judging. the evidence shown to the user stays the original sentence

FACTLENS_WIKI_CONTEXT=0 switches it off.

cost: the coreference model is the most expensive step for a wikipedia claim (1.4 s for 8 candidates on a free gpu,
25-70 s when the gpu is overloaded), so it is only run when it can change something:
- a candidate with no pronoun and no description without a name ("Mount Everest is 8,849 metres tall.") is judged as
  written without a model call (spacy check, a few ms)
- results are cached by window text, so a page that several claims retrieve from is resolved once
- the window is the page's first sentences (which usually name the subject) plus the sentences just before the
  candidate, not the whole page up to it. FACTLENS_WIKI_CONTEXT_WINDOW sets how many sentences before the candidate
  are kept (default 10, 0 = no limit)
"""

from app.concurrency import MODEL_LOCK
import logging
import os
import re
import threading
from collections import OrderedDict

from app.coreference import resolver as _coref

logger = logging.getLogger ("factlens")

_RECORD_ID = re.compile (r"^wiki_(\d+)_(\d+)$")

# sentences always kept from the top of the page: the lead names the page's subject
_LEAD_SENTENCES = 2
_DEFAULT_PRECEDING = 10

# bump when the model or the resolution rules change, so stale cached results are not reused
_CACHE_VERSION = "lingmess-1"
_CACHE_SIZE = 4096
_cache = OrderedDict ()
_cache_lock = threading.Lock ()

# determiners that make a description refer back to something ("the mountain", "this country")
_REFERRING_DETERMINERS = {"the", "this", "that", "these", "those"}

def is_enabled ():
    return os.environ.get ("FACTLENS_WIKI_CONTEXT", "1") != "0"

def _preceding_limit ():
    try:
        return max (0, int (os.environ.get ("FACTLENS_WIKI_CONTEXT_WINDOW", str (_DEFAULT_PRECEDING))))
    except ValueError:
        return _DEFAULT_PRECEDING

def clear_cache ():
    with _cache_lock:
        _cache.clear ()

def _cache_get (key):
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end (key)
            return _cache [key]
    return None

def _cache_put (key, value):
    with _cache_lock:
        _cache [key] = value
        _cache.move_to_end (key)
        while len (_cache) > _CACHE_SIZE:
            _cache.popitem (last = False)

def needs_resolution (sentence):
    # True when the sentence has something the context step could replace: a personal pronoun or a description without
    # a name ("the mountain"). errs towards True: a needless model call costs time, a wrong skip costs a verdict
    try:
        doc = _coref._get_nlp () (sentence)
    except Exception:
        return True
    for token in doc:
        if token.tag_ in ("PRP", "PRP$") or token.lower_ in _coref._PRONOUN_TOKENS:
            return True
        # a demonstrative standing alone ("This is the highest peak")
        if token.pos_ == "PRON" and token.lower_ in _REFERRING_DETERMINERS:
            return True
    for chunk in doc.noun_chunks:
        if chunk [0].lower_ in _REFERRING_DETERMINERS and not any (_coref._is_name (t) for t in chunk):
            return True
    return False

def _bound (window):
    # the lead sentences plus the sentences just before the candidate (the candidate is the last item)
    limit = _preceding_limit ()
    if limit == 0 or len (window) <= _LEAD_SENTENCES + limit + 1:
        return window
    return window [:_LEAD_SENTENCES] + window [-(limit + 1):]

def _sentence (record):
    prefix = record ["title"] + ": "
    text = record ["text"]
    return text [len (prefix):] if text.startswith (prefix) else text

def page_window (records, passage_id):
    # sentences of the candidate's page up to and including the candidate, in page order, or None when the id is not
    # a wikipedia sentence id
    match = _RECORD_ID.match (passage_id or "")
    if not match:
        return None
    page, number = match.group (1), int (match.group (2))
    window = []
    for record in records:
        other = _RECORD_ID.match (record.get ("id", ""))
        if other and other.group (1) == page and int (other.group (2)) <= number:
            window.append ((int (other.group (2)), _sentence (record)))
    return [text for _, text in sorted (window)] or None

def _is_clean (span):
    # a usable replacement: brackets and quotes balanced (not "Albert Einstein (1879-1955")
    text = span.text
    return text.count ("(") == text.count (")") and text.count ('"') % 2 == 0

def _referent (mentions, before_target):
    # the name to put in: the shortest clean mention containing a name, among the mentions earlier in the window
    earlier = [m for m in mentions if m.start_char < before_target and not _coref._is_pronoun (m)]
    named = [_coref._clean_representative (m) for m in earlier if any (_coref._is_name (t) for t in m)]
    named = [m for m in named if _is_clean (m)]
    if named:
        return min (named, key = lambda m: len (m.text))
    clean = [_coref._clean_representative (m) for m in earlier]
    clean = [m for m in clean if _is_clean (m)]
    return clean [0] if clean else None

def resolve_in_context (window):
    # the last sentence of the window with its references resolved from the sentences before it (unchanged when the
    # model links nothing, is unavailable, or fails)
    return resolve_many_in_context ([window]) [0]

def resolve_many_in_context (windows):
    # resolve_in_context for several windows with ONE coreference model call (a call per sentence cost ~0.2 s on a free
    # gpu and much more when the gpu is nearly full)
    results = [window [-1] for window in windows]
    windows = [_bound (list (window)) for window in windows]
    pending, keys = [], {}
    for index, window in enumerate (windows):
        if len (window) < 2 or not needs_resolution (window [-1]):
            continue
        key = (_CACHE_VERSION, tuple (window))
        cached = _cache_get (key)
        if cached is not None:
            results [index] = cached
            continue
        # the same window twice in one call (two claims, same candidate) is sent to the model once
        if key in keys:
            keys [key].append (index)
            continue
        keys [key] = [index]
        pending.append (index)
    if not pending:
        return results
    model = _coref._get_model ()
    if model is None:
        return results
    texts = [" ".join (windows [index]) for index in pending]
    # which sentences cost a coreference call and how much text each one carries (candidates that need no model call or
    # were cached are counted, not listed)
    logger.info ("coreference context: %d candidates, %d sent to the model, %d without a reference or cached",
                 len (windows), len (pending), len (windows) - len (pending))
    for index in pending:
        logger.info ("coreference input: sentences=%d characters=%d candidate=%r", len (windows [index]),
                     len (texts [pending.index (index)]), windows [index] [-1] [:120])
    try:
        with MODEL_LOCK:
            predictions = model.predict (texts = texts)
            cluster_lists = [prediction.get_clusters (as_strings = False) for prediction in predictions]
    except Exception as exc:
        logger.warning ("context coreference failed: %s", exc)
        return results
    for index, text, clusters in zip (pending, texts, cluster_lists):
        try:
            results [index] = _apply_clusters (windows [index] [-1], text, clusters)
            _cache_put ((_CACHE_VERSION, tuple (windows [index])), results [index])
        except Exception as exc:
            logger.warning ("context coreference failed: %s", exc)
    _fill_duplicates (results, keys)
    return results

def _fill_duplicates (results, keys):
    for indexes in keys.values ():
        for index in indexes [1:]:
            results [index] = results [indexes [0]]

def _apply_clusters (target, text, clusters):
    # the target (last sentence of text) with each mention replaced by its referent from earlier in the text
    target_start = len (text) - len (target)
    doc = _coref._get_nlp () (text)
    replacements = []
    for cluster in clusters:
        mentions = [span for span in (_coref._to_span (doc, start, end) for start, end in sorted (cluster)) if span is not None]
        referent = _referent (mentions, target_start)
        if referent is None:
            continue
        for mention in mentions:
            if mention.start_char < target_start:
                continue
            if _coref._is_pronoun (mention):
                new_text = _coref._render (mention [0], referent, referent.text)
            elif not any (_coref._is_name (t) for t in mention):
                new_text = referent.text
            else:
                continue
            if new_text:
                replacements.append ((mention.start_char - target_start, mention.end_char - target_start, new_text))

    resolved = target
    used_until = len (target) + 1
    for start, end, new_text in sorted (replacements, reverse = True):
        if end > used_until:
            continue  # overlapping mentions: keep the first (rightmost) replacement only
        resolved = resolved [:start] + new_text + resolved [end:]
        used_until = start
    return resolved

def sentences_in_context (records, passages, sentence_of):
    # the sentence to judge for each passage: resolved in its page context when possible, else the sentence itself
    if not is_enabled ():
        return [sentence_of (p) for p in passages]
    windows = [page_window (records, passage.passage_id) or [sentence_of (passage)] for passage in passages]
    return resolve_many_in_context (windows)
