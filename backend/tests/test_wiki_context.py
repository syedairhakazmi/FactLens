import numpy as np
import pytest

import app.verification.wiki_context as wiki_context
import app.verification.wikipedia_verifier as wiki_verifier
from app.coreference import resolver
from app.retrieval.searcher import RetrievedPassage

def _record (page, number, title, sentence):
    return {"id": "wiki_" + str (page) + "_" + str (number), "title": title, "text": title + ": " + sentence}

def _passage (page, number, title, sentence, embedding = 0.8):
    return RetrievedPassage (text = title + ": " + sentence, source = "Wikipedia: " + title, bm25_score = 5.0,
                             embedding_score = embedding, combined_score = 1.0,
                             passage_id = "wiki_" + str (page) + "_" + str (number), title = title)

class FakeCoref:
    # stands in for fastcoref: clusters are given as the mention strings, turned into character offsets of the text
    def __init__ (self, clusters):
        self.clusters = clusters
        self.calls = 0

    def predict (self, texts):
        self.calls += 1
        predictions = []
        for text in texts:
            offsets = []
            for cluster in self.clusters:
                if not all (mention in text for mention in cluster):
                    continue
                spans, search_from = [], 0
                for mention in cluster:
                    start = text.index (mention, search_from)
                    spans.append ((start, start + len (mention)))
                    search_from = start + len (mention)
                offsets.append (spans)

            class Prediction:
                def __init__ (self, found):
                    self.found = found
                def get_clusters (self, as_strings = False):
                    return self.found
            predictions.append (Prediction (offsets))
        return predictions

def _use (monkeypatch, clusters):
    monkeypatch.setattr (resolver, "_get_model", lambda: FakeCoref (clusters))

@pytest.fixture (autouse = True)
def _fresh_cache ():
    # results are cached by window text: each test starts with an empty cache so fakes do not leak between tests
    wiki_context.clear_cache ()
    yield
    wiki_context.clear_cache ()

def test_needs_resolution_only_for_pronouns_and_unnamed_descriptions ():
    assert not wiki_context.needs_resolution ("Mount Everest is 8,849 metres tall.")
    assert wiki_context.needs_resolution ("It lies in the Himalayas.")
    assert wiki_context.needs_resolution ("Climbers reach its summit in May.")
    assert wiki_context.needs_resolution ("The mountain is climbed often.")

def test_sentence_without_references_skips_the_model (monkeypatch):
    monkeypatch.setattr (resolver, "_get_model", lambda: pytest.fail ("no model call expected"))
    window = ["Mount Everest is Earth's highest mountain.", "Mount Everest is 8,849 metres tall."]
    assert wiki_context.resolve_in_context (window) == "Mount Everest is 8,849 metres tall."

def test_same_window_is_resolved_once_across_calls (monkeypatch):
    fake = FakeCoref ([["Mount Everest", "It"]])
    monkeypatch.setattr (resolver, "_get_model", lambda: fake)
    window = ["Mount Everest is the highest mountain.", "It is in Asia."]
    assert wiki_context.resolve_many_in_context ([window, window]) == ["Mount Everest is in Asia."] * 2
    assert wiki_context.resolve_in_context (window) == "Mount Everest is in Asia."
    assert fake.calls == 1

def test_long_window_keeps_lead_and_recent_sentences (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_CONTEXT_WINDOW", "2")
    seen = []
    class Recording (FakeCoref):
        def predict (self, texts):
            seen.extend (texts)
            return super ().predict (texts)
    monkeypatch.setattr (resolver, "_get_model", lambda: Recording ([["Mount Everest", "It"]]))
    window = ["Mount Everest is the highest mountain.", "Lead two."] + ["Filler " + str (n) + "." for n in range (6)] + ["It is in Asia."]
    assert wiki_context.resolve_in_context (window) == "Mount Everest is in Asia."
    assert seen == ["Mount Everest is the highest mountain. Lead two. Filler 4. Filler 5. It is in Asia."]

def test_page_window_keeps_page_order_up_to_the_sentence ():
    records = [_record (7, 2, "Mount Everest", "Third sentence here."), _record (9, 0, "Nepal", "Other page sentence."),
               _record (7, 0, "Mount Everest", "First sentence here."), _record (7, 1, "Mount Everest", "Second sentence here.")]
    assert wiki_context.page_window (records, "wiki_7_1") == ["First sentence here.", "Second sentence here."]
    assert wiki_context.page_window (records, "not-a-wikipedia-id") is None

def test_pronoun_resolved_from_an_earlier_sentence (monkeypatch):
    _use (monkeypatch, [["Mount Everest", "It", "its"]])
    window = ["Mount Everest is Earth's highest mountain above sea level.",
              "It lies in the Himalayas and marks part of the China-Nepal border at its summit."]
    assert wiki_context.resolve_in_context (window) == \
        "Mount Everest lies in the Himalayas and marks part of the China-Nepal border at Mount Everest's summit."

def test_description_resolved_but_named_mention_left_alone (monkeypatch):
    _use (monkeypatch, [["Mount Everest", "The mountain", "Mount Everest"]])
    window = ["Mount Everest is in Asia.", "The mountain is climbed often and Mount Everest is tall."]
    assert wiki_context.resolve_in_context (window) == "Mount Everest is climbed often and Mount Everest is tall."

def test_nothing_resolved_without_earlier_context (monkeypatch):
    # a lone sentence: the page title alone is never used as the referent
    monkeypatch.setattr (resolver, "_get_model", lambda: pytest.fail ("no model call expected"))
    assert wiki_context.resolve_in_context (["It lies in the Himalayas."]) == "It lies in the Himalayas."

def test_referent_named_only_inside_the_sentence_is_not_used (monkeypatch):
    _use (monkeypatch, [["it", "the tower"]])
    window = ["Paris has many sights.", "Visitors say it is the tower they remember."]
    assert wiki_context.resolve_in_context (window) == "Visitors say it is the tower they remember."

def test_shortest_clean_name_is_used (monkeypatch):
    _use (monkeypatch, [["physicist Albert Einstein (1879", "Albert Einstein", "He"]])
    window = ["He was a physicist Albert Einstein (1879 born.", "Albert Einstein worked in Bern.", "He received the Nobel Prize."]
    assert wiki_context.resolve_in_context (window) == "Albert Einstein received the Nobel Prize."

def test_model_failure_leaves_sentence_unchanged (monkeypatch):
    class Broken:
        def predict (self, texts):
            raise RuntimeError ("gpu error")
    monkeypatch.setattr (resolver, "_get_model", lambda: Broken ())
    assert wiki_context.resolve_in_context (["Mount Everest is tall.", "It is in Asia."]) == "It is in Asia."

def test_all_candidates_are_resolved_in_one_model_call (monkeypatch):
    fake = FakeCoref ([["Mount Everest", "It"], ["Nepal", "It"]])
    monkeypatch.setattr (resolver, "_get_model", lambda: fake)
    records = [_record (7, 0, "Mount Everest", "Mount Everest is the highest mountain."),
               _record (7, 1, "Mount Everest", "It marks part of the border."),
               _record (9, 0, "Nepal", "Nepal is a country in Asia."),
               _record (9, 1, "Nepal", "It borders China.")]
    passages = [_passage (7, 1, "Mount Everest", "It marks part of the border."), _passage (9, 1, "Nepal", "It borders China."),
                _passage (9, 0, "Nepal", "Nepal is a country in Asia.")]
    judged = wiki_context.sentences_in_context (records, passages, wiki_verifier._strip_title)
    assert judged == ["Mount Everest marks part of the border.", "Nepal borders China.", "Nepal is a country in Asia."]
    assert fake.calls == 1

def test_switch_off_returns_original_sentences (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_CONTEXT", "0")
    monkeypatch.setattr (resolver, "_get_model", lambda: pytest.fail ("no model call expected"))
    passage = _passage (7, 1, "Mount Everest", "It is in Asia.")
    records = [_record (7, 0, "Mount Everest", "Mount Everest is tall."), _record (7, 1, "Mount Everest", "It is in Asia.")]
    assert wiki_context.sentences_in_context (records, [passage], wiki_verifier._strip_title) == ["It is in Asia."]

# --- verifier: judged in context, shown as written, related sentences on "not enough evidence" ---

def _setup_verifier (monkeypatch, passages, records, probabilities, seen_premises):
    monkeypatch.setattr (wiki_verifier, "is_enabled", lambda: True)
    monkeypatch.setattr (wiki_verifier, "retrieve_wikipedia", lambda claim_text, top_k = 8: passages)
    monkeypatch.setattr (wiki_verifier, "fetch_wikipedia_passages", lambda claim_text: records)
    def fake_nli (pairs):
        seen_premises.extend (premise for premise, _ in pairs)
        return np.array (probabilities [:len (pairs)])
    monkeypatch.setattr (wiki_verifier, "nli_probabilities", fake_nli)

def test_verifier_judges_resolved_sentence_but_shows_original (monkeypatch):
    _use (monkeypatch, [["Mount Everest", "It"]])
    records = [_record (7, 0, "Mount Everest", "Mount Everest is the highest mountain."),
               _record (7, 1, "Mount Everest", "It marks part of the China-Nepal border.")]
    passage = _passage (7, 1, "Mount Everest", "It marks part of the China-Nepal border.")
    seen = []
    _setup_verifier (monkeypatch, [passage], records, [(0.0, 0.99, 0.01)], seen)
    result, deciding = wiki_verifier.verify_with_wikipedia ("Mount Everest is on the China-Nepal border.")
    assert seen == ["Mount Everest marks part of the China-Nepal border."]
    assert result.verdict == "Supported"
    assert result.evidence_text == "It marks part of the China-Nepal border."
    assert deciding is passage

def test_not_enough_evidence_carries_related_sentences (monkeypatch):
    monkeypatch.setenv ("FACTLENS_WIKI_CONTEXT", "0")
    passages = [_passage (1, 0, "Renewable energy in India", "Renewable sources are over half of India's electricity capacity."),
                _passage (2, 0, "Renewable energy in Germany", "In 2025 renewable sources were 23.8% of Germany's energy use."),
                _passage (3, 0, "Photosynthesis", "Plants convert light into chemical energy.")]
    seen = []
    neutral = (0.0, 0.0, 1.0)
    _setup_verifier (monkeypatch, passages, [], [neutral, neutral, neutral], seen)
    result, deciding = wiki_verifier.verify_with_wikipedia ("Renewable sources generated more electricity than coal.")
    assert result.verdict == "Not Enough Evidence"
    assert deciding is None
    sources = [source for _, source in result.related]
    assert "Wikipedia: Renewable energy in India" in sources
    assert "Wikipedia: Renewable energy in Germany" in sources
    assert "Wikipedia: Photosynthesis" not in sources   # does not mention the claim's subject
    assert len (result.related) <= wiki_verifier.MAX_RELATED
