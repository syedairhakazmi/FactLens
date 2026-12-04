import pytest

import app.translation.nllb as nllb
import app.translation.translator as translator

@pytest.fixture (autouse = True)
def clean_state (monkeypatch):
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", None)
    monkeypatch.setattr (nllb, "_LOAD_FAILED", False)
    monkeypatch.delenv ("FACTLENS_TRANSLATOR", raising = False)
    monkeypatch.setattr (translator, "_TRANSLATION_CACHE", {})
    # IndicTrans2 is off unless a test turns it on, so these tests never load the real model
    monkeypatch.setattr (translator, "translate_ur_to_en_indictrans", lambda text: None)

class FakeModel:
    def __init__ (self):
        self.calls = []
    def translate_text (self, text, source_lang, target_lang):
        self.calls.append ((text, source_lang, target_lang))
        return "offline:" + text

def _online_must_not_run (monkeypatch):
    def fail (*args, **kwargs):
        raise AssertionError ("online api must not be called")
    monkeypatch.setattr (translator, "_translate_online", fail)

def test_translate_text_uses_offline_model_first (monkeypatch):
    model = FakeModel ()
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", model)
    _online_must_not_run (monkeypatch)
    assert translator.translate_text ("  hello  ", "en", "ur") == "offline:hello"
    assert model.calls == [("hello", "en", "ur")]

def test_translate_ur_to_en_and_en_to_ur_helpers_use_offline (monkeypatch):
    # with IndicTrans2 unavailable both directions go to nllb
    model = FakeModel ()
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", model)
    _online_must_not_run (monkeypatch)
    translator.translate_ur_to_en ("سلام")
    translator.translate_en_to_ur ("hello")
    assert model.calls == [("سلام", "ur", "en"), ("hello", "en", "ur")]

def test_urdu_to_english_uses_indictrans2_first (monkeypatch):
    model = FakeModel ()
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", model)
    monkeypatch.setattr (translator, "translate_ur_to_en_indictrans", lambda text: "indictrans:" + text)
    _online_must_not_run (monkeypatch)
    assert translator.translate_ur_to_en ("سلام") == "indictrans:سلام"
    # english -> urdu is not an IndicTrans2 direction here: it stays on nllb
    assert translator.translate_en_to_ur ("hello") == "offline:hello"
    assert model.calls == [("hello", "en", "ur")]

def test_urdu_to_english_falls_back_to_nllb_when_indictrans2_fails (monkeypatch):
    model = FakeModel ()
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", model)
    monkeypatch.setattr (translator, "translate_ur_to_en_indictrans", lambda text: None)
    _online_must_not_run (monkeypatch)
    assert translator.translate_ur_to_en ("سلام") == "offline:سلام"

def test_nllb_switch_skips_indictrans2 (monkeypatch):
    monkeypatch.setenv ("FACTLENS_TRANSLATOR", "nllb")
    model = FakeModel ()
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", model)
    monkeypatch.setattr (translator, "translate_ur_to_en_indictrans", lambda text: pytest.fail ("IndicTrans2 must be skipped"))
    assert translator.translate_ur_to_en ("سلام") == "offline:سلام"

def test_falls_back_to_online_when_model_cannot_load (monkeypatch):
    def broken_loader ():
        raise RuntimeError ("no model files")
    monkeypatch.setattr (nllb, "NllbTranslator", broken_loader)
    monkeypatch.setattr (translator, "_translate_online", lambda text, source, target: "online:" + text)
    assert translator.translate_text ("hello", "en", "ur") == "online:hello"
    assert nllb._LOAD_FAILED is True
    # a second call does not try to load the model again
    monkeypatch.setattr (nllb, "NllbTranslator", lambda: pytest.fail ("must not retry loading"))
    assert translator.translate_text ("again", "en", "ur") == "online:again"

def test_falls_back_to_online_when_offline_translation_raises (monkeypatch):
    class Exploding:
        def translate_text (self, *args):
            raise RuntimeError ("cuda out of memory")
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", Exploding ())
    monkeypatch.setattr (translator, "_translate_online", lambda text, source, target: "online:" + text)
    assert translator.translate_text ("hello", "en", "ur") == "online:hello"

def test_api_switch_skips_offline_model (monkeypatch):
    monkeypatch.setenv ("FACTLENS_TRANSLATOR", "api")
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", FakeModel ())
    monkeypatch.setattr (translator, "_translate_online", lambda text, source, target: "online:" + text)
    assert translator.translate_text ("hello", "en", "ur") == "online:hello"

def test_unsupported_language_pair_uses_online (monkeypatch):
    model = FakeModel ()
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", model)
    monkeypatch.setattr (translator, "_translate_online", lambda text, source, target: "online:" + text)
    assert translator.translate_text ("bonjour", "fr", "en") == "online:bonjour"
    assert model.calls == []

def test_empty_text_returns_empty_without_translating (monkeypatch):
    _online_must_not_run (monkeypatch)
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", FakeModel ())
    assert translator.translate_text ("   ") == ""

def test_translate_offline_ignores_blank_model_output (monkeypatch):
    class Blank:
        def translate_text (self, *args):
            return "  "
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", Blank ())
    assert nllb.translate_offline ("hello", "en", "ur") is None

def test_translate_text_joins_translated_sentences (monkeypatch):
    # NllbTranslator.translate_text splits into sentences, translates them, and joins them in order
    instance = nllb.NllbTranslator.__new__ (nllb.NllbTranslator)
    instance.translate = lambda sentences, source, target: ["T(" + sentence + ")" for sentence in sentences]
    assert instance.translate_text ("First one. Second one? Third!", "en", "ur") == "T(First one.) T(Second one?) T(Third!)"
    assert instance.translate_text ("", "en", "ur") == ""

def test_urdu_question_keeps_its_question_mark_in_english ():
    from app.translation.indictrans import keep_question, is_urdu_question
    assert keep_question ("کیا آج بارش ہوگی؟", "is it going to rain today") == "is it going to rain today?"
    assert keep_question ("کیا آج بارش ہوگی", "Is it going to rain today.") == "Is it going to rain today?"
    assert keep_question ("روم اٹلی کا دارالحکومت ہے۔", "Rome is the capital of Italy.") == "Rome is the capital of Italy."
    # کیا as the verb "did", not at the start: not a question
    assert is_urdu_question ("اس نے اپنا کام کیا۔") is False
    assert is_urdu_question ("آپ کیسے ہیں؟") is True

def test_repeated_text_is_translated_once (monkeypatch):
    model = FakeModel ()
    monkeypatch.setattr (nllb, "_SHARED_TRANSLATOR", model)
    assert translator.translate_en_to_ur ("hello") == "offline:hello"
    assert translator.translate_en_to_ur ("hello") == "offline:hello"
    assert model.calls == [("hello", "en", "ur")]

def test_online_results_are_not_cached (monkeypatch):
    monkeypatch.setenv ("FACTLENS_TRANSLATOR", "api")
    answers = iter (["first", "second"])
    monkeypatch.setattr (translator, "_translate_online", lambda text, source, target: next (answers))
    assert translator.translate_en_to_ur ("hello") == "first"
    assert translator.translate_en_to_ur ("hello") == "second"
