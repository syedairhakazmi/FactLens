import os
import sys
import pytest

import app.retrieval.searcher as searcher
from app.retrieval.searcher import save_dataset_to_file, retrieve_translated, get_stored_translation, RetrievedPassage
from app.api.main import _urdu_evidence

sys.path.insert (0, os.path.join (os.path.dirname (__file__), "..", "scripts"))
from build_translated_corpus import split_sentences, detect_language, is_fake_passage, select_frequent_passages, build_translated_record

URDU_EN_RECORDS = [
    {
        "id": "ur_1",
        "title": "Urdu news",
        "source": "Urdu News (machine-translated from Urdu)",
        "text": "The Pakistan cricket team won the series against Australia in Lahore.",
        "original_text": "پاکستان کرکٹ ٹیم نے لاہور میں آسٹریلیا کے خلاف سیریز جیت لی۔",
    },
    {
        "id": "ur_2",
        "title": "Urdu news",
        "source": "Urdu News (machine-translated from Urdu)",
        "text": "Gold prices fell sharply in the Karachi market today.",
        "original_text": "کراچی کی مارکیٹ میں آج سونے کی قیمت میں تیزی سے کمی ہوئی۔",
    },
]

EN_UR_RECORDS = [
    {"id": "fever_eiffel_1", "title": "Eiffel Tower", "source": "FEVER 2018 (machine-translated from English)", "text": "ایفل ٹاور پیرس میں ہے۔", "original_text": "The Eiffel Tower is in Paris."},
]

@pytest.fixture
def translated_files (tmp_path, monkeypatch):
    urdu_en_path = str (tmp_path / "corpus_urdu_en.jsonl")
    en_ur_path = str (tmp_path / "corpus_en_ur.jsonl")
    save_dataset_to_file (URDU_EN_RECORDS, urdu_en_path)
    save_dataset_to_file (EN_UR_RECORDS, en_ur_path)
    monkeypatch.setattr (searcher, "_URDU_EN_DATASET_FILE", urdu_en_path)
    monkeypatch.setattr (searcher, "_URDU_EN_CACHE_FILE", str (tmp_path / "corpus_urdu_en_embeddings.npy"))
    monkeypatch.setattr (searcher, "_EN_UR_DATASET_FILE", en_ur_path)
    monkeypatch.setattr (searcher, "_GLOBAL_TRANSLATED_INDEX", None)
    monkeypatch.setattr (searcher, "_STORED_TRANSLATIONS", None)
    return tmp_path

def test_retrieve_translated_returns_empty_when_not_built (tmp_path, monkeypatch):
    monkeypatch.setattr (searcher, "_URDU_EN_DATASET_FILE", str (tmp_path / "missing.jsonl"))
    monkeypatch.setattr (searcher, "_GLOBAL_TRANSLATED_INDEX", None)
    assert retrieve_translated ("Pakistan won the cricket series") == []

def test_retrieve_translated_finds_passage_with_original_urdu (translated_files):
    results = retrieve_translated ("Pakistan won the cricket series against Australia", top_k = 1)
    assert len (results) == 1
    assert results [0].passage_id == "ur_1"
    assert results [0].original_text.startswith ("پاکستان")

def test_get_stored_translation_both_directions (translated_files):
    assert get_stored_translation ("ur_2", "en") == "Gold prices fell sharply in the Karachi market today."
    assert get_stored_translation ("fever_eiffel_1", "ur") == "ایفل ٹاور پیرس میں ہے۔"
    assert get_stored_translation ("unknown_id", "en") is None
    assert get_stored_translation ("", "ur") is None

def test_urdu_evidence_uses_stored_translation_without_runtime_call (translated_files, monkeypatch):
    def fail_translate (text):
        raise AssertionError ("runtime translation should not be called")
    monkeypatch.setattr ("app.api.main.translate_en_to_ur", fail_translate)
    passage = RetrievedPassage (text = "The Eiffel Tower is in Paris.", source = "FEVER 2018", bm25_score = 1.0, embedding_score = 0.9, combined_score = 0.9, passage_id = "fever_eiffel_1")
    assert _urdu_evidence (passage, passage.text) == "ایفل ٹاور پیرس میں ہے۔"

def test_urdu_evidence_prefers_original_urdu_text (translated_files):
    passage = RetrievedPassage (text = URDU_EN_RECORDS [0] ["text"], source = "Urdu News", bm25_score = 1.0, embedding_score = 0.9, combined_score = 0.9, passage_id = "ur_1", original_text = URDU_EN_RECORDS [0] ["original_text"])
    assert _urdu_evidence (passage, passage.text) == URDU_EN_RECORDS [0] ["original_text"]

def test_urdu_evidence_falls_back_to_runtime_for_placeholder_text (translated_files, monkeypatch):
    monkeypatch.setattr ("app.api.main.translate_en_to_ur", lambda text: "runtime:" + text)
    passage = RetrievedPassage (text = "The Eiffel Tower is in Paris.", source = "FEVER 2018", bm25_score = 1.0, embedding_score = 0.9, combined_score = 0.9, passage_id = "fever_eiffel_1")
    assert _urdu_evidence (passage, "No verifiable evidence found.") == "runtime:No verifiable evidence found."
    assert _urdu_evidence (None, "No candidate evidence passages found in the corpus.") is None

def test_split_sentences_handles_english_and_urdu ():
    assert split_sentences ("First sentence. Second one? Third!") == ["First sentence.", "Second one?", "Third!"]
    assert split_sentences ("پہلا جملہ۔ دوسرا جملہ؟") == ["پہلا جملہ۔", "دوسرا جملہ؟"]
    assert split_sentences ("") == []

def test_detect_language ():
    assert detect_language ("پاکستان کا دارالحکومت اسلام آباد ہے۔") == "ur"
    assert detect_language ("The capital of Pakistan is Islamabad.") == "en"

def test_is_fake_passage ():
    assert is_fake_passage ({"title": "Urdu News (Fake) - biz29.fake.txt", "source": "Urdu-News-Augmented"})
    assert is_fake_passage ({"title": "x", "source": "Ax-to-Grind Urdu (FAKE)"})
    assert not is_fake_passage ({"title": "UrduFactCheck Claim (true)", "source": "UrduFactCheck (MBZUAI)"})

def test_select_frequent_passages_prefers_topic_words ():
    passages = []
    for index in range (10):
        passages.append ({"id": "filler_" + str (index), "text": "unrelated filler words number " + str (index)})
    for index in range (4):
        passages.append ({"id": "topic_" + str (index), "text": "cricket match series team wins " + str (index)})
    selected = select_frequent_passages (passages, "en", 4)
    assert sorted (record ["id"] for record in selected) == ["topic_0", "topic_1", "topic_2", "topic_3"]
    assert len (select_frequent_passages (passages, "en", 0)) == len (passages)

class _FakeTranslator:
    def translate (self, sentences, source_lang, target_lang):
        return ["EN(" + sentence + ")" for sentence in sentences]

def test_translate_corpus_translates_urdu_copies_english_and_resumes (tmp_path, monkeypatch):
    import build_translated_corpus as builder
    monkeypatch.setattr (builder, "DATA_DIR", str (tmp_path))
    records = [
        {"id": "u1", "title": "News", "source": "BBC Urdu", "text": "سونے کی قیمت گر گئی۔ مارکیٹ بند ہو گئی۔"},
        {"id": "e1", "title": "Claim (true)", "source": "UrduFactCheck", "text": "Isaac Newton discovered gravity."},
        {"id": "f1", "title": "Urdu News (Fake)", "source": "Urdu-News", "text": "جھوٹی خبر۔"},
    ]
    save_dataset_to_file (records, str (tmp_path / "corpus_urdu_sample.jsonl"))

    written = builder.translate_corpus (_FakeTranslator (), "ur", "sample", 0, False, 32)
    assert written == 2
    output = {record ["id"]: record for record in searcher.load_dataset_from_file (str (tmp_path / "corpus_urdu_en.jsonl"))}
    assert set (output) == {"u1", "e1"}
    assert output ["u1"] ["text"] == "EN(سونے کی قیمت گر گئی۔) EN(مارکیٹ بند ہو گئی۔)"
    assert output ["u1"] ["original_text"] == records [0] ["text"]
    assert output ["e1"] ["text"] == "Isaac Newton discovered gravity."

    # a second run finds everything already done
    assert builder.translate_corpus (_FakeTranslator (), "ur", "sample", 0, False, 32) == 0

def test_build_translated_record_keeps_original ():
    record = {"id": "una_1", "title": "News", "source": "Urdu-News", "text": "سونے کی قیمت گر گئی۔"}
    translated = build_translated_record (record, "The price of gold fell.", "ur")
    assert translated ["id"] == "una_1"
    assert translated ["text"] == "The price of gold fell."
    assert translated ["original_text"] == "سونے کی قیمت گر گئی۔"
    assert translated ["lang"] == "en"
    assert "machine-translated from Urdu" in translated ["source"]
