"""offline english <-> urdu translation with nllb-200 (no api cost, uses the gpu when there is one)

shared by the runtime translator (app/translation/translator.py) and the corpus build script.
"""

import logging
import re
import threading

logger = logging.getLogger (__name__)

NLLB_MODEL = "facebook/nllb-200-distilled-600M"
NLLB_CODES = {"en": "eng_Latn", "ur": "urd_Arab"}

def split_sentences (text):
    # split on english and urdu sentence enders so each nllb input stays short
    if text is None:
        return []
    parts = re.split (r"(?<=[\.\!\?۔؟])\s+", text.strip ())
    sentences = []
    for part in parts:
        if len (part.strip ()) > 0:
            sentences.append (part.strip ())
    return sentences

class NllbTranslator:
    # offline nllb translator, uses the gpu with half precision when available
    def __init__ (self, device = None, batch_size = 16, num_beams = 2):
        import torch
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

        self.torch = torch
        if device is None:
            device = "cuda" if torch.cuda.is_available () else "cpu"
        self.device = device
        self.batch_size = batch_size
        self.num_beams = num_beams
        dtype = torch.float16 if device == "cuda" else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained (NLLB_MODEL)
        self.model = AutoModelForSeq2SeqLM.from_pretrained (NLLB_MODEL, dtype = dtype).to (device)
        self.model.eval ()

    def translate (self, sentences, source_lang, target_lang):
        if len (sentences) == 0:
            return []
        self.tokenizer.src_lang = NLLB_CODES [source_lang]
        target_token_id = self.tokenizer.convert_tokens_to_ids (NLLB_CODES [target_lang])

        # translate longest first so each batch has similar lengths, then restore order
        order = sorted (range (len (sentences)), key = lambda i: -len (sentences [i]))
        results = [""] * len (sentences)
        for start in range (0, len (order), self.batch_size):
            batch_indices = order [start:start + self.batch_size]
            batch_texts = [sentences [i] for i in batch_indices]
            encoded = self.tokenizer (batch_texts, return_tensors = "pt", padding = True, truncation = True, max_length = 256)
            encoded = encoded.to (self.device)
            with self.torch.inference_mode ():
                generated = self.model.generate (
                    **encoded,
                    forced_bos_token_id = target_token_id,
                    max_new_tokens = 256,
                    num_beams = self.num_beams,
                )
            decoded = self.tokenizer.batch_decode (generated, skip_special_tokens = True)
            for position, text in zip (batch_indices, decoded):
                results [position] = text.strip ()
        return results

    def translate_text (self, text, source_lang, target_lang):
        # translate a whole text sentence by sentence and join the result
        sentences = split_sentences (text)
        translated = self.translate (sentences, source_lang, target_lang)
        return " ".join (sentence for sentence in translated if len (sentence) > 0)

_SHARED_TRANSLATOR = None
_LOAD_FAILED = False
_LOAD_LOCK = threading.Lock ()
_RUN_LOCK = threading.Lock ()

def get_shared_translator ():
    # one model per process, loaded on first use; None when it cannot be loaded (callers then use the online api)
    global _SHARED_TRANSLATOR, _LOAD_FAILED
    if _SHARED_TRANSLATOR is not None or _LOAD_FAILED:
        return _SHARED_TRANSLATOR
    with _LOAD_LOCK:
        if _SHARED_TRANSLATOR is None and not _LOAD_FAILED:
            try:
                _SHARED_TRANSLATOR = NllbTranslator ()
                logger.info ("offline translator ready: %s on %s", NLLB_MODEL, _SHARED_TRANSLATOR.device)
            except Exception as exc:
                _LOAD_FAILED = True
                logger.warning ("offline translator unavailable, using the online api: %s", exc)
    return _SHARED_TRANSLATOR

def translate_offline (text, source_lang, target_lang):
    # offline translation of a text, or None when the model is unavailable or the language pair is unsupported
    if source_lang not in NLLB_CODES or target_lang not in NLLB_CODES:
        return None
    translator = get_shared_translator ()
    if translator is None:
        return None
    try:
        with _RUN_LOCK:
            result = translator.translate_text (text, source_lang, target_lang)
    except Exception as exc:
        logger.warning ("offline translation failed: %s", exc)
        return None
    if len (result.strip ()) == 0:
        return None
    return result.strip ()
