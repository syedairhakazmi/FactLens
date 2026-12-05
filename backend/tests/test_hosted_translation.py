import threading
import time

import httpx
import pytest

import app.api.main as api_main
import app.translation.hosted as hosted
import app.translation.nllb as nllb
import app.translation.translator as translator
from app.verification.verifier import VerificationResult

class _Response:
    def __init__ (self, content, finish = "stop", status = 200):
        self.content, self.finish, self.status = content, finish, status
    def raise_for_status (self):
        if self.status >= 400:
            raise RuntimeError ("http " + str (self.status))
    def json (self):
        return {"model": "m", "choices": [{"message": {"content": self.content}, "finish_reason": self.finish}]}

@pytest.fixture (autouse = True)
def _clean_state (monkeypatch):
    translator._TRANSLATION_CACHE.clear ()
    monkeypatch.setenv ("GROQ_API_KEY", "test-key")
    yield
    translator._TRANSLATION_CACHE.clear ()

def _post (monkeypatch, handler):
    calls = []
    def fake_post (url, json, headers, timeout):
        calls.append (json)
        return handler (json)
    monkeypatch.setattr (httpx, "post", fake_post)
    return calls

def _local_models_must_not_load (monkeypatch):
    monkeypatch.setattr (translator, "translate_ur_to_en_indictrans", lambda text: pytest.fail ("IndicTrans2 must not load"))
    monkeypatch.setattr (nllb, "get_shared_translator", lambda: pytest.fail ("NLLB must not load"))
    monkeypatch.setattr (translator, "translate_offline", lambda *args: pytest.fail ("local model must not run"))

def test_urdu_to_english_uses_the_hosted_model_and_keeps_the_local_one_off_the_gpu (monkeypatch):
    _local_models_must_not_load (monkeypatch)
    calls = _post (monkeypatch, lambda payload: _Response (' "Humans have 206 bones." '))
    assert translator.translate_ur_to_en ("انسان میں 206 ہڈیاں ہوتی ہیں۔") == "Humans have 206 bones."
    assert calls [0] ["messages"] [-1] == {"role": "user", "content": "انسان میں 206 ہڈیاں ہوتی ہیں۔"}
    assert "Urdu to English" in calls [0] ["messages"] [0] ["content"]
    assert calls [0] ["temperature"] == 0

def test_a_question_keeps_its_question_mark (monkeypatch):
    _local_models_must_not_load (monkeypatch)
    _post (monkeypatch, lambda payload: _Response ("Is it going to rain today"))
    assert translator.translate_ur_to_en ("کیا آج بارش ہوگی") == "Is it going to rain today?"

def test_english_to_urdu_uses_the_hosted_model (monkeypatch):
    _local_models_must_not_load (monkeypatch)
    _post (monkeypatch, lambda payload: _Response ("پیرس فرانس کا دارالحکومت ہے۔"))
    assert translator.translate_en_to_ur ("Paris is the capital of France.") == "پیرس فرانس کا دارالحکومت ہے۔"

def test_hosted_result_is_cached (monkeypatch):
    calls = _post (monkeypatch, lambda payload: _Response ("Hello."))
    assert translator.translate_ur_to_en ("ہیلو") == "Hello."
    assert translator.translate_ur_to_en ("ہیلو") == "Hello."
    assert len (calls) == 1

@pytest.mark.parametrize ("failure", ["timeout", "rate_limited", "cut_off", "empty"])
def test_hosted_failure_falls_back_to_indictrans (monkeypatch, failure):
    def handler (payload):
        if failure == "timeout":
            raise httpx.TimeoutException ("slow")
        if failure == "rate_limited":
            return _Response ("", status = 429)
        if failure == "cut_off":
            return _Response ("<think>still thinking", finish = "length")
        return _Response ("  ")
    _post (monkeypatch, handler)
    monkeypatch.setattr (translator, "translate_ur_to_en_indictrans", lambda text: "local:" + text)
    assert translator.translate_ur_to_en ("ہیلو") == "local:ہیلو"

def test_switched_off_never_calls_the_hosted_model (monkeypatch):
    monkeypatch.setenv ("FACTLENS_TRANSLATE_LLM", "0")
    monkeypatch.setattr (httpx, "post", lambda *args, **kwargs: pytest.fail ("hosted model must not be called"))
    monkeypatch.setattr (translator, "translate_ur_to_en_indictrans", lambda text: "local:" + text)
    assert translator.translate_ur_to_en ("ہیلو") == "local:ہیلو"

def test_without_a_key_nothing_is_hosted (monkeypatch):
    monkeypatch.delenv ("GROQ_API_KEY")
    monkeypatch.setattr (httpx, "post", lambda *args, **kwargs: pytest.fail ("hosted model must not be called"))
    monkeypatch.setattr (translator, "translate_ur_to_en_indictrans", lambda text: "local:" + text)
    assert translator.translate_ur_to_en ("ہیلو") == "local:ہیلو"

def test_translate_many_uses_the_hosted_model_and_only_falls_back_for_failures (monkeypatch):
    def handler (payload):
        text = payload ["messages"] [-1] ["content"]
        if text.startswith ("["):                          # the batch call fails, so the texts go one by one
            return _Response ("", status = 500)
        return _Response ("", status = 500) if text == "bad one." else _Response ("ur:" + text)
    _post (monkeypatch, handler)
    class FakeNllb:
        def translate (self, sentences, source_lang, target_lang):
            return ["nllb:" + sentence for sentence in sentences]
    monkeypatch.setattr (nllb, "get_shared_translator", lambda: FakeNllb ())
    result = translator.translate_many (["first one.", "bad one.", "third one."], "en", "ur")
    assert result == ["ur:first one.", "nllb:bad one.", "ur:third one."]

def test_alternatives_come_from_the_hosted_model (monkeypatch):
    monkeypatch.setattr (translator, "_alternatives_local", lambda text, count: pytest.fail ("IndicTrans2 must not load"))
    _post (monkeypatch, lambda payload: _Response ('["A lion is brave.", "A tiger is brave.", "A lion is brave."]'))
    assert translator.translate_ur_to_en_alternatives ("شیر بہادر ہوتا ہے۔", 3) == ["A lion is brave.", "A tiger is brave."]

def test_alternatives_fall_back_to_indictrans (monkeypatch):
    _post (monkeypatch, lambda payload: _Response ("not a list"))
    monkeypatch.setattr (translator, "_alternatives_local", lambda text, count: ["local reading"])
    assert translator.translate_ur_to_en_alternatives ("شیر بہادر ہوتا ہے۔", 3) == ["local reading"]

def test_several_sentences_have_no_alternatives (monkeypatch):
    monkeypatch.setattr (httpx, "post", lambda *args, **kwargs: pytest.fail ("not needed"))
    monkeypatch.setattr (translator, "_alternatives_local", lambda text, count: pytest.fail ("not needed"))
    assert translator.translate_ur_to_en_alternatives ("ایک۔ دو۔", 3) == []

# --- the other readings are checked at the same time ----------------------------------------------------------

def _decided (verdict):
    result = VerificationResult (verdict = verdict, confidence = 80, evidence_text = "E.", evidence_source = "S", reason = "r")
    return result, object (), False

def test_other_readings_run_at_the_same_time_and_keep_their_order (monkeypatch):
    # the readings only overlap when more than one claim worker is configured (the code default is one)
    monkeypatch.setenv ("FACTLENS_CLAIM_WORKERS", "4")
    monkeypatch.setattr (api_main, "translate_ur_to_en_alternatives", lambda text, count: ["Reading one.", "Reading two."])
    running, peak, lock = [0], [0], threading.Lock ()
    def chain (claim):
        with lock:
            running [0] += 1
            peak [0] = max (peak [0], running [0])
        time.sleep (0.3 if claim == "Reading one." else 0.05)
        with lock:
            running [0] -= 1
        return _decided ("Supported")
    monkeypatch.setattr (api_main, "_english_chain_for_reading", chain)
    reading, result, _passage, _wiki = api_main._decide_with_other_readings ("urdu", "First reading.")
    assert peak [0] == 2
    assert reading == "Reading one."      # the first reading wins even though the second finished first

def test_other_readings_one_after_another_with_one_worker (monkeypatch):
    monkeypatch.setenv ("FACTLENS_CLAIM_WORKERS", "1")
    monkeypatch.setattr (api_main, "translate_ur_to_en_alternatives", lambda text, count: ["Reading one.", "Reading two."])
    running, peak, lock = [0], [0], threading.Lock ()
    def chain (claim):
        with lock:
            running [0] += 1
            peak [0] = max (peak [0], running [0])
        with lock:
            running [0] -= 1
        return None
    monkeypatch.setattr (api_main, "_english_chain_for_reading", chain)
    assert api_main._decide_with_other_readings ("urdu", "First reading.") is None
    assert peak [0] == 1

def test_other_readings_disagreeing_still_decide_nothing (monkeypatch):
    monkeypatch.setattr (api_main, "translate_ur_to_en_alternatives", lambda text, count: ["Reading one.", "Reading two."])
    outcomes = {"Reading one.": _decided ("Supported"), "Reading two.": _decided ("Refuted")}
    monkeypatch.setattr (api_main, "_english_chain_for_reading", lambda claim: outcomes [claim])
    assert api_main._decide_with_other_readings ("urdu", "First reading.") == "disagree"

# --- rate limits ----------------------------------------------------------------------------------------------

class _RateLimited (_Response):
    def __init__ (self, retry_after, message = "Rate limit reached for model on tokens per day (TPD): Limit 200000, Used 199900"):
        super ().__init__ ("", status = 429)
        self.headers = {} if retry_after is None else {"retry-after": str (retry_after)}
        self.message = message
    def raise_for_status (self):
        error = httpx.HTTPStatusError ("429", request = None, response = self)
        raise error
    @property
    def status_code (self):
        return 429
    def json (self):
        return {"error": {"message": self.message}}

def test_short_rate_limit_is_retried_once (monkeypatch):
    import app.claims.llm_extractor as llm
    monkeypatch.setattr (llm.time, "sleep", lambda seconds: None)
    answers = [_RateLimited (1), _Response ("Hello.")]
    calls = _post (monkeypatch, lambda payload: answers.pop (0))
    assert translator.translate_ur_to_en ("ہیلو") == "Hello."
    assert len (calls) == 2

def test_long_rate_limit_is_not_waited_for_and_names_the_limit (monkeypatch, caplog):
    import app.claims.llm_extractor as llm
    monkeypatch.setattr (llm.time, "sleep", lambda seconds: pytest.fail ("must not wait for a per-day limit"))
    calls = _post (monkeypatch, lambda payload: _RateLimited (3000))
    monkeypatch.setattr (translator, "translate_ur_to_en_indictrans", lambda text: "local:" + text)
    with caplog.at_level ("WARNING", logger = "factlens"):
        assert translator.translate_ur_to_en ("ہیلو") == "local:ہیلو"
    assert len (calls) == 1
    assert "429" in caplog.text and "tokens per day" in caplog.text
    assert "test-key" not in caplog.text

def test_translation_asks_for_a_small_answer_limit (monkeypatch):
    calls = _post (monkeypatch, lambda payload: _Response ("Hello."))
    translator.translate_ur_to_en ("ہیلو")
    assert calls [0] ["max_tokens"] == 512

# --- several texts in one call -------------------------------------------------------------------------------

def test_translate_many_sends_all_texts_in_one_call (monkeypatch):
    import json
    _local_models_must_not_load (monkeypatch)
    calls = _post (monkeypatch, lambda payload: _Response (json.dumps (["ur:one", "ur:two", "ur:three"])))
    assert hosted.translate_many (["one", "two", "three"], "en", "ur") == ["ur:one", "ur:two", "ur:three"]
    assert len (calls) == 1
    assert json.loads (calls [0] ["messages"] [-1] ["content"]) == ["one", "two", "three"]

def test_translate_many_batch_with_wrong_length_falls_back_to_one_by_one (monkeypatch):
    import json
    def handler (payload):
        content = payload ["messages"] [-1] ["content"]
        if content.startswith ("["):                       # the batch call: one translation missing
            return _Response (json.dumps (["ur:one"]))
        return _Response ("ur:" + content)
    calls = _post (monkeypatch, handler)
    assert hosted.translate_many (["one", "two"], "en", "ur") == ["ur:one", "ur:two"]
    assert len (calls) == 3                                 # the batch, then one call per text

def test_translate_many_batch_failure_falls_back_to_one_by_one (monkeypatch):
    import json
    def handler (payload):
        content = payload ["messages"] [-1] ["content"]
        return _Response ("", status = 500) if content.startswith ("[") else _Response ("ur:" + content)
    _post (monkeypatch, handler)
    assert hosted.translate_many (["one", "two"], "en", "ur") == ["ur:one", "ur:two"]

def test_translate_many_splits_a_long_list_over_several_calls (monkeypatch):
    import json
    def handler (payload):
        content = payload ["messages"] [-1] ["content"]
        if content.startswith ("["):
            return _Response (json.dumps (["ur:" + t for t in json.loads (content)]))
        return _Response ("ur:" + content)                 # a text that is alone in its call
    calls = _post (monkeypatch, handler)
    texts = ["x" * 1500, "y" * 1500, "z" * 1500]           # 4000 characters per call at most: two together, one alone
    assert hosted.translate_many (texts, "en", "ur") == ["ur:" + t for t in texts]
    assert len (calls) == 2

def test_translator_translate_many_uses_one_hosted_call_and_caches (monkeypatch):
    import json
    _local_models_must_not_load (monkeypatch)
    calls = _post (monkeypatch, lambda payload: _Response (json.dumps (["ur:" + t for t in json.loads (payload ["messages"] [-1] ["content"])])))
    assert translator.translate_many (["first.", "second.", "third."], "en", "ur") == ["ur:first.", "ur:second.", "ur:third."]
    assert translator.translate_many (["first.", "second.", "third."], "en", "ur") == ["ur:first.", "ur:second.", "ur:third."]
    assert len (calls) == 1
