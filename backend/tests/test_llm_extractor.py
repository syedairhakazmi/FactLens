import pytest
from fastapi.testclient import TestClient

import app.api.main as api_main
import app.claims.llm_extractor as llm
from app.coreference import resolver
from app.verification.verifier import VerificationResult

# --- extractor ---------------------------------------------------------------------------------------------

def test_parse_claims_reads_the_json_list_and_drops_duplicates ():
    answer = 'Here you go: ["Mount Everest is in India.", "Mount Everest is in India.", " ", "Everest is tall."]'
    assert llm.parse_claims (answer) == ["Mount Everest is in India.", "Everest is tall."]

def test_parse_claims_empty_list_means_no_claims ():
    assert llm.parse_claims ("[]") == []

def test_parse_claims_unreadable_answer_is_none ():
    assert llm.parse_claims ("Mount Everest is in India.") is None
    assert llm.parse_claims ('["Mount Everest is in India." "Everest is tall."]') is None

def test_switched_off_returns_none_without_loading (monkeypatch):
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM", "0")
    monkeypatch.setattr (llm, "_get_model", lambda: pytest.fail ("model must not load"))
    assert llm.extract_claims_with_llm ("Paris is in France.") is None

def test_missing_model_folder_returns_none (monkeypatch, tmp_path):
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM", "1")
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM_PATH", str (tmp_path / "no-such-model"))
    monkeypatch.setattr (llm, "_get_model", lambda: pytest.fail ("model must not load"))
    assert llm.extract_claims_with_llm ("Paris is in France.") is None

def test_model_failure_falls_back_to_none (monkeypatch, tmp_path):
    # e.g. out of gpu memory while generating
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM", "1")
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM_PATH", str (tmp_path))

    class BrokenTokenizer:
        def apply_chat_template (self, *args, **kwargs):
            raise RuntimeError ("CUDA out of memory")
    monkeypatch.setattr (llm, "_get_model", lambda: (BrokenTokenizer (), object ()))
    assert llm.extract_claims_with_llm ("Paris is in France.") is None

def test_prompt_ends_with_the_input_after_the_worked_examples ():
    messages = llm.build_messages ("Paris is in France.")
    assert messages [0] ["role"] == "system"
    assert messages [-1] == {"role": "user", "content": "Text: Paris is in France."}
    assert len (messages) == 2 + 2 * len (llm.EXAMPLES)

def test_single_sentence_gets_every_claim ():
    assert llm.assign_to_sentences (["A is B.", "C is D."], ["A is B and C is D."]) == [["A is B.", "C is D."]]

# --- api: claims from the model, the rule-based decomposer otherwise ------------------------------------------

client = TestClient (api_main.app)

@pytest.fixture
def no_evidence (monkeypatch):
    # every claim gets "not enough evidence" quickly: these tests are about which claims are checked
    monkeypatch.setattr (resolver, "_get_model", lambda: None)
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "retrieve_translated", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (None, None))
    monkeypatch.setattr (api_main, "verify_claim", lambda claim, passage: VerificationResult (
        verdict = "Not Enough Evidence", confidence = 50, evidence_text = None, evidence_source = None, reason = "No evidence."))

TEXT = "A friend said Mount Everest is in India, but I think it's on the border of Nepal and China. Who's right?"

def test_model_claims_are_checked_and_shown_under_their_sentence (monkeypatch, no_evidence):
    claims = ["Mount Everest is in India.", "Mount Everest is on the border of Nepal and China."]
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: claims)
    monkeypatch.setattr (api_main, "assign_to_sentences", lambda found, sentences: [list (found)] + [[] for _ in sentences [1:]])
    data = client.post ("/api/analyze", json = {"text": TEXT}).json () ["fact_check"]
    assert data ["decomposition_method"] == "llm"
    checked = [c for c in data ["sub_claims"] if c ["status"] == "Fact"]
    assert [c ["resolved_text"] for c in checked] == claims
    assert all (c ["text"].startswith ("A friend said Mount Everest is in India") for c in checked)

def test_checkable_sentence_without_model_claims_is_not_checked (monkeypatch, no_evidence):
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: [])
    monkeypatch.setattr (api_main, "assign_to_sentences", lambda found, sentences: [[] for _ in sentences])
    data = client.post ("/api/analyze", json = {"text": "Can you settle this?"}).json () ["fact_check"]
    assert all (c ["status"] != "Fact" for c in data ["sub_claims"])

def test_model_unavailable_uses_rule_based_decomposer (monkeypatch, no_evidence):
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: None)
    data = client.post ("/api/analyze", json = {"text": "Paris is in France and Berlin is in Germany."}).json () ["fact_check"]
    assert data ["decomposition_method"] == "rules"
    assert len ([c for c in data ["sub_claims"] if c ["status"] == "Fact"]) == 2

# --- hosted backends (groq, openrouter) -------------------------------------------------------------------

class _FakeResponse:
    def __init__ (self, body, status = 200):
        self.body, self.status = body, status
    def raise_for_status (self):
        if self.status >= 400:
            raise RuntimeError ("http " + str (self.status))
    def json (self):
        return self.body

def _hosted_on (monkeypatch, name):
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM", "1")
    monkeypatch.setenv (llm.HOSTED [name] ["key"], "test-key")
    monkeypatch.setattr (llm, "_get_model", lambda: pytest.fail ("local model must not load"))

def _answer (content):
    return _FakeResponse ({"model": "m", "choices": [{"message": {"content": content}}]})

def test_backend_choice_from_keys_and_explicit_setting (monkeypatch):
    assert llm.backend () == "local"
    monkeypatch.setenv ("OPENROUTER_API_KEY", "test-key")
    assert llm.backend () == "openrouter" and not llm.uses_local_model ()
    monkeypatch.setenv ("GROQ_API_KEY", "test-key")
    assert llm.backend () == "groq"
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM_BACKEND", "local")
    assert llm.backend () == "local"

@pytest.mark.parametrize ("name", ["groq", "openrouter"])
def test_hosted_backend_sends_the_same_prompt_and_parses_claims (monkeypatch, name):
    _hosted_on (monkeypatch, name)
    sent = {}
    def fake_post (url, json, headers, timeout):
        sent.update (url = url, json = json, headers = headers)
        return _answer ('["Paris is in France."]')
    import httpx
    monkeypatch.setattr (httpx, "post", fake_post)
    assert llm.extract_claims_with_llm ("Paris is in France, right?") == ["Paris is in France."]
    assert sent ["url"] == llm.HOSTED [name] ["url"]
    assert sent ["headers"] ["Authorization"] == "Bearer test-key"
    assert sent ["json"] ["messages"] == llm.build_messages ("Paris is in France, right?")
    assert sent ["json"] ["model"] == "qwen/qwen3.8-27b"
    assert sent ["json"] ["temperature"] == 0
    # the openrouter-only privacy field is not sent to groq
    assert ("provider" in sent ["json"]) == (name == "openrouter")

def test_thinking_block_is_ignored (monkeypatch):
    _hosted_on (monkeypatch, "groq")
    import httpx
    monkeypatch.setattr (httpx, "post", lambda url, json, headers, timeout:
                         _answer ('<think>maybe ["not this"]</think>\n["Paris is in France."]'))
    assert llm.extract_claims_with_llm ("Paris is in France.") == ["Paris is in France."]

@pytest.mark.parametrize ("outcome", ["timeout", "rate_limited", "junk", "thinking_cut_off"])
def test_hosted_failure_falls_back_to_none (monkeypatch, outcome):
    _hosted_on (monkeypatch, "groq")
    import httpx
    def fake_post (url, json, headers, timeout):
        if outcome == "timeout":
            raise httpx.TimeoutException ("slow")
        if outcome == "rate_limited":
            return _FakeResponse ({}, status = 429)
        if outcome == "thinking_cut_off":
            return _answer ('<think>the claims are ["Paris')
        return _answer ("Paris is in France.")
    monkeypatch.setattr (httpx, "post", fake_post)
    assert llm.extract_claims_with_llm ("Paris is in France.") is None

# --- claims checked at the same time -------------------------------------------------------------------------

CLAIMS = ["Claim one is true.", "Claim two is true.", "Claim three is true.", "Claim four is true."]

def _parallel_setup (monkeypatch, no_evidence_fixture_done = True):
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: list (CLAIMS))
    monkeypatch.setattr (api_main, "assign_to_sentences", lambda found, sentences: [list (found)] + [[] for _ in sentences [1:]])

def test_claims_run_in_parallel_and_keep_input_order (monkeypatch, no_evidence):
    import threading, time
    _parallel_setup (monkeypatch)
    monkeypatch.setenv ("FACTLENS_CLAIM_WORKERS", "4")
    running, peak, lock = [0], [0], threading.Lock ()
    def slow_wikipedia (claim):
        with lock:
            running [0] += 1
            peak [0] = max (peak [0], running [0])
        # earlier claims take longer, so finishing order is the reverse of input order
        time.sleep (0.4 - 0.1 * CLAIMS.index (claim))
        with lock:
            running [0] -= 1
        return None, None
    monkeypatch.setattr (api_main, "verify_with_wikipedia", slow_wikipedia)
    data = client.post ("/api/analyze", json = {"text": "One sentence."}).json () ["fact_check"]
    assert [c ["resolved_text"] or c ["text"] for c in data ["sub_claims"] if c ["status"] == "Fact"] == CLAIMS
    assert peak [0] > 1

def test_one_worker_checks_claims_one_after_another (monkeypatch, no_evidence):
    import threading
    _parallel_setup (monkeypatch)
    monkeypatch.setenv ("FACTLENS_CLAIM_WORKERS", "1")
    running, peak, lock = [0], [0], threading.Lock ()
    def wikipedia (claim):
        with lock:
            running [0] += 1
            peak [0] = max (peak [0], running [0])
        with lock:
            running [0] -= 1
        return None, None
    monkeypatch.setattr (api_main, "verify_with_wikipedia", wikipedia)
    client.post ("/api/analyze", json = {"text": "One sentence."})
    assert peak [0] == 1

def test_wikipedia_flag_is_kept_when_any_parallel_claim_used_it (monkeypatch, no_evidence):
    _parallel_setup (monkeypatch)
    supported = VerificationResult (verdict = "Supported", confidence = 90, evidence_text = "Evidence.", evidence_source = "Wikipedia: X", reason = "ok")
    passage = api_main.RetrievedPassage (text = "X: Evidence.", source = "Wikipedia: X", bm25_score = 1.0, embedding_score = 0.9,
                                         combined_score = 1.0, passage_id = "wiki_1_0", title = "X")
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (supported, passage) if claim == CLAIMS [2] else (None, None))
    data = client.post ("/api/analyze", json = {"text": "One sentence."}).json () ["fact_check"]
    assert data ["used_wikipedia_fallback"] is True
    verdicts = [c ["verdict"] for c in data ["sub_claims"] if c ["status"] == "Fact"]
    assert verdicts == ["Not Enough Evidence", "Not Enough Evidence", "Supported", "Not Enough Evidence"]

def test_error_in_one_claim_still_raises_and_stops_the_rest (monkeypatch, no_evidence):
    _parallel_setup (monkeypatch)
    def broken (claim):
        raise RuntimeError ("boom")
    monkeypatch.setattr (api_main, "verify_with_wikipedia", broken)
    with pytest.raises (RuntimeError):
        TestClient (api_main.app, raise_server_exceptions = True).post ("/api/analyze", json = {"text": "One sentence."})
