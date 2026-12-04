import os

import httpx

from app.translation import hosted
from app.translation.nllb import translate_offline
from app.translation.indictrans import translate_ur_to_en_indictrans
from app.translation.indictrans import translate_ur_to_en_alternatives as _alternatives_local

# map standard verdicts and statuses to urdu
VERDICT_URDU = {
    "Supported": "تصدیق شدہ",
    "Refuted": "مسترد شدہ",
    "Not Enough Evidence": "ناکافی شواہد",
    "Mixed": "ملا جلا",
    "Not Applicable": "ناقابل اطلاق",
    "Opinion": "رائے",
    "Non-Checkable": "ناقابل تصدیق",
    "Fact": "حقیقی دعویٰ",
}

# map common pipeline reason explanations to urdu
REASON_URDU = {
    "Sentence fragment is too brief to form a complete checkable assertion": "یہ جملہ مکمل قابل تصدیق دعویٰ بنانے کے لیے بہت مختصر ہے۔",
    "Questions are inquiries rather than verifiable factual claims": "سوالات معلومات کے حصول کے لیے ہوتے ہیں، قابل تصدیق دعوے نہیں۔",
    "Imperatives and requests are not factual claims": "احکامات اور درخواستیں حقائق پر مبنی دعوے نہیں ہوتیں۔",
    "Sentence lacks content words (nouns, adjectives, or verbs) to form a meaningful assertion": "جملے میں بامعنی دعویٰ بنانے کے لیے بنیادی الفاظ (اسم، صفت یا فعل) موجود نہیں ہیں۔",
    "Sentence lacks a verb or predicate to form a checkable assertion": "جملے میں قابل تصدیق دعویٰ بنانے کے لیے کوئی فعل موجود نہیں ہے۔",
    "Exclamatory phrase expresses subjective opinion": "یہ جملہ ذاتی رائے کا اظہار کرتا ہے۔",
    "Factual claim - sent for verification.": "حقائق پر مبنی دعویٰ - تصدیق کے لیے بھیجا گیا۔",
}

def is_urdu (text):
    # detect if text contains urdu arabic unicode characters
    if text is None:
        return False
    urdu_chars = 0
    total_letters = 0
    for char in text:
        if not char.isspace ():
            total_letters = total_letters + 1
            code = ord (char)
            # check arabic and urdu presentation form unicode blocks
            if (0x0600 <= code <= 0x06FF) or (0x0750 <= code <= 0x077F) or (0xFB50 <= code <= 0xFDFF) or (0xFE70 <= code <= 0xFEFF):
                urdu_chars = urdu_chars + 1
    if total_letters > 0 and (urdu_chars / total_letters) > 0.20:
        return True
    return False

# recent translations, so the same text (a claim checked again, a wikipedia sentence that is evidence for several claims) is
# not translated twice. only offline results are kept: an online-api failure must not be remembered
_TRANSLATION_CACHE = {}
_TRANSLATION_CACHE_SIZE = 2048

def translate_text (text, source_lang = "ur", target_lang = "en"):
    key = (text.strip (), source_lang, target_lang, os.environ.get ("FACTLENS_TRANSLATOR", "auto"))
    cached = _TRANSLATION_CACHE.get (key)
    if cached is not None:
        return cached
    result, offline = _translate_uncached (text, source_lang, target_lang)
    if offline and result:
        if len (_TRANSLATION_CACHE) >= _TRANSLATION_CACHE_SIZE:
            _TRANSLATION_CACHE.pop (next (iter (_TRANSLATION_CACHE)))
        _TRANSLATION_CACHE [key] = result
    return result

def translate_many (texts, source_lang = "en", target_lang = "ur"):
    # translations of several texts, same order. cached ones are reused; the rest go to nllb in ONE batch, which costs about a
    # tenth per sentence of translating them one at a time. anything the batch cannot do falls back to translate_text
    results = [None] * len (texts)
    pending = []
    choice = os.environ.get ("FACTLENS_TRANSLATOR", "auto")
    for index, text in enumerate (texts):
        clean = (text or "").strip ()
        if len (clean) == 0:
            results [index] = clean
            continue
        cached = _TRANSLATION_CACHE.get ((clean, source_lang, target_lang, choice))
        if cached is not None:
            results [index] = cached
        else:
            pending.append (index)

    # hosted model first, a few texts at the same time; whatever it cannot translate goes on to the local models below
    if pending and choice == "auto" and hosted.supports (source_lang, target_lang) and hosted.is_enabled ():
        done = hosted.translate_many ([texts [index].strip () for index in pending], source_lang, target_lang)
        still_pending = []
        for index, translated in zip (pending, done):
            if translated:
                results [index] = translated
                _TRANSLATION_CACHE [(texts [index].strip (), source_lang, target_lang, choice)] = translated
            else:
                still_pending.append (index)
        pending = still_pending

    uses_indictrans = choice == "auto" and source_lang == "ur" and target_lang == "en"
    if pending and choice != "api" and not uses_indictrans:
        from app.translation import nllb
        translator = nllb.get_shared_translator ()
        if translator is not None:
            pieces = [nllb.split_sentences (texts [index].strip ()) for index in pending]
            flat = [sentence for sentence_list in pieces for sentence in sentence_list]
            try:
                with nllb._RUN_LOCK:
                    translated = translator.translate (flat, source_lang, target_lang)
            except Exception:
                translated = None
            if translated is not None:
                position = 0
                for index, sentence_list in zip (pending, pieces):
                    joined = " ".join (t for t in translated [position:position + len (sentence_list)] if len (t) > 0).strip ()
                    position += len (sentence_list)
                    if len (joined) > 0:
                        results [index] = joined
                        _TRANSLATION_CACHE [(texts [index].strip (), source_lang, target_lang, choice)] = joined

    for index in range (len (texts)):
        if results [index] is None:
            results [index] = translate_text (texts [index], source_lang, target_lang)
    return results

def _translate_uncached (text, source_lang, target_lang):
    # (translation, came from an offline model)
    # translate offline: urdu -> english with IndicTrans2 (most accurate on FLORES-200, see indictrans.py), everything
    # else and any IndicTrans2 failure with nllb; the online api is only a fallback.
    # FACTLENS_TRANSLATOR=nllb skips IndicTrans2, FACTLENS_TRANSLATOR=api forces the online api
    clean_text = text.strip ()
    if len (clean_text) == 0:
        return clean_text, False

    choice = os.environ.get ("FACTLENS_TRANSLATOR", "auto")
    if choice == "auto":
        # the hosted model first: it keeps IndicTrans2 / NLLB (and their gpu memory) out of the picture. a deterministic
        # result, so it is cached like an offline one
        hosted_result = hosted.translate (clean_text, source_lang, target_lang)
        if hosted_result is not None:
            return hosted_result, True
    if choice == "auto" and source_lang == "ur" and target_lang == "en":
        indictrans_result = translate_ur_to_en_indictrans (clean_text)
        if indictrans_result is not None:
            return indictrans_result, True

    if choice != "api":
        offline_result = translate_offline (clean_text, source_lang, target_lang)
        if offline_result is not None:
            return offline_result, True

    return _translate_online (clean_text, source_lang, target_lang), False

def _translate_online (clean_text, source_lang, target_lang):
    # translate text using the free mymemory api, returns the original text when it fails
    try:
        url = "https://api.mymemory.translated.net/get"
        headers = {"User-Agent": "FactLens-FYP/1.0"}
        langpair = f"{source_lang}|{target_lang}"
        params = {"q": clean_text, "langpair": langpair}
        response = httpx.get (url, params = params, headers = headers, timeout = 5.0)
        if response.status_code == 200:
            data = response.json ()
            translated_result = data.get ("responseData", {}).get ("translatedText", "")
            if len (translated_result.strip ()) > 0 and "MYMEMORY WARNING" not in translated_result:
                return translated_result.strip ()
    except Exception:
        pass

    return clean_text

def translate_ur_to_en (text):
    # convenience helper to translate urdu to english
    return translate_text (text, source_lang = "ur", target_lang = "en")

def translate_ur_to_en_alternatives (text, count = 3):
    # other likely english readings of a one-sentence urdu text (best first), [] when unavailable: from the hosted model when
    # it is configured, else (or when it fails) from IndicTrans2's beam search
    if os.environ.get ("FACTLENS_TRANSLATOR", "auto") == "auto" and hosted.is_enabled ():
        from app.translation.nllb import split_sentences
        if len (split_sentences (text)) != 1:
            return []
        found = hosted.alternatives (text, count)
        if found:
            return found
    return _alternatives_local (text, count)

def translate_en_to_ur (text):
    # convenience helper to translate english to urdu
    return translate_text (text, source_lang = "en", target_lang = "ur")

def get_urdu_verdict (verdict):
    # get urdu label for a verdict
    if verdict in VERDICT_URDU:
        return VERDICT_URDU [verdict]
    return verdict

def get_urdu_reason (reason):
    # get urdu translation for an explanation reason
    if reason in REASON_URDU:
        return REASON_URDU [reason]
    return reason
