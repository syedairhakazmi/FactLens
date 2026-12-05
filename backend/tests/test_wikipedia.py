import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.api.main as api_main
import app.retrieval.wikipedia as wikipedia
import app.verification.wikipedia_verifier as wiki_verifier
from app.retrieval.searcher import RetrievedPassage
from app.verification.verifier import VerificationResult

INTRO_TEXT = (
    "Lahore is the capital city of the Pakistani province of Punjab. "
    "It is the second most populous city in Pakistan after Karachi. "
    "The city is one of the oldest in South Asia and sits on the Ravi River."
)

@pytest.fixture (autouse = True)
def clean_state (monkeypatch):
    monkeypatch.setattr (wikipedia, "_PASSAGE_CACHE", {})
    monkeypatch.setattr (wikipedia, "_WARNED_NO_CONTACT", False)
    monkeypatch.setenv ("FACTLENS_WIKI_CACHE", "0")
    monkeypatch.delenv ("FACTLENS_WIKIPEDIA", raising = False)
    monkeypatch.delenv ("FACTLENS_WIKI_CONTACT", raising = False)

@pytest.fixture
def enabled (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_CONTACT", "https://example.org/factlens-test")

def _fake_api (calls):
    def fake_call_api (params):
        calls.append (params)
        if params.get ("list") == "search":
            return {"query": {"search": [{"title": "Lahore"}, {"title": "Punjab, Pakistan"}]}}
        return {"query": {"pages": {"1": {"pageid": 1, "title": "Lahore", "extract": INTRO_TEXT}, "2": {"pageid": 2, "title": "Empty page", "extract": "  "}}}}
    return fake_call_api

# --- retrieval --------------------------------------------------------------------------------

def test_disabled_without_contact_makes_no_request (monkeypatch):
    calls = []
    monkeypatch.setattr (wikipedia, "_call_api", _fake_api (calls))
    assert wikipedia.retrieve_wikipedia ("Lahore is in Punjab.") == []
    assert calls == []

def test_disabled_by_switch_even_with_contact (monkeypatch, enabled):
    monkeypatch.setenv ("FACTLENS_WIKIPEDIA", "0")
    calls = []
    monkeypatch.setattr (wikipedia, "_call_api", _fake_api (calls))
    assert wikipedia.retrieve_wikipedia ("Lahore is in Punjab.") == []
    assert calls == []

def test_user_agent_carries_contact (monkeypatch, enabled):
    seen = {}
    class FakeResponse:
        def raise_for_status (self): pass
        def json (self): return {}
    class FakeClient:
        def get (self, url, params, headers):
            seen.update (headers)
            return FakeResponse ()
    monkeypatch.setattr (wikipedia, "_client", lambda: FakeClient ())
    wikipedia._call_api ({"action": "query"})
    assert "https://example.org/factlens-test" in seen ["User-Agent"]
    assert seen ["Api-User-Agent"] == seen ["User-Agent"]

def test_api_answers_are_cached_on_disk (monkeypatch, enabled, tmp_path):
    monkeypatch.setenv ("FACTLENS_WIKI_CACHE", "1")
    monkeypatch.setattr (wikipedia, "_CACHE_PATH", str (tmp_path / "cache.jsonl"))
    monkeypatch.setattr (wikipedia, "_API_CACHE", None)
    hits = []
    class FakeResponse:
        def raise_for_status (self): pass
        def json (self): return {"answer": 1}
    class FakeClient:
        def get (self, *args, **kwargs):
            hits.append (1)
            return FakeResponse ()
    monkeypatch.setattr (wikipedia, "_client", lambda: FakeClient ())
    assert wikipedia._call_api ({"q": "x"}) == {"answer": 1}
    assert wikipedia._call_api ({"q": "x"}) == {"answer": 1}
    assert len (hits) == 1
    # a fresh process reads the answer back from the file
    monkeypatch.setattr (wikipedia, "_API_CACHE", None)
    assert wikipedia._call_api ({"q": "x"}) == {"answer": 1}
    assert len (hits) == 1

def test_retrieve_wikipedia_returns_sentence_passages_with_source (monkeypatch, enabled):
    monkeypatch.setattr (wikipedia, "_call_api", _fake_api ([]))
    results = wikipedia.retrieve_wikipedia ("Lahore is the capital of Punjab.", top_k = 3)
    assert len (results) == 3
    assert results [0].source == "Wikipedia: Lahore"
    assert results [0].passage_id.startswith ("wiki_1_")
    assert all (passage.text.count (". ") == 0 or passage.text.startswith ("Lahore: ") for passage in results)

def test_build_queries_masks_each_entity ():
    queries = wikipedia.build_queries ("Karachi is the capital of Pakistan.")
    assert queries [0] == "Karachi is the capital of Pakistan"
    assert "is the capital of Pakistan" in queries
    assert "Karachi is the capital of" in queries

def test_find_titles_merges_queries_without_duplicates (monkeypatch, enabled):
    answers = {
        "Karachi is the capital of Pakistan": ["Karachi", "Capital of Pakistan"],
        "is the capital of Pakistan": ["Islamabad", "Karachi"],
        "Karachi is the capital of": ["Karachi (disambiguation)", "Capital"],
        "Karachi": ["Karachi"],
        "Pakistan": ["Pakistan", "Pakistan Army"],
    }
    monkeypatch.setattr (wikipedia, "search_titles", lambda query, limit = 3: answers.get (query, []) [:limit])
    titles = wikipedia.find_titles ("Karachi is the capital of Pakistan.")
    # claim query, masked queries, then the entity's own page (one per entity), no duplicates
    assert titles == ["Karachi", "Capital of Pakistan", "Islamabad", "Karachi (disambiguation)", "Capital", "Pakistan"]

def test_find_titles_always_includes_the_subjects_own_page (monkeypatch):
    answers = {
        "Oxygen has atomic number 8": ["Atomic mass", "Allotropes of oxygen", "Atomic number"],
        "has atomic number 8": ["Atomic number", "List of chemical elements"],
        "Oxygen": ["Oxygen", "Oxygen (disambiguation)"],
    }
    monkeypatch.setattr (wikipedia, "search_titles", lambda query, limit = 3: answers.get (query, []) [:limit])
    assert "Oxygen" in wikipedia.find_titles ("Oxygen has atomic number 8.")

def test_lookup_is_cached_per_claim (monkeypatch, enabled):
    calls = []
    monkeypatch.setattr (wikipedia, "_call_api", _fake_api (calls))
    wikipedia.fetch_wikipedia_passages ("Lahore is in Punjab")
    request_count = len (calls)
    assert request_count >= 2
    wikipedia.fetch_wikipedia_passages ("  lahore is in punjab ")
    assert len (calls) == request_count

def test_network_failure_returns_empty_and_is_not_cached (monkeypatch, enabled):
    def broken_api (params):
        raise RuntimeError ("offline")
    monkeypatch.setattr (wikipedia, "_call_api", broken_api)
    assert wikipedia.retrieve_wikipedia ("Lahore is in Punjab.") == []
    assert wikipedia._PASSAGE_CACHE == {}

def test_no_search_hits_returns_empty (monkeypatch, enabled):
    monkeypatch.setattr (wikipedia, "_call_api", lambda params: {"query": {"search": []}})
    assert wikipedia.retrieve_wikipedia ("zzzz qqqq xxxx") == []

def test_split_into_passages_one_per_sentence_and_keeps_title ():
    records = wikipedia.split_into_passages (7, "Lahore", INTRO_TEXT)
    assert len (records) == 3
    assert all (record ["text"].startswith ("Lahore: ") for record in records)
    assert records [0] ["id"] == "wiki_7_0"
    assert records [1] ["source"] == "Wikipedia: Lahore"

def test_split_into_passages_drops_disambiguation_pages ():
    text = "Capital of Pakistan can mean any of the following: Karachi, Rawalpindi, Islamabad. See also the list."
    assert wikipedia.split_into_passages (3, "Capital of Pakistan", text) == []

def test_search_titles_ignores_empty_query (monkeypatch, enabled):
    monkeypatch.setattr (wikipedia, "_call_api", lambda params: pytest.fail ("no request expected"))
    assert wikipedia.search_titles ("  ... ") == []

# --- verdict rules ----------------------------------------------------------------------------

def _passage (title, sentence, embedding = 0.8):
    return RetrievedPassage (text = title + ": " + sentence, source = "Wikipedia: " + title, bm25_score = 5.0, embedding_score = embedding, combined_score = 1.0, passage_id = "wiki_" + title, title = title)

def _decide (monkeypatch, claim, passages, probabilities):
    # probabilities per passage as (contradiction, entailment, neutral)
    monkeypatch.setattr (wiki_verifier, "retrieve_wikipedia", lambda claim_text, top_k = 8: passages)
    monkeypatch.setattr (wiki_verifier, "nli_probabilities", lambda pairs: np.array (probabilities [:len (pairs)]))
    return wiki_verifier.verify_with_wikipedia (claim)

ENTAILS = (0.0, 1.0, 0.0)
CONTRADICTS = (1.0, 0.0, 0.0)
NEUTRAL = (0.0, 0.0, 1.0)

def test_supported_by_grounded_sentence (monkeypatch):
    passage = _passage ("Islamabad", "Islamabad is the capital city of Pakistan.")
    result, deciding = _decide (monkeypatch, "Islamabad is the capital of Pakistan.", [passage], [ENTAILS])
    assert result.verdict == "Supported"
    assert deciding is passage
    assert result.evidence_text == "Islamabad is the capital city of Pakistan."
    assert result.evidence_source == "Wikipedia: Islamabad"

def test_entailment_from_sentence_missing_a_claim_entity_is_ignored (monkeypatch):
    # "Pakistani" is not "Pakistan": overlapping wording alone must not support the claim
    passage = _passage ("Karachi", "Karachi is the capital city of the Pakistani province of Sindh.")
    result, deciding = _decide (monkeypatch, "Karachi is the capital of Pakistan.", [passage], [ENTAILS])
    assert result.verdict == "Not Enough Evidence"
    assert deciding is None

def test_past_tense_sentence_does_not_support_present_tense_claim (monkeypatch):
    passage = _passage ("Federal Capital Territory", "The Federal Capital Territory around Karachi was the original capital territory of Pakistan.")
    result, _ = _decide (monkeypatch, "Karachi is the capital of Pakistan.", [passage], [ENTAILS])
    assert result.verdict == "Not Enough Evidence"

def test_past_tense_claim_can_be_supported_by_past_tense_sentence (monkeypatch):
    passage = _passage ("Discovery of penicillin", "Alexander Fleming discovered penicillin in 1928 at St Mary's Hospital.")
    result, _ = _decide (monkeypatch, "Penicillin was discovered by Alexander Fleming.", [passage], [ENTAILS])
    assert result.verdict == "Supported"

def test_refuted_by_sentence_that_mentions_a_claim_entity (monkeypatch):
    passage = _passage ("Islamabad", "Islamabad is the capital city of Pakistan.")
    result, deciding = _decide (monkeypatch, "Karachi is the capital of Pakistan.", [passage], [CONTRADICTS])
    assert result.verdict == "Refuted"
    assert deciding is passage

def test_contradiction_from_sentence_about_something_else_is_ignored (monkeypatch):
    passage = _passage ("Weather", "Heavy monsoon rains are common in July.")
    result, _ = _decide (monkeypatch, "Karachi is the capital of Pakistan.", [passage], [CONTRADICTS])
    assert result.verdict == "Not Enough Evidence"

def test_strong_support_and_contradiction_together_give_no_verdict (monkeypatch):
    support = _passage ("Islamabad", "Islamabad is the capital city of Pakistan.")
    contradiction = _passage ("Islamabad", "Islamabad has been a planned city in Pakistan since the 1960s.")
    result, deciding = _decide (monkeypatch, "Islamabad is the capital of Pakistan.", [support, contradiction], [ENTAILS, CONTRADICTS])
    assert result.verdict == "Not Enough Evidence"
    assert "disagree" in result.reason
    assert deciding is None

def test_passive_past_sentence_does_not_support_present_tense_claim (monkeypatch):
    passage = _passage ("Federal Capital Territory", "The territory was created in 1948 from the city of Karachi as the location for Pakistan's capital.")
    result, _ = _decide (monkeypatch, "Karachi is the capital of Pakistan.", [passage], [ENTAILS])
    assert result.verdict == "Not Enough Evidence"

def test_two_independent_pages_outweigh_one_opposing_sentence (monkeypatch):
    first = _passage ("Discovery of penicillin", "Alexander Fleming discovered penicillin in 1928 at St Mary's Hospital.", embedding = 0.83)
    second = _passage ("History of penicillin", "Alexander Fleming first showed that penicillin kills bacteria in 1928.", embedding = 0.80)
    opposing = _passage ("Alexander Fleming", "He shared the 1945 Nobel Prize for the discovery of penicillin with Florey and Chain.", embedding = 0.76)
    result, deciding = _decide (monkeypatch, "Penicillin was discovered by Alexander Fleming.", [first, second, opposing], [ENTAILS, ENTAILS, CONTRADICTS])
    assert result.verdict == "Supported"
    assert deciding is first

def test_two_pages_do_not_win_when_the_opposing_sentence_is_more_relevant (monkeypatch):
    first = _passage ("Discovery of penicillin", "Alexander Fleming discovered penicillin in 1928 at St Mary's Hospital.", embedding = 0.70)
    second = _passage ("History of penicillin", "Alexander Fleming first showed that penicillin kills bacteria in 1928.", embedding = 0.65)
    opposing = _passage ("Alexander Fleming", "Alexander Fleming never discovered penicillin, Florey and Chain did.", embedding = 0.90)
    result, _ = _decide (monkeypatch, "Penicillin was discovered by Alexander Fleming.", [first, second, opposing], [ENTAILS, ENTAILS, CONTRADICTS])
    assert result.verdict == "Not Enough Evidence"

def test_two_contradicting_pages_outweigh_one_supporting_sentence (monkeypatch):
    support = _passage ("Karachi", "Karachi was named the capital of Pakistan.", embedding = 0.70)
    first = _passage ("Islamabad", "Islamabad is the capital city of Pakistan.", embedding = 0.84)
    second = _passage ("Capital of Pakistan", "The capital of Pakistan is Islamabad, which replaced Karachi.", embedding = 0.80)
    monkeypatch.setattr (wiki_verifier, "_is_historical", lambda sentence: False)
    result, deciding = _decide (monkeypatch, "Karachi is the capital of Pakistan.", [first, second, support], [CONTRADICTS, CONTRADICTS, ENTAILS])
    assert result.verdict == "Refuted"
    assert deciding is first

def test_neutral_sentences_give_no_verdict (monkeypatch):
    passage = _passage ("Islamabad", "Islamabad is home to many embassies in Pakistan.")
    result, _ = _decide (monkeypatch, "Islamabad is the capital of Pakistan.", [passage], [NEUTRAL])
    assert result.verdict == "Not Enough Evidence"

@pytest.mark.parametrize ("claim", [
    "The Eiffel Tower will be demolished in 2030.",
    "It is possible that life exists on other planets.",
    "Joe Biden is the current President of the United States.",
])
def test_future_hypothetical_and_current_claims_are_not_decided (monkeypatch, claim):
    monkeypatch.setattr (wiki_verifier, "retrieve_wikipedia", lambda *args, **kwargs: pytest.fail ("wikipedia must not be searched"))
    result, deciding = wiki_verifier.verify_with_wikipedia (claim)
    assert result.verdict == "Not Enough Evidence"
    assert deciding is None

def test_no_passages_means_no_result (monkeypatch):
    monkeypatch.setattr (wiki_verifier, "retrieve_wikipedia", lambda claim_text, top_k = 8: [])
    assert wiki_verifier.verify_with_wikipedia ("Islamabad is the capital of Pakistan.") == (None, None)

def test_unavailable_nli_model_means_no_result (monkeypatch):
    passage = _passage ("Islamabad", "Islamabad is the capital city of Pakistan.")
    monkeypatch.setattr (wiki_verifier, "retrieve_wikipedia", lambda claim_text, top_k = 8: [passage])
    monkeypatch.setattr (wiki_verifier, "nli_probabilities", lambda pairs: None)
    assert wiki_verifier.verify_with_wikipedia ("Islamabad is the capital of Pakistan.") == (None, None)

def test_low_relevance_sentences_are_skipped (monkeypatch):
    passage = _passage ("Islamabad", "Islamabad is the capital city of Pakistan.", embedding = 0.1)
    result, _ = _decide (monkeypatch, "Islamabad is the capital of Pakistan.", [passage], [ENTAILS])
    assert result is None

# --- api wiring -------------------------------------------------------------------------------

def _nee ():
    return VerificationResult (verdict = "Not Enough Evidence", confidence = 40, evidence_text = "none", evidence_source = "corpus", reason = "no match")

def _wiki_result (verdict):
    return VerificationResult (verdict = verdict, confidence = 90, evidence_text = "Lahore is the capital city of Punjab.", evidence_source = "Wikipedia: Lahore", reason = "decided")

@pytest.fixture
def api_client (monkeypatch):
    # corpora find nothing, so the claim reaches the wikipedia step
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "retrieve_translated", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "verify_claim", lambda claim, passage = None: _nee ())
    return TestClient (api_main.app)

CLAIM = {"text": "Lahore is the capital city of Punjab."}

def test_api_uses_wikipedia_when_corpora_fail (monkeypatch, api_client):
    passage = _passage ("Lahore", "Lahore is the capital city of Punjab.")
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (_wiki_result ("Supported"), passage))
    data = api_client.post ("/api/analyze", json = CLAIM).json ()
    assert data ["fact_check"] ["used_wikipedia_fallback"] is True
    sub_claim = data ["fact_check"] ["sub_claims"] [0]
    assert sub_claim ["verdict"] == "Supported"
    assert sub_claim ["source"] == "Wikipedia: Lahore"
    assert sub_claim ["evidence"] == "Lahore is the capital city of Punjab."

def test_api_keeps_not_enough_evidence_when_wikipedia_has_no_verdict (monkeypatch, api_client):
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (_wiki_result ("Not Enough Evidence"), None))
    data = api_client.post ("/api/analyze", json = CLAIM).json ()
    assert data ["fact_check"] ["used_wikipedia_fallback"] is False
    assert data ["fact_check"] ["sub_claims"] [0] ["verdict"] == "Not Enough Evidence"

def test_api_keeps_not_enough_evidence_when_wikipedia_is_off (monkeypatch, api_client):
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (None, None))
    data = api_client.post ("/api/analyze", json = CLAIM).json ()
    assert data ["fact_check"] ["used_wikipedia_fallback"] is False

def test_api_does_not_call_wikipedia_when_corpus_already_decides (monkeypatch, api_client):
    corpus_hit = RetrievedPassage (text = "Lahore is the capital of Punjab.", source = "FEVER 2018", bm25_score = 9.0, embedding_score = 0.9, combined_score = 1.0, passage_id = "f1")
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [corpus_hit])
    monkeypatch.setattr (api_main, "verify_claim", lambda claim, passage = None: VerificationResult (verdict = "Supported", confidence = 95, evidence_text = passage.text, evidence_source = passage.source, reason = "entails"))
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: pytest.fail ("wikipedia must not be called"))
    data = api_client.post ("/api/analyze", json = CLAIM).json ()
    assert data ["fact_check"] ["used_wikipedia_fallback"] is False
    assert data ["fact_check"] ["sub_claims"] [0] ["source"] == "FEVER 2018"


# --- can-claims, unknown names, and showing that wikipedia was checked --------------------------

def test_claims_with_can_are_decided_not_skipped_as_hypothetical (monkeypatch):
    passage = _passage ("Penguin", "Penguins are a group of aquatic flightless birds living almost exclusively in the Southern Hemisphere.")
    result, deciding = _decide (monkeypatch, "Penguins can fly.", [passage], [CONTRADICTS])
    assert result.verdict == "Refuted"
    assert deciding is passage

def test_name_that_wikipedia_never_mentions_cannot_be_judged (monkeypatch, enabled):
    records = [{"id": "w1", "title": "Atlantic Ocean", "source": "Wikipedia: Atlantic Ocean", "text": "Atlantic Ocean: The Atlantic Ocean is the second-largest of the world's five oceans."}]
    monkeypatch.setattr (wiki_verifier, "fetch_wikipedia_passages", lambda claim: records)
    monkeypatch.setattr (wiki_verifier, "retrieve_wikipedia", lambda *args, **kwargs: pytest.fail ("must stop before judging sentences"))
    result, deciding = wiki_verifier.verify_with_wikipedia ("Zorbland is the largest country in the Atlantic Ocean.")
    assert result.verdict == "Not Enough Evidence"
    assert "Zorbland" in result.reason
    assert deciding is None

def test_names_wikipedia_does_mention_are_judged_normally (monkeypatch, enabled):
    passage = _passage ("Islamabad", "Islamabad is the capital city of Pakistan.")
    records = [{"id": "w1", "title": "Islamabad", "source": "Wikipedia: Islamabad", "text": passage.text}]
    monkeypatch.setattr (wiki_verifier, "fetch_wikipedia_passages", lambda claim: records)
    result, _ = _decide (monkeypatch, "Islamabad is the capital of Pakistan.", [passage], [ENTAILS])
    assert result.verdict == "Supported"

def test_api_says_wikipedia_was_checked_when_it_could_not_decide (monkeypatch, api_client):
    undecided = VerificationResult (verdict = "Not Enough Evidence", confidence = 50, evidence_text = "x", evidence_source = "Wikipedia (no clear evidence)", reason = "No Wikipedia sentence clearly supports or contradicts the claim.")
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (undecided, None))
    data = api_client.post ("/api/analyze", json = CLAIM).json ()
    sub_claim = data ["fact_check"] ["sub_claims"] [0]
    assert sub_claim ["verdict"] == "Not Enough Evidence"
    assert "Wikipedia was also checked" in sub_claim ["reason"]
    assert data ["fact_check"] ["used_wikipedia_fallback"] is False


def test_api_reports_wikipedia_status_per_claim (monkeypatch, api_client):
    undecided = VerificationResult (verdict = "Not Enough Evidence", confidence = 50, evidence_text = "x", evidence_source = "Wikipedia (no clear evidence)", reason = "No Wikipedia sentence clearly supports or contradicts the claim.")
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (undecided, None))
    sub_claim = api_client.post ("/api/analyze", json = CLAIM).json () ["fact_check"] ["sub_claims"] [0]
    assert sub_claim ["wikipedia_checked"] is True
    assert sub_claim ["wikipedia_note"] == "No Wikipedia sentence clearly supports or contradicts the claim."

def test_api_reports_wikipedia_not_checked_when_it_is_off (monkeypatch, api_client):
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (None, None))
    sub_claim = api_client.post ("/api/analyze", json = CLAIM).json () ["fact_check"] ["sub_claims"] [0]
    assert sub_claim ["wikipedia_checked"] is False
    assert sub_claim ["wikipedia_note"] is None


def test_title_searches_run_at_the_same_time (monkeypatch):
    import threading, time
    running = []
    peak = [0]
    lock = threading.Lock ()
    def slow_search (query, limit = 3):
        with lock:
            running.append (query)
            peak [0] = max (peak [0], len (running))
        time.sleep (0.15)
        with lock:
            running.remove (query)
        return [query + " page"]
    monkeypatch.setattr (wikipedia, "search_titles", slow_search)
    started = time.time ()
    titles = wikipedia.find_titles ("Karachi is the capital of Pakistan.")
    assert peak [0] >= 3
    assert time.time () - started < 0.15 * 4
    assert titles [0] == "Karachi is the capital of Pakistan page"
