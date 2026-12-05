"""offline urdu -> english translation with IndicTrans2 (ai4bharat/indictrans2-indic-en-1B)

chosen over nllb-200 after scoring all three on the 1,012 FLORES-200 devtest sentences (urdu -> english):
    nllb-200-distilled-600M   chrF 59.7   names kept 66.4%
    nllb-200-distilled-1.3B   chrF 62.6   names kept 70.2%   (also added a sentence that was not in the input)
    indictrans2-indic-en-1B   chrF 63.9   names kept 70.3%
and on local names nllb got wrong (قائداعظم -> "Qaddafi", بادشاہی مسجد -> "Kingdom Mosque", کے ٹو -> "K-To").
only urdu -> english: english -> urdu (used for display) stays on nllb.

the model ships its own code (trust_remote_code), written for the older tuple format of the generation cache. current
transformers hands models a Cache object instead, which that code cannot read, unless the model class says it does not
support it (_supports_default_dynamic_cache -> False): then the model keeps its own tuple cache and beam search uses its
own _reorder_cache. with that, the cache works: 0.06 s per sentence instead of 0.25 s with the cache off, and on the
1,012 FLORES-200 sentences chrF (63.9) and names kept (70.3%) are unchanged; 9 sentences differ by a word from
half-precision rounding.
"""

import logging
import threading

logger = logging.getLogger (__name__)

INDICTRANS_MODEL = "ai4bharat/indictrans2-indic-en-1B"
_SOURCE_CODE = "urd_Arab"
_TARGET_CODE = "eng_Latn"

class IndicTransTranslator:
    def __init__ (self, device = None, batch_size = 16, num_beams = 2):
        # torch first: on windows some packages break torch's dlls if they are imported before it
        import torch
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        from app.translation.indictrans_processor import IndicProcessor

        self.torch = torch
        if device is None:
            device = "cuda" if torch.cuda.is_available () else "cpu"
        self.device = device
        self.batch_size = batch_size
        self.num_beams = num_beams
        dtype = torch.float16 if device == "cuda" else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained (INDICTRANS_MODEL, trust_remote_code = True)
        self.model = AutoModelForSeq2SeqLM.from_pretrained (INDICTRANS_MODEL, trust_remote_code = True, dtype = dtype).to (device)
        self.model.eval ()
        # keep the model on its own tuple cache (see the module notes)
        type (self.model)._supports_default_dynamic_cache = classmethod (lambda cls: False)
        self.processor = IndicProcessor (inference = True)

    def translate (self, sentences):
        # urdu sentences -> english sentences, same order
        if len (sentences) == 0:
            return []
        order = sorted (range (len (sentences)), key = lambda i: -len (sentences [i]))
        results = [""] * len (sentences)
        for start in range (0, len (order), self.batch_size):
            indices = order [start:start + self.batch_size]
            batch = self.processor.preprocess_batch ([sentences [i] for i in indices], src_lang = _SOURCE_CODE, tgt_lang = _TARGET_CODE)
            encoded = self.tokenizer (batch, truncation = True, padding = "longest", return_tensors = "pt").to (self.device)
            with self.torch.inference_mode ():
                generated = self.model.generate (**encoded, use_cache = True, min_length = 0, max_length = 256, num_beams = self.num_beams)
            decoded = self.tokenizer.batch_decode (generated, skip_special_tokens = True, clean_up_tokenization_spaces = True)
            decoded = self.processor.postprocess_batch (decoded, lang = _TARGET_CODE)
            for position, text in zip (indices, decoded):
                results [position] = text.strip ()
        return results

    def alternatives (self, sentence, count = 3):
        # the model's top `count` translations of one urdu sentence (beam search), best first, duplicates removed
        # the processor queues one placeholder map per preprocessed sentence and postprocess_batch takes one per output,
        # so the sentence is preprocessed once per requested output (otherwise postprocessing waits forever)
        batch = self.processor.preprocess_batch ([sentence] * count, src_lang = _SOURCE_CODE, tgt_lang = _TARGET_CODE)
        encoded = self.tokenizer (batch [:1], truncation = True, padding = "longest", return_tensors = "pt").to (self.device)
        with self.torch.inference_mode ():
            generated = self.model.generate (**encoded, use_cache = True, min_length = 0, max_length = 256,
                                             num_beams = max (4, count), num_return_sequences = count)
        decoded = self.tokenizer.batch_decode (generated, skip_special_tokens = True, clean_up_tokenization_spaces = True)
        decoded = self.processor.postprocess_batch (decoded, lang = _TARGET_CODE)
        unique = []
        for text in decoded:
            text = text.strip ()
            if len (text) > 0 and text.casefold () not in {u.casefold () for u in unique}:
                unique.append (text)
        return unique

_SHARED = None
_LOAD_FAILED = False
_LOAD_LOCK = threading.Lock ()
_RUN_LOCK = threading.Lock ()

def get_shared_indictrans ():
    # one model per process, loaded on first use; None when it cannot be loaded (callers then use nllb)
    global _SHARED, _LOAD_FAILED
    if _SHARED is not None or _LOAD_FAILED:
        return _SHARED
    with _LOAD_LOCK:
        if _SHARED is None and not _LOAD_FAILED:
            try:
                _SHARED = IndicTransTranslator ()
                logger.info ("urdu -> english translator ready: %s on %s", INDICTRANS_MODEL, _SHARED.device)
            except Exception as exc:
                _LOAD_FAILED = True
                logger.warning ("IndicTrans2 unavailable, using nllb for urdu -> english: %s", exc)
    return _SHARED

def is_urdu_question (sentence):
    # a question in the urdu original: it ends with the urdu or latin question mark, or opens with the yes/no question
    # particle کیا (at the start of a sentence کیا asks a question; elsewhere it is the verb "did / done")
    stripped = sentence.strip ()
    if stripped.endswith (("؟", "?")):
        return True
    first_word = stripped.split (maxsplit = 1) [0] if len (stripped) > 0 else ""
    return first_word == "کیا" and len (stripped.split ()) > 1

def keep_question (urdu_sentence, english_sentence):
    # the translation sometimes drops the question mark ("is it going to rain today"), and then the claim detector reads a
    # question as a statement. put it back when the urdu original is a question
    english = english_sentence.rstrip ()
    if len (english) == 0 or not is_urdu_question (urdu_sentence) or english.endswith ("?"):
        return english_sentence
    return english.rstrip (".!،۔ ") + "?"

def translate_ur_to_en_indictrans (text):
    # urdu text -> english text sentence by sentence, or None when the model is unavailable or fails
    from app.translation.nllb import split_sentences

    translator = get_shared_indictrans ()
    if translator is None:
        return None
    sentences = split_sentences (text)
    try:
        with _RUN_LOCK:
            translated = translator.translate (sentences)
    except Exception as exc:
        logger.warning ("IndicTrans2 translation failed: %s", exc)
        return None
    translated = [keep_question (urdu, english) for urdu, english in zip (sentences, translated)]
    result = " ".join (sentence for sentence in translated if len (sentence) > 0).strip ()
    return result if len (result) > 0 else None

def translate_ur_to_en_alternatives (text, count = 3):
    # other likely english readings of a one-sentence urdu text (best first), [] when unavailable. used to re-check a claim
    # whose first translation found no deciding evidence: small wording differences ("Penguins can fly" vs "The penguins
    # can fly") and ambiguous words (شیر: lion or tiger) change what evidence is found
    from app.translation.nllb import split_sentences

    sentences = split_sentences (text)
    if len (sentences) != 1:
        return []
    translator = get_shared_indictrans ()
    if translator is None:
        return []
    try:
        with _RUN_LOCK:
            readings = translator.alternatives (sentences [0], count)
    except Exception as exc:
        logger.warning ("IndicTrans2 alternatives failed: %s", exc)
        return []
    return [keep_question (sentences [0], reading) for reading in readings]
