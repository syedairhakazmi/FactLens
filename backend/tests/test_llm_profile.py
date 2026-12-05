import httpx
import pytest

import app.api.main as api_main
import app.claims.llm_extractor as llm
import app.translation.hosted as hosted
import app.translation.translator as translator
from app import llm_profile
from app.coreference import resolver
from app.llm_profile import use_profile
from app.verification.verifier import VerificationResult

MAIN, LIVE = "main-key-123", "live-key-456"

@pytest.fixture (autouse = True)
def _keys (monkeypatch):
    monkeypatch.setenv ("GROQ_API_KEY", MAIN)
    monkeypatch.setenv ("GROQ_API_KEY_LIVE", LIVE)
    translator._TRANSLATION_CACHE.clear ()
    yield
    translator._TRANSLATION_CACHE.clear ()

class _Answer:
    def __init__ (self, content):
        self.content = content
    def raise_for_status (self):
        pass
    def json (self):
        return {"model": "m", "choices": [{"message": {"content": self.content}, "finish_reason": "stop"}]}

def _record_keys (monkeypatch, reply = "Hello."):
    seen = []
    def fake_post (url, json, headers, timeout):
        seen.append (headers ["Authorization"])
        return _Answer (reply (json) if callable (reply) else reply)
    monkeypatch.setattr (httpx, "post", fake_post)
    return seen

def test_the_main_app_uses_the_main_key ():
    assert llm_profile.current () == "default"
    assert llm_profile.api_key ("GROQ_API_KEY") == MAIN

def test_the_live_profile_uses_its_own_key ():
    with use_profile ("live"):
        assert llm_profile.api_key ("GROQ_API_KEY") == LIVE
    assert llm_profile.current () == "default" and llm_profile.api_key ("GROQ_API_KEY") == MAIN

def test_the_live_profile_falls_back_to_the_main_key_when_its_own_is_empty (monkeypatch):
    monkeypatch.setenv ("GROQ_API_KEY_LIVE", "  ")
    with use_profile ("live"):
        assert llm_profile.api_key ("GROQ_API_KEY") == MAIN

def test_main_profile_never_uses_the_live_key (monkeypatch):
    monkeypatch.delenv ("GROQ_API_KEY")
    assert llm_profile.api_key ("GROQ_API_KEY") == "" and llm.backend () == "local"

def test_translation_sends_the_key_of_the_profile (monkeypatch):
    seen = _record_keys (monkeypatch)
    assert hosted.translate ("ہیلو", "ur", "en") == "Hello."
    with use_profile ("live"):
        hosted.translate ("خدا حافظ", "ur", "en")
    assert seen == ["Bearer " + MAIN, "Bearer " + LIVE]

def test_translation_in_helper_threads_keeps_the_live_key (monkeypatch):
    # translate_many falls back to one call per text in a thread pool when the batch answer is not a list
    seen = _record_keys (monkeypatch, reply = lambda payload: "not a json list")
    with use_profile ("live"):
        assert hosted.translate_many (["one", "two", "three"], "en", "ur") == ["not a json list"] * 3
    assert seen and set (seen) == {"Bearer " + LIVE}

def test_without_any_key_the_live_profile_translates_locally (monkeypatch):
    monkeypatch.delenv ("GROQ_API_KEY")
    monkeypatch.delenv ("GROQ_API_KEY_LIVE")
    monkeypatch.setattr (httpx, "post", lambda *args, **kwargs: pytest.fail ("no key: nothing may be sent"))
    with use_profile ("live"):
        assert hosted.is_enabled () is False

def test_live_claims_come_from_the_rule_based_splitter (monkeypatch):
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM", "1")
    seen = _record_keys (monkeypatch, reply = '["Paris is in France."]')
    with use_profile ("live"):
        assert llm.extract_claims_with_llm ("Paris is in France.") is None
    assert seen == []
    assert llm.extract_claims_with_llm ("Paris is in France.") == ["Paris is in France."]    # the main app still uses the model
    assert seen == ["Bearer " + MAIN]

def test_live_claims_can_use_the_model_when_switched_on (monkeypatch):
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM", "1")
    monkeypatch.setenv ("FACTLENS_LIVE_CLAIM_LLM", "1")
    seen = _record_keys (monkeypatch, reply = '["Paris is in France."]')
    with use_profile ("live"):
        assert llm.extract_claims_with_llm ("Paris is in France.") == ["Paris is in France."]
    assert seen == ["Bearer " + LIVE]

def test_the_profile_follows_the_claim_and_readings_pools_of_the_app (monkeypatch):
    # a live request: the checks of its claims run in the app's thread pools and must still see the live profile
    recorded = []
    monkeypatch.setattr (resolver, "_get_model", lambda: None)
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "retrieve_translated", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "verify_claim", lambda claim, passage: VerificationResult (
        verdict = "Not Enough Evidence", confidence = 50, evidence_text = None, evidence_source = None, reason = "No evidence."))
    def wikipedia (claim):
        recorded.append (llm_profile.current ())
        return None, None
    monkeypatch.setattr (api_main, "verify_with_wikipedia", wikipedia)
    with use_profile ("live"):
        api_main.analyze_pipeline (api_main.AnalyzeRequest (text = "Paris is in France and Berlin is in Germany."))
    assert recorded and set (recorded) == {"live"}
    recorded.clear ()
    api_main.analyze_pipeline (api_main.AnalyzeRequest (text = "Paris is in France."))
    assert set (recorded) == {"default"}

def test_the_template_has_both_key_slots_empty ():
    import os
    from app import envfile
    with open (os.path.join (os.path.dirname (envfile.__file__), "..", ".env.example"), encoding = "utf-8") as file:
        text = file.read ()
    for name in ("GROQ_API_KEY=", "GROQ_API_KEY_LIVE=", "OPENROUTER_API_KEY=", "OPENROUTER_API_KEY_LIVE="):
        assert "\n" + name + "\n" in text
