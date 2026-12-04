from fastapi.testclient import TestClient

import app.api.main as api_main
import app.translation.translator as translator
from app.retrieval.searcher import RetrievedPassage

client = TestClient (api_main.app)

def _passage (text, original = ""):
    return RetrievedPassage (text = text, source = "FEVER", bm25_score = 1.0, embedding_score = 0.5, combined_score = 0.5,
                             passage_id = "p1", title = "", original_text = original)

def test_stored_urdu_evidence_is_used_and_nothing_is_translated (monkeypatch):
    monkeypatch.setattr (api_main, "translate_en_to_ur", lambda text: (_ for _ in ()).throw (AssertionError ("no runtime translation")))
    passage = _passage ("The Eiffel Tower is in Paris.", original = "ایفل ٹاور پیرس میں ہے۔")
    assert api_main._stored_urdu_evidence (passage, passage.text) == "ایفل ٹاور پیرس میں ہے۔"

def test_missing_urdu_evidence_is_left_pending_not_translated (monkeypatch):
    monkeypatch.setattr (api_main, "get_stored_translation", lambda passage_id, lang: None)
    passage = _passage ("Penguins are flightless birds.")
    assert api_main._stored_urdu_evidence (passage, passage.text) is None
    assert api_main._stored_urdu_evidence (None, "anything") is None

def test_translate_endpoint_batches_and_keeps_order (monkeypatch):
    calls = []
    def fake_many (texts, source, target):
        calls.append ((list (texts), source, target))
        return ["ur:" + text for text in texts]
    monkeypatch.setattr (api_main, "translate_many", fake_many)
    response = client.post ("/api/translate", json = {"texts": ["one", "two"], "source_lang": "en", "target_lang": "ur"})
    assert response.status_code == 200
    assert response.json () ["translations"] == ["ur:one", "ur:two"]
    assert calls == [(["one", "two"], "en", "ur")]

def test_translate_endpoint_rejects_bad_requests ():
    assert client.post ("/api/translate", json = {"texts": ["x"], "source_lang": "en", "target_lang": "en"}).status_code == 400
    assert client.post ("/api/translate", json = {"texts": ["x"] * 21}).status_code == 400
    assert client.post ("/api/translate", json = {"texts": ["x" * 3001]}).status_code == 400

def test_translate_many_sends_uncached_texts_in_one_batch (monkeypatch):
    import app.translation.nllb as nllb

    class FakeNllb:
        def __init__ (self):
            self.batches = []
        def translate (self, sentences, source, target):
            self.batches.append (list (sentences))
            return ["ur:" + s for s in sentences]

    fake = FakeNllb ()
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", fake)
    monkeypatch.setattr (translator, "_TRANSLATION_CACHE", {("cached.", "en", "ur", "auto"): "from cache"})
    monkeypatch.delenv ("FACTLENS_TRANSLATOR", raising = False)
    result = translator.translate_many (["First one. Second one.", "cached.", "", "Third."], "en", "ur")
    assert result == ["ur:First one. ur:Second one.", "from cache", "", "ur:Third."]
    assert fake.batches == [["First one.", "Second one.", "Third."]]
