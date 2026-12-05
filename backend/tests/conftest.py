import os

import pytest

# a developer's backend/.env (keys, settings) must not leak into the unit tests: set before the app is imported
os.environ ["FACTLENS_NO_DOTENV"] = "1"

@pytest.fixture (autouse = True)
def claim_model_off_by_default (monkeypatch):
    # unit tests use the rule-based decomposer: loading the 3b claim model would make them slow and gpu-dependent.
    # tests of the model path fake it explicitly
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM", "0")
    # never call a hosted claim model from tests, even when the developer's shell has a key
    monkeypatch.delenv ("OPENROUTER_API_KEY", raising = False)
    monkeypatch.delenv ("GROQ_API_KEY", raising = False)
    monkeypatch.delenv ("GROQ_API_KEY_LIVE", raising = False)
    monkeypatch.delenv ("OPENROUTER_API_KEY_LIVE", raising = False)
    monkeypatch.delenv ("FACTLENS_LIVE_CLAIM_LLM", raising = False)
    monkeypatch.delenv ("FACTLENS_CLAIM_LLM_BACKEND", raising = False)

@pytest.fixture (autouse = True)
def clear_analysis_result_cache ():
    # /api/analyze keeps a finished result per input text (the comparison view reuses it); tests must not see another test's entry
    from app.api import main as api_main
    with api_main._CACHED_RESULTS_LOCK:
        api_main._CACHED_RESULTS.clear ()
    yield
    with api_main._CACHED_RESULTS_LOCK:
        api_main._CACHED_RESULTS.clear ()
