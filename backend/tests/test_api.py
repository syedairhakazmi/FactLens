from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.api import main as api_main
from app.coreference import resolver

@pytest.fixture(autouse=True)
def mock_coref_model(monkeypatch):
    monkeypatch.setattr(resolver, "_get_model", lambda: None)

client = TestClient (app)

def test_health_check ():
    response = client.get ("/api/health")
    assert response.status_code == 200
    data = response.json ()
    assert data ["status"] == "ok"
    assert "FactLens" in data ["service"]

def test_analyze_empty_string_returns_400 ():
    response = client.post ("/api/analyze", json = {"text": "   "})
    assert response.status_code == 400
    assert "empty" in response.json () ["detail"].lower ()

def test_analyze_opinion_returns_not_applicable ():
    # subjective opinion sentences should be marked as opinion
    response = client.post ("/api/analyze", json = {"text": "I think this restaurant is wonderful."})
    assert response.status_code == 200
    data = response.json ()
    assert data ["fact_check"] ["all_opinion"] is True
    assert data ["fact_check"] ["overall_verdict"] == "Not Applicable"
    assert len (data ["fact_check"] ["sub_claims"]) == 1
    assert data ["fact_check"] ["sub_claims"] [0] ["status"] == "Opinion"

def test_analyze_factual_claim_retrieves_evidence ():
    # factual claim should retrieve matching evidence
    query = "The Eiffel Tower was completed in 1889."
    response = client.post ("/api/analyze", json = {"text": query})
    assert response.status_code == 200
    data = response.json ()

    fact_check = data ["fact_check"]
    assert fact_check ["all_opinion"] is False
    assert len (fact_check ["sub_claims"]) >= 1

    claim_result = fact_check ["sub_claims"] [0]
    assert claim_result ["status"] == "Fact"
    assert claim_result ["verdict"] == "Supported"
    assert "1889" in claim_result ["evidence"]
    assert claim_result ["source"] in ["FEVER 2018", "FEVER 2.0", "FEVEROUS", "SciFact", "AVeriTeC 2024", "AVeriTeC 2.0", "Local corpus"]

def _stream_events (text, mode = "baseline"):
    # the events of /api/analyze/stream, one json object per line
    import json
    with client.stream ("POST", "/api/analyze/stream", json = {"text": text, "mode": mode}) as response:
        assert response.status_code == 200
        return [json.loads (line) for line in response.iter_lines () if line.strip ()]

def test_analyze_stream_reports_steps_and_ends_with_the_result ():
    events = _stream_events ("The Eiffel Tower was completed in 1889.")
    kinds = [event ["event"] for event in events]
    assert kinds [0] == "language"
    assert kinds [-1] == "result"
    assert "claim" in kinds and "claim_done" in kinds
    # every checked claim tries at least the english corpus first, and its steps come between its claim and claim_done
    claim = next (event for event in events if event ["event"] == "claim" and event ["kind"] == "fact")
    steps = [event for event in events if event ["event"] == "step" and event ["id"] == claim ["id"]]
    assert steps [0] ["source"] == "english_corpus" and steps [0] ["state"] == "checking"
    assert kinds.index ("claim") < kinds.index ("step") < kinds.index ("claim_done")

def test_analyze_stream_result_matches_analyze ():
    text = "I think this restaurant is wonderful."
    streamed = _stream_events (text) [-1] ["data"]
    plain = client.post ("/api/analyze", json = {"text": text}).json ()

    # the same analysis, not the same wall time: the measured times differ between two runs
    streamed ["fact_check"].pop ("analysis_time_ms", None)
    plain ["fact_check"].pop ("analysis_time_ms", None)
    assert streamed == plain

def test_analyze_stream_empty_string_sends_an_error_event ():
    events = _stream_events ("   ")
    assert events [-1] ["event"] == "error"
    assert "empty" in events [-1] ["message"].lower ()


# --- retrieval modes (baseline / enhanced) ---

class _StubSentence:
    def __init__ (self, text):
        self.text = text
        self.is_checkable = True
        self.category = "Fact"
        self.reason = None

class _StubResult:
    # what the NLI model returns when the local corpora and wikipedia hold no deciding evidence
    verdict = "Not Enough Evidence"
    confidence = 0
    evidence_text = None
    evidence_source = None
    reason = "No evidence found."
    related = ()

def _online_item (kind, rating = None):
    item = {"kind": kind, "title": kind + " title", "url": "https://example.com/" + kind, "publisher": "example.com",
            "rating": "False" if kind == "fact_check" else None, "date": "2026-11-30", "language": "en",
            "country": None, "note": "context only"}
    if rating is not None:
        item ["rating"] = rating
    return item

@pytest.fixture
def fast_pipeline (monkeypatch):
    # a claim whose whole evidence chain is empty, so the verdict stays Not Enough Evidence without loading any model
    monkeypatch.setattr (api_main, "resolve", lambda text: SimpleNamespace (resolved_text = text, clusters = []))
    monkeypatch.setattr (api_main, "extract_claims", lambda text: [_StubSentence (text)])
    monkeypatch.setattr (api_main, "extract_claims_with_llm", lambda text: None)
    monkeypatch.setattr (api_main, "decompose", lambda text: [text])
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "retrieve_translated", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "verify_claim", lambda claim, passage = None: _StubResult ())
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (None, None))
    monkeypatch.setattr (api_main, "translate_en_to_ur", lambda text: "")

def test_analyze_defaults_to_baseline_and_never_calls_online (fast_pipeline, monkeypatch):
    def must_not_be_called (*args, **kwargs):
        raise AssertionError ("baseline mode must not call the online services")

    monkeypatch.setattr (api_main.online_search, "search_online", must_not_be_called)
    response = client.post ("/api/analyze", json = {"text": "A sentence with no local evidence."})
    assert response.status_code == 200
    data = response.json ()
    assert data ["fact_check"] ["mode"] == "baseline"
    assert data ["fact_check"] ["used_online_retrieval"] is False
    assert data ["fact_check"] ["online_services"] == []
    assert all (claim ["online_evidence"] == [] for claim in data ["fact_check"] ["sub_claims"])
    assert isinstance (data ["fact_check"] ["analysis_time_ms"], int)

def test_analyze_explicit_baseline_never_calls_online (fast_pipeline, monkeypatch):
    def must_not_be_called (*args, **kwargs):
        raise AssertionError ("baseline mode must not call the online services")

    monkeypatch.setattr (api_main.online_search, "search_online", must_not_be_called)
    response = client.post ("/api/analyze", json = {"text": "A sentence with no local evidence.", "mode": "baseline"})
    assert response.status_code == 200
    assert response.json () ["fact_check"] ["mode"] == "baseline"

def test_analyze_enhanced_uses_a_clear_fact_check_rating (fast_pipeline, monkeypatch):
    calls = []

    def fake_online (claim, is_urdu = False):
        calls.append ((claim, is_urdu))
        return {"checked": True, "services": ["gdelt", "factcheck"],
                "items": [_online_item ("fact_check"), _online_item ("coverage")],
                "errors": [], "elapsed_ms": 123}

    monkeypatch.setattr (api_main.online_search, "search_online", fake_online)
    response = client.post ("/api/analyze", json = {"text": "A sentence with no local evidence.", "mode": "enhanced"})
    assert response.status_code == 200
    data = response.json ()
    assert calls == [("A sentence with no local evidence.", False)]
    assert data ["fact_check"] ["mode"] == "enhanced"
    assert data ["fact_check"] ["used_online_retrieval"] is True
    assert data ["fact_check"] ["online_services"] == ["gdelt", "factcheck"]

    claim = data ["fact_check"] ["sub_claims"] [0]
    # a clear rating decides the claim the local checks left undecided
    assert claim ["verdict"] == "Refuted"
    assert claim ["confidence"] == 85
    assert claim ["source"] == "Google Fact Check"
    assert "fact_check title" in claim ["evidence"] and "False" in claim ["evidence"]
    assert claim ["online_checked"] is True
    assert claim ["online_elapsed_ms"] == 123
    assert [item ["kind"] for item in claim ["online_evidence"]] == ["fact_check", "coverage"]
    assert claim ["online_evidence"] [0] ["rating"] == "False"

def test_analyze_enhanced_clear_true_rating_supports_a_claim (fast_pipeline, monkeypatch):
    monkeypatch.setattr (api_main.online_search, "search_online", lambda claim, is_urdu = False: {
        "checked": True, "services": ["factcheck"], "items": [_online_item ("fact_check", rating = "True")],
        "errors": [], "elapsed_ms": 3})
    data = client.post ("/api/analyze", json = {"text": "Another undecided sentence.", "mode": "enhanced"}).json ()
    assert data ["fact_check"] ["overall_verdict"] == "Supported"
    assert data ["fact_check"] ["sub_claims"] [0] ["verdict"] == "Supported"

def test_analyze_enhanced_caveated_rating_does_not_decide (fast_pipeline, monkeypatch):
    monkeypatch.setattr (api_main.online_search, "search_online", lambda claim, is_urdu = False: {
        "checked": True, "services": ["factcheck"], "items": [_online_item ("fact_check", rating = "Mostly False")],
        "errors": [], "elapsed_ms": 3})
    data = client.post ("/api/analyze", json = {"text": "A third undecided sentence.", "mode": "enhanced"}).json ()
    claim = data ["fact_check"] ["sub_claims"] [0]
    assert claim ["verdict"] == "Not Enough Evidence"
    assert claim ["online_evidence"] [0] ["rating"] == "Mostly False"

def test_analyze_enhanced_can_override_a_local_verdict (fast_pipeline, monkeypatch):
    class Supported (_StubResult):
        verdict = "Supported"
        confidence = 90
        evidence_text = "The local corpus says so."
        evidence_source = "Local corpus"

    monkeypatch.setattr (api_main, "verify_claim",
                         lambda claim, passage = None: Supported ())
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [SimpleNamespace (
        text = "The local corpus says so.", source = "Local corpus", bm25_score = 1.0,
        embedding_score = 1.0, combined_score = 1.0, passage_id = "p1", title = None)])
    calls = []

    def fake_online (claim, is_urdu = False):
        calls.append (claim)
        return {"checked": True, "services": ["factcheck"], "items": [_online_item ("fact_check", rating = "False")],
                "errors": [], "elapsed_ms": 4}

    monkeypatch.setattr (api_main.online_search, "search_online", fake_online)
    data = client.post ("/api/analyze", json = {"text": "A sentence the corpus supports.", "mode": "enhanced"}).json ()
    claim = data ["fact_check"] ["sub_claims"] [0]
    # a decided claim is still checked online, and a clear rating overrides the local verdict and its evidence
    assert calls == ["A sentence the corpus supports."]
    assert claim ["verdict"] == "Refuted"
    assert claim ["source"] == "Google Fact Check"
    assert "The local corpus says so." != claim ["evidence"]

def test_analyze_enhanced_keeps_a_local_verdict_without_a_clear_rating (fast_pipeline, monkeypatch):
    class Supported (_StubResult):
        verdict = "Supported"
        confidence = 90
        evidence_text = "The local corpus says so."
        evidence_source = "Local corpus"

    monkeypatch.setattr (api_main, "verify_claim",
                         lambda claim, passage = None: Supported ())
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [SimpleNamespace (
        text = "The local corpus says so.", source = "Local corpus", bm25_score = 1.0,
        embedding_score = 1.0, combined_score = 1.0, passage_id = "p1", title = None)])
    calls = []

    def fake_online (claim, is_urdu = False):
        calls.append (claim)
        return {"checked": True, "services": ["gdelt"], "items": [_online_item ("coverage")],
                "errors": [], "elapsed_ms": 2}

    monkeypatch.setattr (api_main.online_search, "search_online", fake_online)
    data = client.post ("/api/analyze", json = {"text": "A sentence the corpus decides.", "mode": "enhanced"}).json ()
    claim = data ["fact_check"] ["sub_claims"] [0]
    assert calls == ["A sentence the corpus decides."]
    assert claim ["verdict"] == "Supported"
    assert claim ["source"] == "Local corpus"

def test_decisive_fact_check_requires_an_unambiguous_rating ():
    def item (kind, rating):
        return api_main.OnlineEvidence (kind = kind, title = "t", rating = rating)

    assert api_main._decisive_fact_check ([item ("fact_check", "False")]) [1] == "Refuted"
    assert api_main._decisive_fact_check ([item ("fact_check", "Incorrect")]) [1] == "Refuted"
    assert api_main._decisive_fact_check ([item ("fact_check", "Pants on Fire")]) [1] == "Refuted"
    assert api_main._decisive_fact_check ([item ("fact_check", "True")]) [1] == "Supported"
    assert api_main._decisive_fact_check ([item ("fact_check", "Mostly True")]) is None
    assert api_main._decisive_fact_check ([item ("fact_check", "Half True")]) is None
    assert api_main._decisive_fact_check ([item ("fact_check", "Mostly False")]) is None
    assert api_main._decisive_fact_check ([item ("fact_check", "Misleading")]) is None
    assert api_main._decisive_fact_check ([item ("fact_check", None)]) is None
    assert api_main._decisive_fact_check ([item ("coverage", None)]) is None

def test_analyze_enhanced_survives_an_online_failure (fast_pipeline, monkeypatch):
    def broken (claim, is_urdu = False):
        raise RuntimeError ("network down")

    monkeypatch.setattr (api_main.online_search, "search_online", broken)
    response = client.post ("/api/analyze", json = {"text": "A sentence with no local evidence.", "mode": "enhanced"})
    assert response.status_code == 200
    data = response.json ()
    claim = data ["fact_check"] ["sub_claims"] [0]
    assert claim ["verdict"] == "Not Enough Evidence"
    assert claim ["online_evidence"] == []
    assert any ("RuntimeError" in error for error in claim ["online_errors"])

def test_analyze_reuses_a_finished_result_for_the_other_mode (fast_pipeline, monkeypatch):
    # the comparison view runs the same text twice; the second run must skip the local checks (verdicts reused unchanged)
    # and, in enhanced mode, only run the online step
    text = "A sentence shared by both modes of a comparison."
    checks = []
    monkeypatch.setattr (api_main, "verify_claim",
                         lambda claim, passage = None: checks.append (claim) or _StubResult ())
    calls = []

    def fake_online (claim, is_urdu = False):
        calls.append ((claim, is_urdu))
        return {"checked": True, "services": ["gdelt"], "items": [_online_item ("coverage")], "errors": [], "elapsed_ms": 5}

    monkeypatch.setattr (api_main.online_search, "search_online", fake_online)

    baseline = client.post ("/api/analyze", json = {"text": text, "mode": "baseline"}).json ()
    local_checks = len (checks)
    enhanced = client.post ("/api/analyze", json = {"text": text, "mode": "enhanced"}).json ()

    assert len (checks) == local_checks
    assert calls == [(text, False)]
    assert enhanced ["fact_check"] ["mode"] == "enhanced"
    assert enhanced ["fact_check"] ["used_online_retrieval"] is True
    assert [claim ["verdict"] for claim in enhanced ["fact_check"] ["sub_claims"]] == [
        claim ["verdict"] for claim in baseline ["fact_check"] ["sub_claims"]]

    again = client.post ("/api/analyze", json = {"text": text, "mode": "baseline"}).json ()
    assert len (checks) == local_checks
    assert again ["fact_check"] ["mode"] == "baseline"
    assert again ["fact_check"] ["used_online_retrieval"] is False
    assert all (claim ["online_evidence"] == [] for claim in again ["fact_check"] ["sub_claims"])

def test_analyze_rejects_an_unknown_mode ():
    response = client.post ("/api/analyze", json = {"text": "Some sentence.", "mode": "turbo"})
    assert response.status_code == 400
    assert "mode" in response.json () ["detail"]

def test_analyze_stream_enhanced_reports_the_online_step (fast_pipeline, monkeypatch):
    monkeypatch.setattr (api_main.online_search, "search_online", lambda claim, is_urdu = False: {
        "checked": True, "services": ["gdelt"], "items": [_online_item ("coverage")], "errors": [], "elapsed_ms": 7})
    events = _stream_events ("A sentence with no local evidence.", mode = "enhanced")
    online_steps = [event for event in events if event ["event"] == "step" and event ["source"] == "online"]
    assert online_steps [0] ["state"] == "checking"
    assert online_steps [-1] ["state"] == "hit"
    result = events [-1]
    assert result ["event"] == "result"
    assert result ["data"] ["fact_check"] ["mode"] == "enhanced"
    assert result ["data"] ["fact_check"] ["sub_claims"] [0] ["online_evidence"] [0] ["kind"] == "coverage"
