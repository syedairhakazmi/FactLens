import app.retrieval.searcher as searcher
from app.retrieval.searcher import RetrievedPassage

def _passage (passage_id, title, score, source = "Urdu-News-Augmented"):
    return RetrievedPassage (text = "متن", source = source, bm25_score = score, embedding_score = score, combined_score = score,
                             passage_id = passage_id, title = title)

class _FakeIndex:
    def __init__ (self, passages):
        self.passages, self.asked = passages, []
    def search (self, query, top_k = 3):
        self.asked.append (top_k)
        return self.passages [:top_k]

URDU = "انسانی جسم میں 206 ہڈیاں ہوتی ہیں۔"

def _use (monkeypatch, passages):
    index = _FakeIndex (passages)
    monkeypatch.setattr (searcher, "get_urdu_index", lambda: index)
    return index

def test_fake_labelled_passages_are_not_returned (monkeypatch):
    _use (monkeypatch, [_passage ("una_hlth78_0", "Urdu News (Fake) - hlth78.txt", 0.99),
                        _passage ("ax_urdu_119_0", "Ax-to-Grind Urdu (FAKE)", 0.95, source = "Ax-to-Grind-Urdu"),
                        _passage ("una_hlth12_0", "Urdu News (Real) - hlth12.txt", 0.60)])
    found = searcher.retrieve (URDU, top_k = 1, lang = "ur")
    assert [p.passage_id for p in found] == ["una_hlth12_0"]

def test_fake_is_recognised_in_the_title_the_source_or_the_id ():
    assert searcher.is_fake_passage (_passage ("a_1", "Urdu News (Fake) - x.txt", 0.5))
    assert searcher.is_fake_passage (_passage ("a_1", "Plain title", 0.5, source = "Some FAKE feed"))
    assert searcher.is_fake_passage (_passage ("una_biz29.fake_0", "Plain title", 0.5))
    assert not searcher.is_fake_passage (_passage ("una_hlth12_0", "Urdu News (Real) - hlth12.txt", 0.5))

def test_enough_extra_hits_are_requested_to_still_fill_top_k (monkeypatch):
    index = _use (monkeypatch, [_passage ("r%d" % n, "Urdu News (Real)", 0.9 - n / 100) for n in range (30)])
    assert len (searcher.retrieve (URDU, top_k = 3, lang = "ur")) == 3
    assert index.asked == [3 + searcher._FAKE_SEARCH_MARGIN]

def test_switch_brings_the_fake_passages_back (monkeypatch):
    monkeypatch.setenv ("FACTLENS_URDU_INCLUDE_FAKE", "1")
    _use (monkeypatch, [_passage ("una_hlth78_0", "Urdu News (Fake) - hlth78.txt", 0.99),
                        _passage ("una_hlth12_0", "Urdu News (Real) - hlth12.txt", 0.60)])
    assert searcher.retrieve (URDU, top_k = 1, lang = "ur") [0].passage_id == "una_hlth78_0"

def test_only_fake_hits_fall_through_to_the_english_index (monkeypatch):
    _use (monkeypatch, [_passage ("una_hlth78_0", "Urdu News (Fake) - hlth78.txt", 0.99)])
    english = [_passage ("en_1", "English passage", 0.4)]
    class _English:
        def search (self, query, top_k = 3):
            return english
    monkeypatch.setattr (searcher, "get_global_index", lambda: _English ())
    assert searcher.retrieve (URDU, top_k = 1, lang = "ur") == english
