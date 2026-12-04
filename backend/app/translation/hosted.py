"""translation with the hosted language model (groq / openrouter, the same one that extracts claims)

why: IndicTrans2 (urdu -> english, ~2 GB) and NLLB (english -> urdu, ~1.2 GB) on the gpu leave no room for the english models on a
6 GB card, and every gpu model then runs ~20x slower (coreference 0.2 s -> 4-5 s per sentence). translating through the hosted
model keeps both translators off the gpu. the local models stay as the fallback when the hosted call fails (no key, rate limit,
timeout, cut-off answer): translator.py then loads them as before.

the user's text is sent to the hosted provider, as it already is for claim extraction. FACTLENS_TRANSLATE_LLM=0 switches it off;
FACTLENS_TRANSLATE_LLM_MODEL picks another hosted model for translation.
"""

import json
import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor

from app.claims import llm_extractor as _llm
from app.llm_profile import api_key, map_in_context

logger = logging.getLogger ("factlens")

_LANGUAGE_NAMES = {"ur": "Urdu", "en": "English"}
_SUPPORTED = {("ur", "en"), ("en", "ur")}

# at most this many translations at the same time (a few passages of evidence shown in urdu)
MAX_PARALLEL = 4

def supports (source_lang, target_lang):
    return (source_lang, target_lang) in _SUPPORTED

def is_enabled ():
    # a hosted model is configured for claims (a key is set and the backend is not forced to local) and translation is not off
    if os.environ.get ("FACTLENS_TRANSLATE_LLM", "1") == "0":
        return False
    name = _llm.backend ()
    return name in _llm.HOSTED and bool (api_key (_llm.HOSTED [name] ["key"]))

def _answer_limit (text):
    # room for the translation (urdu and english scripts take a few tokens per character at most) without reserving the full
    # default: a short sentence asks for 512, a long passage up to the hosted default
    return max (512, min (_llm.HOSTED_MAX_TOKENS, 4 * len (text)))

def _model ():
    return os.environ.get ("FACTLENS_TRANSLATE_LLM_MODEL") or None

def _translation_prompt (text, source_lang, target_lang):
    source, target = _LANGUAGE_NAMES [source_lang], _LANGUAGE_NAMES [target_lang]
    system = (
        "You are a professional translator. Translate the user's text from " + source + " to " + target + ". "
        "Keep the meaning, every name, number and date, and the sentence structure exactly as written: do not add, explain, "
        "shorten or correct anything, even if the text states something false. A question stays a question. "
        "Answer with the translation only, with no quotes and no notes."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": text}]

def _clean (answer):
    # the translation without wrapping quotes the model sometimes adds
    answer = (answer or "").strip ()
    if len (answer) >= 2 and answer [0] == answer [-1] and answer [0] in "\"'":
        answer = answer [1:-1].strip ()
    return answer or None

def translate (text, source_lang, target_lang):
    # the translated text, or None when hosted translation is off or the call failed (the caller then uses the local model)
    clean_text = (text or "").strip ()
    if len (clean_text) == 0 or not supports (source_lang, target_lang) or not is_enabled ():
        return None
    answer = _llm.ask_hosted_messages (_llm.backend (), _translation_prompt (clean_text, source_lang, target_lang),
                                       what = "translation " + source_lang + "->" + target_lang, model = _model (),
                                       max_tokens = _answer_limit (clean_text))
    result = _clean (answer)
    if result is None:
        return None
    if source_lang == "ur" and target_lang == "en":
        # the translation sometimes drops the question mark, and the claim detector then reads a question as a statement
        from app.translation.indictrans import keep_question
        result = keep_question (clean_text, result)
    return result

# one call may carry this many characters of text; more is split over several calls (the answer has to fit in the token limit)
MAX_BATCH_CHARACTERS = 4000

def _translate_batch (texts, source_lang, target_lang):
    # all texts in ONE call (a json list in, a json list out), or None when the call failed or the answer is not a list of the
    # same length with a translation for every text. one call instead of one per text saves requests, which is what a free
    # tier's per-minute limit counts
    source, target = _LANGUAGE_NAMES [source_lang], _LANGUAGE_NAMES [target_lang]
    system = (
        "You are a professional translator. The user sends a JSON list of " + source + " texts. Translate each text to " + target + ". "
        "Keep the meaning, every name, number and date, and the sentence structure exactly as written: do not add, explain, shorten, "
        "merge or correct anything, even if a text states something false. Answer only with a JSON list of strings with exactly "
        "one translation per text, in the same order."
    )
    messages = [{"role": "system", "content": system}, {"role": "user", "content": json.dumps (list (texts), ensure_ascii = False)}]
    total = sum (len (text) for text in texts)
    answer = _llm.ask_hosted_messages (_llm.backend (), messages, what = "translation batch " + source_lang + "->" + target_lang,
                                       model = _model (), max_tokens = max (512, min (4096, 4 * total)))
    if answer is None:
        return None
    found = re.search (r"\[.*\]", answer, re.S)
    try:
        items = json.loads (found.group (0)) if found else None
    except Exception:
        items = None
    if not isinstance (items, list) or len (items) != len (texts) or not all (isinstance (item, str) and item.strip () for item in items):
        logger.warning ("translation batch (%s) did not return one translation per text, translating them one by one", _llm.backend ())
        return None
    results = [item.strip () for item in items]
    if source_lang == "ur" and target_lang == "en":
        from app.translation.indictrans import keep_question
        results = [keep_question (text, result) for text, result in zip (texts, results)]
    return results

def translate_many (texts, source_lang, target_lang):
    # translations of several texts, same order; None for any text that could not be translated. texts go together in one call
    # (a few calls when they are many or long); if a batch fails, its texts are translated one by one, a few at the same time
    if len (texts) == 0:
        return []
    if len (texts) == 1:
        return [translate (texts [0], source_lang, target_lang)]
    results = [None] * len (texts)
    groups, current, size = [], [], 0
    for index, text in enumerate (texts):
        if current and size + len (text) > MAX_BATCH_CHARACTERS:
            groups.append (current)
            current, size = [], 0
        current.append (index)
        size += len (text)
    if current:
        groups.append (current)
    leftovers = []
    for group in groups:
        translated = _translate_batch ([texts [index] for index in group], source_lang, target_lang) if len (group) > 1 else None
        if translated is None:
            leftovers.extend (group)
        else:
            for index, result in zip (group, translated):
                results [index] = result
    if leftovers:
        with ThreadPoolExecutor (max_workers = min (MAX_PARALLEL, len (leftovers))) as pool:
            for index, result in zip (leftovers, map_in_context (pool, lambda i: translate (texts [i], source_lang, target_lang), leftovers)):
                results [index] = result
    return results

def alternatives (text, count = 3):
    # up to `count` different english readings of a one-sentence urdu text (best first), or None when hosted translation is off or
    # failed. used to re-check a claim whose first translation found no deciding evidence: ambiguous words and small wording
    # differences change what evidence is found
    clean_text = (text or "").strip ()
    if len (clean_text) == 0 or count < 1 or not is_enabled ():
        return None
    system = (
        "You are a professional translator. Give " + str (count) + " different plausible English translations of the Urdu "
        "sentence the user sends, best first. They should differ in how an ambiguous word or the wording is read (for example a "
        "word with two meanings), but each one must keep every name, number and date and must not add or correct anything. "
        "Answer only with a JSON list of strings."
    )
    answer = _llm.ask_hosted_messages (_llm.backend (), [{"role": "system", "content": system}, {"role": "user", "content": clean_text}],
                                       what = "translation alternatives", model = _model ())
    if answer is None:
        return None
    readings = _llm.parse_claims (answer)
    if not readings:
        return None
    from app.translation.indictrans import keep_question
    return [keep_question (clean_text, reading) for reading in readings [:count]]
