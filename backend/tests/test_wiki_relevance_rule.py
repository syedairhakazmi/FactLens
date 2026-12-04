import json

import numpy as np
import pytest

import app.verification.wikipedia_verifier as wv
from app.retrieval.searcher import RetrievedPassage

CLAIM = "The Moon does not produce its own light."

def _passage (number, title, sentence):
    return RetrievedPassage (text = title + ": " + sentence, source = "Wikipedia: " + title, bm25_score = 5.0, embedding_score = 0.8,
                             combined_score = 1.0, passage_id = "wiki_1_" + str (number), title = title)

@pytest.fixture (autouse = True)
def _verifier (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_CONTEXT", "0")        # judge the sentences as written
    monkeypatch.delenv ("FACTLENS_WIKI_MIN_RELEVANCE", raising = False)
    monkeypatch.delenv ("FACTLENS_WIKI_TRACE", raising = False)
    monkeypatch.setattr (wv, "is_enabled", lambda: True)
    monkeypatch.setattr (wv, "fetch_wikipedia_passages", lambda claim: [])

def _use (monkeypatch, passages, probabilities, relevance):
    monkeypatch.setattr (wv, "retrieve_wikipedia", lambda claim, top_k = 8: passages)
    monkeypatch.setattr (wv, "nli_probabilities", lambda pairs: np.array (probabilities [:len (pairs)]))
    monkeypatch.setattr (wv, "relevance_scores", lambda claim, sentences: None if relevance is None else np.array (relevance [:len (sentences)]))

MOON_DOG = _passage (0, "Moon dog", "They typically appear as a pair of faint patches of light, around 22 degrees to the left and right of the Moon.")

def test_without_the_rule_an_off_topic_sentence_refutes (monkeypatch):
    # the behaviour before the rule: one strong contradiction that mentions "Moon" is enough
    _use (monkeypatch, [MOON_DOG], [(0.97, 0.01, 0.02)], [-4.0])
    result, passage = wv.verify_with_wikipedia (CLAIM)
    assert result.verdict == "Refuted" and passage is MOON_DOG

def test_off_topic_sentence_cannot_refute_when_the_rule_is_on (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_MIN_RELEVANCE", "0")
    _use (monkeypatch, [MOON_DOG], [(0.97, 0.01, 0.02)], [-4.0])
    result, passage = wv.verify_with_wikipedia (CLAIM)
    assert result.verdict == "Not Enough Evidence" and passage is None

def test_on_topic_sentence_still_decides_when_the_rule_is_on (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_MIN_RELEVANCE", "0")
    on_topic = _passage (1, "Moon", "The Moon does not emit light of its own; it reflects sunlight.")
    _use (monkeypatch, [MOON_DOG, on_topic], [(0.97, 0.01, 0.02), (0.01, 0.97, 0.02)], [-4.0, 6.5])
    result, passage = wv.verify_with_wikipedia (CLAIM)
    assert result.verdict == "Supported" and passage is on_topic

def test_the_same_cutoff_applies_to_support (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_MIN_RELEVANCE", "3")
    sentence = _passage (2, "Moon", "The Moon is Earth's only natural satellite.")
    _use (monkeypatch, [sentence], [(0.01, 0.97, 0.02)], [1.0])
    assert wv.verify_with_wikipedia ("The Moon is a natural satellite.") [0].verdict == "Not Enough Evidence"

def test_missing_relevance_model_keeps_the_earlier_behaviour (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_MIN_RELEVANCE", "0")
    _use (monkeypatch, [MOON_DOG], [(0.97, 0.01, 0.02)], None)
    assert wv.verify_with_wikipedia (CLAIM) [0].verdict == "Refuted"

def test_a_bad_cutoff_value_turns_the_rule_off (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_MIN_RELEVANCE", "high")
    _use (monkeypatch, [MOON_DOG], [(0.97, 0.01, 0.02)], [-4.0])
    assert wv.verify_with_wikipedia (CLAIM) [0].verdict == "Refuted"

def test_trace_records_every_candidate_and_the_verdict (monkeypatch, tmp_path):
    trace = tmp_path / "trace.jsonl"
    monkeypatch.setenv ("FACTLENS_WIKI_TRACE", str (trace))
    _use (monkeypatch, [MOON_DOG], [(0.97, 0.01, 0.02)], [-4.0])
    wv.verify_with_wikipedia (CLAIM)
    record = json.loads (trace.read_text (encoding = "utf-8").splitlines () [0])
    assert record ["claim"] == CLAIM and record ["verdict"] == "Refuted" and record ["deciding_id"] == "wiki_1_0"
    row = record ["candidates"] [0]
    assert row ["relevance"] == -4.0 and row ["contradiction"] == 0.97 and row ["grounded_any"] is True
