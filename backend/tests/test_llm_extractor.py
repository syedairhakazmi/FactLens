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

class _FixedEmbedder:
    # a similarity matrix chosen by the test: each text maps to its own vector
    def __init__ (self, vectors):
        self.vectors = vectors
    def encode (self, texts, normalize_embeddings = True):
        return [self.vectors [text] for text in texts]

def _fixed_embedder (monkeypatch, vectors):
    import app.retrieval.searcher as searcher
    monkeypatch.setattr (searcher, "_get_embedding_model", lambda: _FixedEmbedder (vectors))

def test_claim_from_a_question_keeps_its_own_sentence (monkeypatch):
    # the report used to show the second claim under the first sentence ("as written" repeated), because both claims
    # share "Donald Trump" with the first sentence and it won by a hair
    claims = ["Donald Trump is prime minister of China.", "Donald Trump is president of America."]
    sentences = ["donald trump is prime minister of china.", "or is he president of america"]
    _fixed_embedder (monkeypatch, {
        claims [0]: [0.995, 0.0998], claims [1]: [0.72, 0.694],
        sentences [0]: [1.0, 0.0], sentences [1]: [0.0, 1.0],
    })
    assert llm.assign_to_sentences (claims, sentences) == [[claims [0]], [claims [1]]]

def test_several_claims_of_one_sentence_stay_together (monkeypatch):
    claims = ["Honey never spoils.", "Archaeologists found edible honey in ancient Egyptian tombs."]
    sentences = ["Honey never spoils, and archaeologists found edible honey in ancient Egyptian tombs.", "Amazing, right?"]
    _fixed_embedder (monkeypatch, {
        claims [0]: [0.99, 0.14], claims [1]: [0.98, 0.02],
        sentences [0]: [1.0, 0.0], sentences [1]: [0.0, 1.0],
    })
    assert llm.assign_to_sentences (claims, sentences) == [claims, []]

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

def test_two_sentence_report_keeps_each_claim_under_its_own_sentence (monkeypatch, no_evidence):
    claims = ["Donald Trump is prime minister of China.", "Donald Trump is president of America."]
    sentences = ["donald trump is prime minister of china.", "or is he president of america"]
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: claims)
    _fixed_embedder (monkeypatch, {
        claims [0]: [0.995, 0.0998], claims [1]: [0.72, 0.694],
        sentences [0]: [1.0, 0.0], sentences [1]: [0.0, 1.0],
    })
    data = client.post ("/api/analyze", json = {"text": " ".join (sentences)}).json () ["fact_check"]
    checked = [c for c in data ["sub_claims"] if c ["status"] == "Fact"]
    assert [c ["text"] for c in checked] == sentences
    assert [c ["resolved_text"] for c in checked] == claims
    assert all (c ["status"] != "Opinion" for c in data ["sub_claims"])

def test_claim_naming_another_place_moves_to_the_sentence_that_names_it (monkeypatch):
    # "Paris is in Japan." scores highest against the France sentence ("Paris is in ..."), yet "japan" is a word of the
    # second sentence only, so the claim was written there
    claims = ["Paris is in France.", "Paris is in Japan.", "Paris is in Asia."]
    sentences = ["paris is in france?", "or is it in japan", "no i think it is in asia"]
    _fixed_embedder (monkeypatch, {
        claims [0]: [0.98, 0.196, 0.0], claims [1]: [0.92, 0.39, 0.0], claims [2]: [0.6, 0.0, 0.8],
        sentences [0]: [1.0, 0.0, 0.0], sentences [1]: [0.0, 1.0, 0.0], sentences [2]: [0.0, 0.0, 1.0],
    })
    assert llm.assign_to_sentences (claims, sentences) == [[claims [0]], [claims [1]], [claims [2]]]

def test_each_paris_claim_is_shown_under_its_own_written_sentence (monkeypatch, no_evidence):
    claims = ["Paris is in France.", "Paris is in Japan.", "Paris is in Asia."]
    sentences = ["paris is in france?", "or is it in japan", "no i think it is in asia"]
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: claims)
    _fixed_embedder (monkeypatch, {
        claims [0]: [0.98, 0.196, 0.0], claims [1]: [0.92, 0.39, 0.0], claims [2]: [0.6, 0.0, 0.8],
        sentences [0]: [1.0, 0.0, 0.0], sentences [1]: [0.0, 1.0, 0.0], sentences [2]: [0.0, 0.0, 1.0],
    })
    data = client.post ("/api/analyze", json = {"text": " ".join (sentences)}).json () ["fact_check"]
    checked = [c for c in data ["sub_claims"] if c ["status"] == "Fact"]
    assert [c ["text"] for c in checked] == sentences
    assert [c ["resolved_text"] for c in checked] == claims
    # the japan question fragment is no longer a separate "non-checkable" item below the checked claims
    assert len (data ["sub_claims"]) == 3

@pytest.mark.parametrize ("claims, sentences, claim_vectors, sentence_vectors, expected_groups", [
    pytest.param (
        ["Tokyo is in China.", "Tokyo is in Japan.", "Tokyo is in Korea."],
        ["tokyo is in china?", "or is it in japan", "no i think it is in korea"],
        [[0.98, 0.196, 0.0], [0.92, 0.39, 0.0], [0.6, 0.0, 0.8]],
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        [[0], [1], [2]],
        id = "a place named only in a later sentence moves there",
    ),
    pytest.param (
        ["Alpha beta gamma is one.", "Alpha beta gamma is delta."],
        ["alpha beta gamma is one.", "delta is elsewhere"],
        [[0.99, 0.0], [0.8, 0.6]],
        [[1.0, 0.0], [0.0, 1.0]],
        [[0, 1], []],
        id = "a later sentence with a smaller share of the claim does not take it",
    ),
    pytest.param (
        ["Paris is in France.", "Paris is in Japan."],
        ["paris is in france?", "the weather is nice", "or is it in japan"],
        [[0.98, 0.05, 0.19], [0.9, 0.1, 0.42]],
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        [[0], [], [1]],
        id = "a filler sentence in between is skipped",
    ),
])
def test_claim_alignment_moves_only_what_a_later_sentence_says (monkeypatch, claims, sentences, claim_vectors, sentence_vectors, expected_groups):
    vectors = {}
    for text, vector in zip (claims, claim_vectors):
        vectors [text] = vector
    for text, vector in zip (sentences, sentence_vectors):
        vectors [text] = vector
    _fixed_embedder (monkeypatch, vectors)
    expected = [[claims [i] for i in group] for group in expected_groups]
    assert llm.assign_to_sentences (claims, sentences) == expected

def test_chained_place_claims_are_checked_under_their_own_sentences (monkeypatch, no_evidence):
    claims = ["Tokyo is in China.", "Tokyo is in Japan.", "Tokyo is in Korea."]
    sentences = ["tokyo is in china?", "or is it in japan", "no i think it is in korea"]
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: claims)
    _fixed_embedder (monkeypatch, {
        claims [0]: [0.98, 0.196, 0.0], claims [1]: [0.92, 0.39, 0.0], claims [2]: [0.6, 0.0, 0.8],
        sentences [0]: [1.0, 0.0, 0.0], sentences [1]: [0.0, 1.0, 0.0], sentences [2]: [0.0, 0.0, 1.0],
    })
    data = client.post ("/api/analyze", json = {"text": " ".join (sentences)}).json () ["fact_check"]
    checked = [c for c in data ["sub_claims"] if c ["status"] == "Fact"]
    assert [c ["text"] for c in checked] == sentences
    assert [c ["resolved_text"] for c in checked] == claims
    assert len (data ["sub_claims"]) == 3

# --- the same fact stated more than once ---------------------------------------------------------------------

def test_fact_key_ignores_tense_but_keeps_negation_and_numbers ():
    assert api_main._fact_key ("Paris is in France.") == api_main._fact_key ("Paris was in France.")
    assert api_main._fact_key ("The vaccine does not cause infertility.") != api_main._fact_key ("The vaccine causes infertility.")
    assert api_main._fact_key ("Prices rose by 2 percent.") != api_main._fact_key ("Prices rose by 3 percent.")
    assert api_main._fact_key ("Was a.") is None

def test_repeated_fact_is_checked_once_and_reuses_the_verdict (monkeypatch, no_evidence):
    from app.retrieval.searcher import RetrievedPassage
    claims = ["Paris is in France.", "Paris was in France."]
    sentences = ["paris is in france?", "i think paris is in france.", "yes paris was in france"]
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: claims)
    _fixed_embedder (monkeypatch, {
        claims [0]: [0.98, 0.1, 0.05], claims [1]: [0.1, 0.05, 0.98],
        sentences [0]: [1.0, 0.0, 0.0], sentences [1]: [0.0, 1.0, 0.0], sentences [2]: [0.0, 0.0, 1.0],
    })
    passage = RetrievedPassage (text = "Paris is the capital of France.", source = "Local corpus", bm25_score = 0.9,
                                embedding_score = 0.9, combined_score = 0.9, passage_id = "p1", title = "France")
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [passage])
    verified = []
    def fake_verify (claim, top_passage):
        verified.append (claim)
        return VerificationResult (verdict = "Supported", confidence = 90, evidence_text = top_passage.text,
                                   evidence_source = top_passage.source, reason = "Matches the evidence.")
    monkeypatch.setattr (api_main, "verify_claim", fake_verify)
    data = client.post ("/api/analyze", json = {"text": " ".join (sentences)}).json () ["fact_check"]
    facts = [c for c in data ["sub_claims"] if c ["status"] == "Fact"]
    # the second statement of the fact was not sent through the evidence chain again
    assert verified == ["Paris is in France."]
    assert len (facts) == 3
    assert facts [0] ["verdict"] == facts [1] ["verdict"] == facts [2] ["verdict"] == "Supported"
    assert facts [0] ["confidence"] == facts [1] ["confidence"] == facts [2] ["confidence"] == 90
    assert "Same fact as Claim 1" in facts [1] ["reason"]
    assert "Same fact as Claim 1" in facts [2] ["reason"]
    # the opinion-framed sentence is checked as the fact it states, shown as the user wrote it
    assert facts [1] ["text"] == sentences [1]
    assert facts [1] ["resolved_text"] == "Paris is in france."
    assert facts [2] ["text"] == sentences [2]
    assert facts [2] ["resolved_text"] == claims [1]
    # "was" read against the present-tense record says it was, and still is
    assert "it was, and still is" in (facts [2] ["tense_note"] or "")
    assert all (c ["status"] != "Non-Checkable" for c in data ["sub_claims"])

def test_hedged_fact_is_checked_when_the_claim_model_finds_no_claim (monkeypatch, no_evidence):
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: [])
    text = "I think the vaccine causes infertility in most patients."
    data = client.post ("/api/analyze", json = {"text": text}).json () ["fact_check"]
    assert data ["decomposition_method"] == "llm"
    assert all (c ["status"] != "Non-Checkable" for c in data ["sub_claims"])
    facts = [c for c in data ["sub_claims"] if c ["status"] == "Fact"]
    assert len (facts) >= 1
    # shown as the user wrote it, checked as the statement without the hedge
    assert facts [0] ["text"] == text
    assert (facts [0] ["resolved_text"] or "").lower ().startswith ("the vaccine causes")

def test_tense_note_for_a_fact_that_may_have_changed ():
    assert "it was, and still is" in api_main._tense_note ("Paris was in France.", "Paris is the capital of France.", "Supported")
    assert "may have been true earlier" in api_main._tense_note (
        "The capital of Pakistan was Karachi.", "Islamabad is the capital of Pakistan.", "Refuted")
    assert api_main._tense_note ("Paris is in France.", "Paris is the capital of France.", "Supported") is None

def test_past_tense_claim_against_present_evidence_is_explained (monkeypatch, no_evidence):
    from app.retrieval.searcher import RetrievedPassage
    claim = "Paris was in France."
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: [claim])
    _fixed_embedder (monkeypatch, {claim: [1.0], "Paris was in France.": [1.0]})
    passage = RetrievedPassage (text = "Paris is the capital and largest city of France.", source = "Local corpus",
                                bm25_score = 0.95, embedding_score = 0.95, combined_score = 0.95, passage_id = "p1", title = "Paris")
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [passage])
    monkeypatch.setattr (api_main, "verify_claim", lambda claim_text, top_passage: VerificationResult (
        verdict = "Supported", confidence = 90, evidence_text = top_passage.text, evidence_source = top_passage.source,
        reason = "Retrieved evidence entails the claim."))
    data = client.post ("/api/analyze", json = {"text": claim}).json () ["fact_check"]
    facts = [c for c in data ["sub_claims"] if c ["status"] == "Fact"]
    assert facts
    assert "it was, and still is" in (facts [0] ["tense_note"] or "")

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
    # a real translation model call inside every claim would serialize the claims and hide the overlap under test
    monkeypatch.setattr (api_main, "translate_en_to_ur", lambda text: "")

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
