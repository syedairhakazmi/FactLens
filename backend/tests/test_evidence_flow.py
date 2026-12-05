# the order the evidence sources are tried in for a claim: urdu text starts in the urdu corpus, english text in the english corpus,
# every corpus is retried with deeper results when none decides, and wikipedia is the last resort.
# after the verdict, the evidence-conflicts pass re-reads the top passages for its explanatory panel; it never changes the verdict
from app.api import main as api_main
from app.coreference import resolver
from app.retrieval.searcher import RetrievedPassage
from app.verification.verifier import VerificationResult

def _passage (text = "Some passage."):
    return RetrievedPassage (text = text, source = "S", bm25_score = 1.0, embedding_score = 0.5, combined_score = 0.9, passage_id = "p1", title = "T")

def _flow (monkeypatch, urdu_input, english):
    calls = []
    monkeypatch.setattr (resolver, "_get_model", lambda: None)
    monkeypatch.setattr (api_main, "translate_ur_to_en", lambda text: english)
    # no real translation model: an english claim's chain must not gain an urdu corpus step from a working en->ur model
    monkeypatch.setattr (api_main, "translate_en_to_ur", lambda text: "")
    def retrieve (query, corpus = None, top_k = 3, lang = None):
        calls.append (("urdu corpus" if lang == "ur" else "english corpus", top_k))
        return [_passage () for _ in range (top_k)]
    monkeypatch.setattr (api_main, "retrieve", retrieve)
    monkeypatch.setattr (api_main, "retrieve_translated", lambda query, top_k = 3: calls.append (("translated corpus", top_k)) or [_passage () for _ in range (top_k)])
    monkeypatch.setattr (api_main, "get_stored_translation", lambda passage_id, lang: "Some passage.")
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: calls.append (("wikipedia", 1)) or (None, None))
    monkeypatch.setattr (api_main, "tries_other_readings", lambda: False)
    monkeypatch.setattr (api_main, "verify_claim", lambda claim, passage: VerificationResult (
        verdict = "Not Enough Evidence", confidence = 0, evidence_text = None, evidence_source = None, reason = "No evidence."))
    return calls

def test_urdu_claim_goes_urdu_corpus_then_translated_then_english_then_retry_then_wikipedia (monkeypatch):
    calls = _flow (monkeypatch, True, "Paris is in France.")
    api_main.analyze_pipeline (api_main.AnalyzeRequest (text = "پیرس فرانس میں ہے۔"))
    assert [name for name, _ in calls] == [
        "urdu corpus", "translated corpus", "english corpus",      # first pass, best passage only
        "urdu corpus", "translated corpus", "english corpus",      # retry, deeper
        "wikipedia",
        "english corpus", "translated corpus", "urdu corpus",      # evidence-conflicts pass
    ]
    assert calls [0] [1] == 1 and calls [3] [1] == api_main.RETRY_TOP_K

def test_english_claim_goes_english_corpus_then_translated_then_retry_then_wikipedia (monkeypatch):
    calls = _flow (monkeypatch, False, "")
    api_main.analyze_pipeline (api_main.AnalyzeRequest (text = "Paris is in France."))
    assert [name for name, _ in calls] == [
        "english corpus", "translated corpus", "english corpus", "translated corpus", "wikipedia",
        "english corpus", "translated corpus",  # evidence-conflicts pass
    ]

def test_urdu_corpus_is_searched_with_the_claims_own_sentence (monkeypatch):
    seen = []
    calls = _flow (monkeypatch, True, "Paris is in France.")
    original = api_main.retrieve
    def retrieve (query, corpus = None, top_k = 3, lang = None):
        if lang == "ur":
            seen.append (query)
        return original (query, corpus, top_k, lang)
    monkeypatch.setattr (api_main, "retrieve", retrieve)
    api_main.analyze_pipeline (api_main.AnalyzeRequest (text = "پیرس فرانس میں ہے۔"))
    assert seen and seen [0] == "پیرس فرانس میں ہے۔"
