import json
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.api.main as api_main
import app.live.asr as asr
import app.live.router as live_router
import app.live.segmenter as segmenter
import app.live.session as live
from app import llm_profile

@pytest.fixture (autouse = True)
def no_real_line_translation (monkeypatch):
    # the session translates each Urdu line before assembling sentences; tests never reach a real translator. an Urdu line comes
    # back as itself, which the session treats as a finished sentence, so each test line is still checked on its own
    monkeypatch.setattr (live, "translate_line", lambda text: (text, None))

@pytest.fixture (autouse = True)
def no_real_evidence_models (monkeypatch):
    # the relevance / refutation checks load ranking models and the topic Wikipedia lookup goes online: tests that need them
    # replace these stand-ins with their own
    monkeypatch.setattr (api_main, "_urdu_relevance_gate", lambda result, *args, **kwargs: result)
    monkeypatch.setattr (api_main, "_urdu_refutation_gate", lambda result, *args, **kwargs: result)
    monkeypatch.setattr ("app.live.topic_wiki.verify", lambda claim, topic = "", **kwargs: (None, None))
    # the per-line claim model is a hosted call: tests use the rule-based splitter unless they replace this
    monkeypatch.setattr ("app.live.line_claims.standalone_claims", lambda text, context = "": None)

SR = 16000

# ------------------------------------------------------------------------------------------------ segmenter

def _stamps (monkeypatch, ranges):
    monkeypatch.setattr (segmenter, "_speech_timestamps", lambda audio: [{"start": int (a * SR), "end": int (b * SR)} for a, b in ranges])

def test_utterances_carry_their_times_and_audio (monkeypatch):
    _stamps (monkeypatch, [(0.0, 2.0), (3.0, 6.0)])
    audio = np.arange (8 * SR, dtype = np.float32)
    found = segmenter.split_speech (audio)
    assert [(u ["start"], u ["end"]) for u in found] == [(0.0, 2.0), (3.0, 6.0)]
    assert len (found [1] ["audio"]) == 3 * SR and found [1] ["audio"] [0] == 3 * SR

def test_a_clipped_word_is_joined_to_the_next_utterance (monkeypatch):
    _stamps (monkeypatch, [(0.0, 0.5), (1.0, 4.0), (9.0, 12.0)])
    found = segmenter.split_speech (np.zeros (13 * SR, dtype = np.float32))
    assert [(u ["start"], u ["end"]) for u in found] == [(0.0, 4.0), (9.0, 12.0)]

def test_short_utterances_far_apart_stay_separate ():
    items = [{"start": 0.0, "end": 0.4}, {"start": 5.0, "end": 8.0}]
    assert segmenter.merge_short (items) == items

def test_merging_never_exceeds_the_maximum_length ():
    items = [{"start": 0.0, "end": 0.9}, {"start": 1.0, "end": 30.0}]
    assert segmenter.merge_short (items, max_length = 25.0) == items

def _tone (seconds, amplitude = 0.3):
    t = np.arange (int (seconds * SR), dtype = np.float32) / SR
    return (amplitude * np.sin (2 * np.pi * 220 * t)).astype (np.float32)

def _silence (seconds):
    return np.zeros (int (seconds * SR), dtype = np.float32)

def _spoken_audio ():
    return np.concatenate ([_silence (0.5), _tone (1.0), _silence (0.8), _tone (0.7), _silence (0.3)])

def test_the_streaming_segmenter_returns_utterances_as_they_complete ():
    audio = _spoken_audio ()
    cutter = segmenter.StreamingSegmenter ()
    found, step = [], int (0.1 * SR)
    for start in range (0, len (audio), step):
        found += cutter.feed (audio [start:start + step])
    found += cutter.flush ()
    assert len (found) == 2
    assert found [0] ["start"] == pytest.approx (0.3, abs = 0.08) and found [0] ["end"] == pytest.approx (1.7, abs = 0.08)
    assert found [1] ["start"] == pytest.approx (2.1, abs = 0.08) and found [1] ["end"] == pytest.approx (3.2, abs = 0.08)
    assert len (found [0] ["audio"]) == pytest.approx ((found [0] ["end"] - found [0] ["start"]) * SR, abs = 2)

def test_the_streaming_segmenter_does_not_depend_on_the_chunk_size ():
    audio = _spoken_audio ()
    whole = segmenter.StreamingSegmenter ()
    first = whole.feed (audio) + whole.flush ()
    pieces, step = [], int (0.037 * SR)
    streamed = segmenter.StreamingSegmenter ()
    for start in range (0, len (audio), step):
        pieces += streamed.feed (audio [start:start + step])
    pieces += streamed.flush ()
    assert [(u ["start"], u ["end"]) for u in first] == [(u ["start"], u ["end"]) for u in pieces]

def test_a_short_blip_is_not_an_utterance ():
    cutter = segmenter.StreamingSegmenter ()
    found = cutter.feed (np.concatenate ([_silence (0.5), _tone (0.1), _silence (1.0)])) + cutter.flush ()
    assert found == []

def test_a_long_stretch_is_cut_at_the_maximum_length ():
    cutter = segmenter.StreamingSegmenter (max_utterance_s = 1.0)
    found = cutter.feed (_tone (3.0)) + cutter.flush ()
    assert len (found) >= 3 and all (u ["end"] - u ["start"] <= 1.05 for u in found)
    # the pieces are contiguous: no audio is lost between two cuts
    assert all (a ["end"] == b ["start"] for a, b in zip (found, found [1:]))

# ------------------------------------------------------------------------------------------------ speech service

class _Segment:
    def __init__ (self, text, logprob):
        self.text, self.avg_logprob = text, logprob

class _FakeModel:
    calls = []
    missing = set ()
    gpu_fails_to_load = False
    gpu_fails_to_run = False
    def __init__ (self, name, **kwargs):
        _FakeModel.calls.append ((name, kwargs))
        if name in _FakeModel.missing:
            raise OSError ("not cached")
        if kwargs.get ("device") == "cuda" and _FakeModel.gpu_fails_to_load:
            raise RuntimeError ("CUDA failed with error out of memory")
        self.name, self.device = name, kwargs.get ("device")
    def transcribe (self, audio, **kwargs):
        if self.device == "cuda" and _FakeModel.gpu_fails_to_run:
            raise RuntimeError ("CUDA failed with error out of memory")
        return [_Segment (" پیرس فرانس کا دارالحکومت ہے ", -0.1), _Segment ("", -2.0)], SimpleNamespace (language = kwargs.get ("language") or "ur")

@pytest.fixture
def fake_whisper (monkeypatch):
    import sys
    import types
    stand_in = types.ModuleType ("faster_whisper")            # works whether or not faster-whisper is installed in this environment
    stand_in.WhisperModel = _FakeModel
    monkeypatch.setitem (sys.modules, "faster_whisper", stand_in)
    _FakeModel.calls, _FakeModel.missing = [], set ()
    _FakeModel.gpu_fails_to_load = _FakeModel.gpu_fails_to_run = False
    monkeypatch.setattr (asr, "_MODEL", None)
    monkeypatch.setattr (asr, "_DEVICE", "cpu")
    monkeypatch.setattr (asr, "_FORCE_CPU", False)
    monkeypatch.setattr (asr, "_cuda_available", lambda: False)
    monkeypatch.delenv ("FACTLENS_LIVE_ASR_MODEL", raising = False)
    monkeypatch.delenv ("FACTLENS_LIVE_ASR_DEVICE", raising = False)
    return _FakeModel

def test_the_best_cached_model_is_used_and_nothing_is_downloaded (fake_whisper):
    model, name = asr.get_model ()
    assert name == "large-v3-turbo"
    assert fake_whisper.calls [0] [1] ["local_files_only"] is True and fake_whisper.calls [0] [1] ["device"] == "cpu"

def test_it_falls_back_to_a_smaller_cached_model (fake_whisper):
    fake_whisper.missing = {"large-v3-turbo"}
    assert asr.get_model () [1] == "small"

def test_no_cached_model_is_a_clear_error (fake_whisper):
    fake_whisper.missing = {"large-v3-turbo", "small", "base"}
    with pytest.raises (RuntimeError, match = "no speech model"):
        asr.get_model ()

def test_a_chosen_model_is_tried_first (fake_whisper, monkeypatch):
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_MODEL", "small")
    assert asr.model_names () [0] == "small" and asr.get_model () [1] == "small"

def test_transcribe_returns_text_and_confidence (fake_whisper):
    result = asr.transcribe (np.zeros (SR, dtype = np.float32), language = "ur")
    assert result ["text"] == "پیرس فرانس کا دارالحکومت ہے" and result ["model"] == "large-v3-turbo"
    assert result ["confidence"] == pytest.approx (0.9, abs = 0.01) and result ["uncertain"] is False
    assert result ["language"] == "ur"

def test_language_normalizes_and_auto_detects (fake_whisper):
    assert asr.normalize_language ("English") == "en"
    assert asr.normalize_language ("urd") == "ur"
    assert asr.normalize_language ("auto") == "auto"
    auto = asr.transcribe (np.zeros (SR, dtype = np.float32), language = "auto")
    assert auto ["language"] == "ur"          # fake whisper reports ur when language is left to detect
    english = asr.transcribe (np.zeros (SR, dtype = np.float32), language = "en")
    assert english ["language"] == "en"

def test_low_confidence_marks_a_transcript_uncertain (fake_whisper, monkeypatch):
    monkeypatch.setattr (_FakeModel, "transcribe", lambda self, audio, **kw: ([_Segment ("کتب شمالی", -1.2)], SimpleNamespace ()))
    assert asr.transcribe (np.zeros (SR, dtype = np.float32)) ["uncertain"] is True

# ------------------------------------------------------------------------------------------------ the checker runs in the live profile

def test_check_text_uses_one_corpus_lookup_not_the_full_pipeline (monkeypatch):
    seen = []
    class Passage:
        text = "Paris is the capital of France."
        combined_score = 0.8
        embedding_score = 0.7
        bm25_score = 0.4
        source = "FEVER"
    def fake_retrieve (query, top_k = 2, **kwargs):
        seen.append ((query, top_k))
        return [Passage ()]
    def fake_verify (claim_text, passage):
        return SimpleNamespace (verdict = "Supported", confidence = 90, evidence_text = passage.text, evidence_source = "FEVER", reason = "ok")
    monkeypatch.setattr (live, "_claim_units", lambda text: [
        {"text": "Paris is the capital of France.", "status": "Fact", "reason": None},
        {"text": "I think it is beautiful.", "status": "Opinion", "reason": "Opinion: not checked"},
    ])
    monkeypatch.setattr ("app.retrieval.searcher.retrieve", fake_retrieve)
    monkeypatch.setattr ("app.retrieval.searcher.retrieve_translated", lambda *args, **kwargs: (_ for _ in ()).throw (AssertionError ("urdu corpus")))
    monkeypatch.setattr ("app.verification.verifier.verify_claim", fake_verify)
    monkeypatch.setattr ("app.verification.wikipedia_verifier.verify_with_wikipedia", lambda *args, **kwargs: (_ for _ in ()).throw (AssertionError ("wikipedia")))
    monkeypatch.setattr (api_main, "analyze_pipeline", lambda request: (_ for _ in ()).throw (AssertionError ("full pipeline")))
    checked = live.check_text ("Paris is the capital of France. I think it is beautiful.")
    assert seen == [("Paris is the capital of France.", 1)]
    assert [item ["status"] for item in checked ["claims"]] == ["Fact", "Opinion"]
    assert checked ["claims"] [0] ["verdict"] == "Supported" and checked ["claims"] [0] ["wikipedia_checked"] is False
    assert checked ["overall"] == "Supported"

def test_an_undecided_corpus_claim_is_settled_with_wikipedia (monkeypatch):
    monkeypatch.setattr (live, "_claim_units", lambda text: [{"text": "Paris is the capital of France.", "status": "Fact", "reason": None}])
    monkeypatch.setattr ("app.retrieval.searcher.retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr ("app.retrieval.searcher.retrieve_translated", lambda *args, **kwargs: [])
    monkeypatch.setattr ("app.verification.verifier.verify_claim", lambda claim, passage: SimpleNamespace (
        verdict = "Not Enough Evidence", confidence = 40, evidence_text = "none", evidence_source = "empty", reason = "none"))
    def wiki (claim, topic = "", **kwargs):
        return SimpleNamespace (verdict = "Supported", confidence = 88, evidence_text = "Paris is the capital of France.", evidence_source = "Wikipedia", reason = "wiki"), None
    monkeypatch.setattr ("app.live.topic_wiki.verify", wiki)
    checked = live.check_text ("Paris is the capital of France.")
    assert checked ["claims"] [0] ["verdict"] == "Supported" and checked ["claims"] [0] ["wikipedia_checked"] is True
    assert checked ["claims"] [0] ["source"] == "Wikipedia"

def test_the_full_pipeline_still_runs_when_asked (monkeypatch):
    seen = []
    claim = SimpleNamespace (status = "Fact", resolved_text = None, text = "Paris is the capital of France.", text_ur = None,
                             verdict = "Supported", verdict_ur = None, confidence = 91, evidence = "Paris is the capital.", evidence_ur = None,
                             source = "FEVER", reason = "ok", wikipedia_checked = False)
    def fake_analyze (request):
        seen.append ((request.text, llm_profile.current ()))
        return SimpleNamespace (original_text_en = "Paris is the capital of France.", language = "en",
                                fact_check = SimpleNamespace (overall_verdict = "Supported", sub_claims = [claim]))
    monkeypatch.setenv ("FACTLENS_LIVE_FULL_PIPELINE", "1")
    monkeypatch.setattr (api_main, "analyze_pipeline", fake_analyze)
    checked = live.check_text ("Paris is the capital of France.")
    assert seen == [("Paris is the capital of France.", "live")] and checked ["claims"] [0] ["verdict"] == "Supported"

# ------------------------------------------------------------------------------------------------ the session

def _fake_pipeline (monkeypatch, texts, checked = None, ranges = None):
    ranges = ranges or [(0.0, 2.0), (3.0, 5.0), (6.0, 8.0)]
    monkeypatch.setattr (live, "media_info", lambda path: {"duration": 10.0})
    monkeypatch.setenv ("FACTLENS_LIVE_CHECK_WORKERS", "1")
    monkeypatch.setattr (live, "load_model", lambda: "fake model on the CPU")
    monkeypatch.setattr (live, "release_model", lambda: None)
    def utterances (path, should_stop = None):
        for a, b in ranges:
            if should_stop is not None and should_stop ():
                return
            yield {"start": a, "end": b, "audio": np.zeros (int ((b - a) * SR), dtype = np.float32)}
    monkeypatch.setattr (live, "audio_utterances", utterances)
    spoken = iter (texts)
    monkeypatch.setattr (live, "transcribe", lambda audio, language = "auto": {"text": next (spoken), "confidence": 0.9, "uncertain": False, "model": "fake", "language": "ur" if language in ("ur", "auto") else language})
    calls = []
    def fake_check (text, **kwargs):
        calls.append (text)
        if checked:
            return checked (text)
        return {"translation": "English of " + text, "language": "ur", "overall": "Supported",
                "claims": [{"status": "Fact", "claim": "Claim of " + text, "claim_ur": text, "verdict": "Supported", "verdict_ur": None, "confidence": 90,
                            "evidence": "evidence", "evidence_ur": None, "source": "FEVER", "reason": "ok", "wikipedia_checked": False}]}
    monkeypatch.setattr (live, "check_text", fake_check)
    return calls

def _run (monkeypatch_session):
    monkeypatch_session.run ()
    return [event ["type"] for event in monkeypatch_session.events]

def _fake_file_pipeline (monkeypatch, segments, checked = None, between = None):
    monkeypatch.setattr (live, "media_info", lambda path: {"duration": 10.0})
    monkeypatch.setenv ("FACTLENS_LIVE_CHECK_WORKERS", "1")
    monkeypatch.setattr (live, "load_model", lambda: "fake model on the CPU")
    monkeypatch.setattr (live, "release_model", lambda: None)
    monkeypatch.setattr (live, "audio_samples", lambda path, should_stop = None: np.zeros (10 * SR, dtype = np.float32))
    def fake_transcribe (audio, language = "auto", on_segment = None, on_language = None):
        # like Whisper: the language first, then each segment as it is decoded
        if on_language:
            on_language ("en")
        for number, segment in enumerate (segments):
            if number and between:
                between ()
            if on_segment:
                on_segment (segment)
        return {"language": "en", "model": "fake", "segments": segments}
    monkeypatch.setattr (live, "transcribe_all", fake_transcribe)
    calls = []
    def fake_check (text, **kwargs):
        calls.append (text)
        if checked:
            return checked (text)
        return {"translation": "English of " + text, "language": "en", "overall": "Supported",
                "claims": [{"status": "Fact", "claim": text, "verdict": "Supported", "confidence": 90,
                            "evidence": "evidence", "source": "Wikipedia", "reason": "ok", "wikipedia_checked": True}]}
    monkeypatch.setattr (live, "check_text", fake_check)
    return calls

def _segments (*items):
    return [{"start": start, "end": end, "text": text, "confidence": 0.9, "uncertain": False} for start, end, text in items]

def test_file_mode_shows_and_checks_each_line_while_the_rest_is_transcribed (monkeypatch):
    segments = _segments ((0.0, 2.0, "Water boils at 100 degrees Celsius."), (3.0, 5.0, "The capital of France is Paris."))
    holder = {}
    def wait_for_first_claim ():
        # the second segment is only decoded once the first line has been checked: the check must not wait for the whole video
        deadline = time.time () + 5.0
        while time.time () < deadline and not any (e ["type"] == "claim" for e in holder ["session"].events):
            time.sleep (0.01)
    calls = _fake_file_pipeline (monkeypatch, segments, between = wait_for_first_claim)
    session = live.LiveSession ("f1", "x.mp4", mode = "file")
    holder ["session"] = session
    session.run ()
    kinds = [e ["type"] for e in session.events]
    assert "hearing" not in kinds                              # no live pause-by-pause rows in file mode
    transcripts = [e for e in session.events if e ["type"] == "transcript"]
    assert [e ["text"] for e in transcripts] == [item ["text"] for item in segments]
    first_claim = kinds.index ("claim")
    last_transcript = max (n for n, kind in enumerate (kinds) if kind == "transcript")
    assert first_claim < last_transcript                       # the first verdict came before the last line was written
    stages = [e.get ("stage") for e in session.events if e ["type"] == "status"]
    assert stages.index ("first_line") < stages.index ("transcribed")
    assert calls == [item ["text"] for item in segments] and session.info () ["mode"] == "file"
    assert session.events [-1] ["type"] == "done" and session.events [-1] ["utterances"] == 2

def test_segments_repeated_by_a_cpu_retry_are_not_shown_twice (monkeypatch):
    segments = _segments ((0.0, 2.0, "Water boils at 100 degrees Celsius."), (3.0, 5.0, "The capital of France is Paris."))
    calls = _fake_file_pipeline (monkeypatch, segments + segments)
    session = live.LiveSession ("f3", "x.mp4", mode = "file")
    session.run ()
    assert [e ["text"] for e in session.events if e ["type"] == "transcript"] == [item ["text"] for item in segments]

def test_rows_built_one_segment_at_a_time_match_the_whole_list ():
    segments = _segments ((0.0, 5.0, "Antarctica holds about 70% of"), (5.0, 9.0, "the world's fresh water."), (9.0, 12.0, "It is cold."))
    builder = live._RowBuilder ()
    assert builder.add (segments [0]) == []                    # unfinished: waits for the rest of the sentence
    first = builder.add (segments [1])                         # finished: shown at once, not when the next segment comes
    assert [row ["text"] for row in first] == ["Antarctica holds about 70% of the world's fresh water."]
    rest = builder.add (segments [2]) + builder.finish ()
    assert [row ["text"] for row in first + rest] == [row ["text"] for row in live._sentence_rows (segments)]

def test_a_segment_cut_mid_sentence_is_joined_to_the_next (monkeypatch):
    segments = _segments (
        (0.0, 5.0, "Did you know Antarctica is the coldest continent and its ice sheet contains about 70% of"),
        (5.0, 9.0, "the world's fresh water?"),
    )
    calls = _fake_file_pipeline (monkeypatch, segments)
    session = live.LiveSession ("f2", "x.mp4", mode = "file")
    session.run ()
    transcripts = [e for e in session.events if e ["type"] == "transcript"]
    assert len (transcripts) == 1 and transcripts [0] ["t1"] == 9.0
    assert "70% of the world's fresh water?" in transcripts [0] ["text"]
    assert calls == [transcripts [0] ["text"]]

def test_a_session_reports_transcripts_claims_and_the_end (monkeypatch):
    calls = _fake_pipeline (monkeypatch, ["ایک", "دو", "تین"])
    session = live.LiveSession ("s1", "x.mp4")
    session.run ()
    kinds = [event ["type"] for event in session.events]
    assert kinds [0:2] == ["status", "status"] and kinds [-1] == "done" and session.status == "done" and session.finished
    assert kinds.count ("transcript") == 3 and kinds.count ("claim") == 3 and kinds.count ("progress") == 3
    transcripts = [e for e in session.events if e ["type"] == "transcript"]
    assert [e ["text"] for e in transcripts] == ["ایک", "دو", "تین"] and transcripts [1] ["t0"] == 3.0
    # every transcript comes before the claims of the same utterance
    for index in range (3):
        positions = {e ["type"]: n for n, e in enumerate (session.events) if e.get ("index") == index}
        assert positions ["transcript"] < positions ["claim"]
    assert session.events [-1] ["claims"] == 3 and calls == ["ایک", "دو", "تین"]
    assert [e ["id"] for e in session.events] == list (range (len (session.events)))

def test_the_same_sentence_is_checked_once (monkeypatch):
    calls = _fake_pipeline (monkeypatch, ["شہد کبھی خراب نہیں ہوتا۔", "کچھ اور", "شہد کبھی  خراب نہیں ہوتا"])
    session = live.LiveSession ("s2", "x.mp4")
    session.run ()
    claims = [e for e in session.events if e ["type"] == "claim"]
    assert len (calls) == 2 and [c ["repeat"] for c in claims] == [False, False, True]

def test_one_utterance_can_yield_several_claims (monkeypatch):
    def checked (text):
        return {"translation": "t", "language": "ur", "overall": "Mixed",
                "claims": [{"status": "Fact", "claim": "A", "verdict": "Supported"}, {"status": "Fact", "claim": "B", "verdict": "Refuted"}]}
    _fake_pipeline (monkeypatch, ["ایک"], checked, ranges = [(0.0, 2.0)])
    session = live.LiveSession ("s3", "x.mp4")
    session.run ()
    assert [e ["claim"] for e in session.events if e ["type"] == "claim"] == ["A", "B"]

def test_an_empty_transcript_is_reported_but_not_checked (monkeypatch):
    calls = _fake_pipeline (monkeypatch, ["", "دو"], ranges = [(0.0, 2.0), (3.0, 5.0)])
    session = live.LiveSession ("s4", "x.mp4")
    session.run ()
    assert calls == ["دو"] and [e ["type"] for e in session.events].count ("transcript") == 2

def test_a_failed_recognition_or_check_does_not_stop_the_session (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک", "تین"], ranges = [(0.0, 2.0), (3.0, 5.0), (6.0, 8.0)])
    texts = iter (["ایک", None, "تین"])
    def flaky (audio, language = "auto"):
        text = next (texts)
        if text is None:
            raise RuntimeError ("decoder hiccup")
        return {"text": text, "confidence": 0.9, "uncertain": False, "model": "fake", "language": "ur"}
    monkeypatch.setattr (live, "transcribe", flaky)
    session = live.LiveSession ("s5", "x.mp4")
    session.run ()
    errors = [e for e in session.events if e ["type"] == "error"]
    assert len (errors) == 1 and errors [0] ["fatal"] is False and errors [0] ["index"] == 1
    assert session.events [-1] ["type"] == "done" and [e ["type"] for e in session.events].count ("transcript") == 2

def test_a_failing_checker_is_reported_per_utterance (monkeypatch):
    def broken (text):
        raise ValueError ("pipeline problem")
    _fake_pipeline (monkeypatch, ["ایک"], broken, ranges = [(0.0, 2.0)])
    session = live.LiveSession ("s6", "x.mp4")
    session.run ()
    kinds = [e ["type"] for e in session.events]
    assert "error" in kinds and kinds [-1] == "done"

def test_unreadable_media_is_a_fatal_error (monkeypatch):
    def broken (path):
        raise RuntimeError ("no audio stream")
    monkeypatch.setattr (live, "media_info", broken)
    session = live.LiveSession ("s7", "x.mp4")
    session.run ()
    assert session.status == "error" and session.finished and session.events [-1] ["fatal"] is True

def test_cancel_stops_between_utterances (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک", "دو", "تین"])
    session = live.LiveSession ("s8", "x.mp4")
    original = live.transcribe
    def cancelling (audio, language = "auto"):
        session.cancel ()
        return original (audio, language = language)
    monkeypatch.setattr (live, "transcribe", cancelling)
    session.run ()
    assert session.status == "cancelled" and [e ["type"] for e in session.events].count ("transcript") == 1 and session.events [-1] ["stage"] == "cancelled"

def test_readers_can_resume_from_any_event (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک"], ranges = [(0.0, 2.0)])
    session = live.LiveSession ("s9", "x.mp4")
    session.run ()
    rest, finished = session.wait_events (3, timeout = 0.1)
    assert finished and [e ["id"] for e in rest] == list (range (3, len (session.events)))

def test_only_one_session_runs_at_a_time (monkeypatch):
    monkeypatch.setattr (live, "SESSIONS", {})
    first = live.create_session ("a.mp4")
    with pytest.raises (live.Busy):
        live.create_session ("b.mp4")
    first.finished = True
    assert live.create_session ("b.mp4").name == "b.mp4"

def test_stopping_a_session_frees_the_slot_immediately (monkeypatch):
    monkeypatch.setattr (live, "SESSIONS", {})
    first = live.create_session ("a.mp4")
    first.cancel ()
    assert first.running is False
    assert live.create_session ("b.mp4").name == "b.mp4"

def test_finished_sessions_are_not_kept_forever (monkeypatch):
    monkeypatch.setattr (live, "SESSIONS", {})
    for number in range (live.MAX_KEPT_SESSIONS + 3):
        live.create_session ("f" + str (number) + ".mp4").finished = True
    assert len (live.SESSIONS) <= live.MAX_KEPT_SESSIONS

# ------------------------------------------------------------------------------------------------ the API

client = TestClient (api_main.app)

@pytest.fixture
def api (monkeypatch, tmp_path):
    monkeypatch.setattr (live, "SESSIONS", {})
    monkeypatch.setattr (live_router, "UPLOAD_DIR", str (tmp_path / "uploads"))
    monkeypatch.setenv ("FACTLENS_LIVE_MEDIA_DIR", str (tmp_path / "media"))
    (tmp_path / "media").mkdir ()
    _fake_pipeline (monkeypatch, ["ایک", "دو", "تین"])
    return tmp_path

def _events (session_id):
    found = []
    with client.stream ("GET", "/api/live/sessions/" + session_id + "/events") as response:
        assert response.headers ["content-type"].startswith ("text/event-stream")
        kind = None
        for line in response.iter_lines ():
            if line.startswith ("event: "):
                kind = line [7:]
            elif line.startswith ("data: "):
                found.append ((kind, json.loads (line [6:])))
    return found

def test_upload_then_stream_the_events (api):
    response = client.post ("/api/live/sessions?filename=talk.mp4", content = b"not really a video")
    assert response.status_code == 200 and response.json () ["name"] == "talk.mp4"
    found = _events (response.json () ["session_id"])
    kinds = [kind for kind, _event in found]
    assert kinds [-1] == "done" and kinds.count ("transcript") == 3 and kinds.count ("claim") == 3
    assert [event ["id"] for _kind, event in found] == list (range (len (found)))

def test_the_stream_can_start_from_a_later_event (api):
    session_id = client.post ("/api/live/sessions?filename=talk.mp4", content = b"x").json () ["session_id"]
    everything = _events (session_id)
    with client.stream ("GET", "/api/live/sessions/" + session_id + "/events?after=4") as response:
        ids = [json.loads (line [6:]) ["id"] for line in response.iter_lines () if line.startswith ("data: ")]
    assert ids == [event ["id"] for _kind, event in everything] [4:]

def test_upload_rejects_non_media_and_empty_bodies (api):
    assert client.post ("/api/live/sessions?filename=notes.txt", content = b"x").status_code == 400
    assert client.post ("/api/live/sessions?filename=.env", content = b"x").status_code == 400
    assert client.post ("/api/live/sessions?filename=a.mp4", content = b"").status_code == 400

def test_upload_size_limit (api, monkeypatch):
    monkeypatch.setenv ("FACTLENS_LIVE_MAX_UPLOAD_MB", "0.000001")
    assert client.post ("/api/live/sessions?filename=a.mp4", content = b"x" * 100).status_code == 413

def test_a_second_session_is_refused_while_one_runs (api, monkeypatch):
    gate = threading.Event ()
    monkeypatch.setattr (live, "media_info", lambda path: (gate.wait (5), {"duration": 1.0}) [1])
    first = client.post ("/api/live/sessions?filename=a.mp4", content = b"x")
    assert first.status_code == 200
    assert client.post ("/api/live/sessions?filename=b.mp4", content = b"x").status_code == 409
    gate.set ()
    _events (first.json () ["session_id"])

def test_stopping_a_session_lets_another_start (api, monkeypatch):
    gate = threading.Event ()
    monkeypatch.setattr (live, "media_info", lambda path: (gate.wait (5), {"duration": 1.0}) [1])
    first = client.post ("/api/live/sessions?filename=a.mp4", content = b"x")
    assert first.status_code == 200
    assert client.delete ("/api/live/sessions/" + first.json () ["session_id"]).status_code == 200
    second = client.post ("/api/live/sessions?filename=b.mp4", content = b"x")
    assert second.status_code == 200
    gate.set ()

def test_local_files_must_be_media_inside_the_media_folder (api):
    media = api / "media"
    (media / "clip.mp4").write_bytes (b"x")
    (media / ".env").write_text ("GROQ_API_KEY=secret", encoding = "utf-8")
    (api / "outside.mp4").write_bytes (b"x")
    assert client.post ("/api/live/sessions/local", json = {"path": "clip.mp4"}).status_code == 200
    live.SESSIONS.clear ()
    assert client.post ("/api/live/sessions/local", json = {"path": ".env"}).status_code == 400
    assert client.post ("/api/live/sessions/local", json = {"path": "../outside.mp4"}).status_code == 400
    assert client.post ("/api/live/sessions/local", json = {"path": str (api / "outside.mp4")}).status_code == 400
    assert client.post ("/api/live/sessions/local", json = {"path": "missing.mp4"}).status_code == 404

def test_unknown_sessions_are_404 (api):
    assert client.get ("/api/live/sessions/nope").status_code == 404
    assert client.get ("/api/live/sessions/nope/events").status_code == 404
    assert client.delete ("/api/live/sessions/nope").status_code == 404

def test_status_and_stop (api, monkeypatch):
    gate = threading.Event ()
    monkeypatch.setattr (live, "media_info", lambda path: (gate.wait (5), {"duration": 1.0}) [1])
    session_id = client.post ("/api/live/sessions?filename=a.mp4", content = b"x").json () ["session_id"]
    assert client.get ("/api/live/sessions/" + session_id).json () ["finished"] is False
    client.delete ("/api/live/sessions/" + session_id)
    gate.set ()
    _events (session_id)
    assert client.get ("/api/live/sessions/" + session_id).json () ["status"] in ("cancelled", "done")

# ------------------------------------------------------------------------------------------------ the page is told what is happening

def test_progress_messages_come_before_the_results (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک", "دو", "تین"])
    session = live.LiveSession ("p1", "x.mp4")
    session.run ()
    stages = [e ["stage"] for e in session.events if e ["type"] == "status"]
    assert stages [:3] == ["loading", "ready", "loading_model"]
    assert stages.count ("transcribing") == 3 and stages.count ("checking") == 3
    first_transcript = next (n for n, e in enumerate (session.events) if e ["type"] == "transcript")
    assert next (n for n, e in enumerate (session.events) if e.get ("stage") == "transcribing") < first_transcript
    assert any (e.get ("message", "").startswith ("Transcribing sentence 1") for e in session.events)

def test_a_missing_speech_model_is_reported_at_the_start (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک"], ranges = [(0.0, 2.0)])
    def missing ():
        raise RuntimeError ("no speech model is available locally (large-v3-turbo: OSError)")
    monkeypatch.setattr (live, "load_model", missing)
    session = live.LiveSession ("p2", "x.mp4")
    session.run ()
    assert session.status == "error" and session.events [-1] ["fatal"] is True and "no speech model" in session.events [-1] ["message"]
    assert not any (e ["type"] == "transcript" for e in session.events)

# ------------------------------------------------------------------------------------------------ GPU or CPU for the speech model

def test_auto_uses_the_gpu_when_cuda_is_available (fake_whisper, monkeypatch):
    monkeypatch.setattr (asr, "_cuda_available", lambda: True)
    asr.get_model ()
    name, kwargs = fake_whisper.calls [0]
    assert kwargs ["device"] == "cuda" and kwargs ["compute_type"] == "int8_float16" and asr.describe () == "large-v3-turbo on the GPU"

def test_auto_uses_the_cpu_without_cuda (fake_whisper):
    asr.get_model ()
    assert fake_whisper.calls [0] [1] ["device"] == "cpu" and asr.describe () == "large-v3-turbo on the CPU"

def test_the_gpu_is_used_when_asked (fake_whisper, monkeypatch):
    monkeypatch.setattr (asr, "_cuda_available", lambda: True)
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_DEVICE", "gpu")
    asr.get_model ()
    name, kwargs = fake_whisper.calls [0]
    assert kwargs ["device"] == "cuda" and kwargs ["compute_type"] == "int8_float16" and asr.describe () == "large-v3-turbo on the GPU"

def test_the_cpu_can_be_forced (fake_whisper, monkeypatch):
    monkeypatch.setattr (asr, "_cuda_available", lambda: True)
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_DEVICE", "cpu")
    asr.get_model ()
    assert fake_whisper.calls [0] [1] ["device"] == "cpu" and asr.describe () == "large-v3-turbo on the CPU"

def test_a_gpu_that_cannot_load_the_model_falls_back_to_the_cpu (fake_whisper, monkeypatch):
    monkeypatch.setattr (asr, "_cuda_available", lambda: True)
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_DEVICE", "gpu")
    fake_whisper.gpu_fails_to_load = True
    asr.get_model ()
    assert asr.describe () == "large-v3-turbo on the CPU"

def test_a_gpu_error_in_the_middle_of_transcribing_continues_on_the_cpu (fake_whisper, monkeypatch):
    monkeypatch.setattr (asr, "_cuda_available", lambda: True)
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_DEVICE", "gpu")
    fake_whisper.gpu_fails_to_run = True
    result = asr.transcribe (np.zeros (SR, dtype = np.float32))
    assert result ["text"] == "پیرس فرانس کا دارالحکومت ہے" and asr.describe () == "large-v3-turbo on the CPU"
    assert asr._FORCE_CPU is True       # the rest of the session stays on the CPU

def test_a_missing_model_is_not_mistaken_for_a_gpu_error (fake_whisper, monkeypatch):
    monkeypatch.setattr (asr, "_cuda_available", lambda: True)
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_DEVICE", "gpu")
    fake_whisper.missing = {"large-v3-turbo", "small", "base"}
    with pytest.raises (asr.NoModel):
        asr.transcribe (np.zeros (SR, dtype = np.float32))

def test_the_gpu_model_is_freed_after_use_but_a_cpu_model_stays (fake_whisper, monkeypatch):
    monkeypatch.setattr (asr, "_cuda_available", lambda: True)
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_DEVICE", "gpu")
    asr.get_model ()
    assert asr.release_gpu_model () is True and asr.device_in_use () is None
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_DEVICE", "cpu")
    asr.get_model ()
    assert asr.release_gpu_model () is False and asr.device_in_use () == "cpu"

def test_startup_preload_loads_a_cpu_model_only (fake_whisper, monkeypatch):
    monkeypatch.setattr (asr, "_cuda_available", lambda: True)
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_DEVICE", "gpu")
    asr.preload ()
    assert fake_whisper.calls == []                          # a GPU speech model is not kept loaded
    monkeypatch.setenv ("FACTLENS_LIVE_ASR_DEVICE", "cpu")
    asr.preload ()
    assert len (fake_whisper.calls) == 1

def test_the_session_frees_the_speech_model_when_the_audio_is_transcribed (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک"], ranges = [(0.0, 2.0)])
    released = []
    monkeypatch.setattr (live, "release_model", lambda: released.append (1))
    session = live.LiveSession ("g1", "x.mp4")
    session.run ()
    assert released == [1]
    assert any (e.get ("stage") == "model_ready" and "fake model on the CPU" in e ["message"] for e in session.events)

def test_the_speech_model_is_freed_even_when_the_session_fails (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک"], ranges = [(0.0, 2.0)])
    released = []
    monkeypatch.setattr (live, "release_model", lambda: released.append (1))
    monkeypatch.setattr (live, "audio_utterances", lambda path, should_stop = None: (_ for _ in ()).throw (RuntimeError ("vad failed")))
    session = live.LiveSession ("g2", "x.mp4")
    session.run ()
    assert session.status == "error" and released == [1]

# ------------------------------------------------------------------------------------------------ checking several utterances at once

def _slow_checker (monkeypatch, seconds, record = None):
    def slow (text, **kwargs):
        if kwargs.get ("on_english"):
            kwargs ["on_english"] ("English of " + text)       # the real checker reports its translation first, before the slow lookup
        if record is not None:
            record.append (text)
        time.sleep (seconds)
        return {"translation": "t", "language": "ur", "overall": "Supported",
                "claims": [{"status": "Fact", "claim": "Claim of " + text, "verdict": "Supported"}]}
    monkeypatch.setattr (live, "check_text", slow)

def test_several_utterances_are_checked_at_the_same_time (monkeypatch):
    ranges = [(float (n * 2), float (n * 2 + 1.5)) for n in range (6)]
    _fake_pipeline (monkeypatch, ["جملہ " + str (n) for n in range (6)], ranges = ranges)
    monkeypatch.setenv ("FACTLENS_LIVE_CHECK_WORKERS", "3")
    _slow_checker (monkeypatch, 0.3)
    session = live.LiveSession ("c1", "x.mp4")
    started = time.time ()
    session.run ()
    took = time.time () - started
    assert took < 1.2                                       # one at a time it would take 6 x 0.3 = 1.8 s
    claims = [e for e in session.events if e ["type"] == "claim"]
    assert sorted (e ["index"] for e in claims) == list (range (6)) and session.events [-1] ["type"] == "done" and session.events [-1] ["claims"] == 6
    progress = [e ["done"] for e in session.events if e ["type"] == "progress"]
    assert sorted (progress) == list (range (1, 7)) and progress == sorted (progress)    # the count only goes up, even if checks finish out of order

def test_one_checker_still_works_in_order (monkeypatch):
    seen = []
    _fake_pipeline (monkeypatch, ["ایک", "دو", "تین"])
    _slow_checker (monkeypatch, 0.0, seen)
    session = live.LiveSession ("c2", "x.mp4")
    session.run ()
    assert seen == ["ایک", "دو", "تین"]

def test_the_same_sentence_in_two_utterances_checked_at_once_is_checked_once (monkeypatch):
    seen = []
    _fake_pipeline (monkeypatch, ["شہد کبھی خراب نہیں ہوتا", "شہد کبھی خراب نہیں ہوتا", "شہد کبھی خراب نہیں ہوتا"])
    monkeypatch.setenv ("FACTLENS_LIVE_CHECK_WORKERS", "3")
    _slow_checker (monkeypatch, 0.3, seen)
    session = live.LiveSession ("c3", "x.mp4")
    session.run ()
    claims = [e for e in session.events if e ["type"] == "claim"]
    assert len (seen) == 1 and len (claims) == 3 and sorted (c ["repeat"] for c in claims) == [False, True, True]

def test_a_failing_check_does_not_stop_the_others (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک", "دو", "تین"])
    monkeypatch.setenv ("FACTLENS_LIVE_CHECK_WORKERS", "3")
    def sometimes (text, **kwargs):
        if text == "دو":
            raise ValueError ("pipeline problem")
        return {"translation": "t", "language": "ur", "overall": "Supported", "claims": [{"status": "Fact", "claim": text, "verdict": "Supported"}]}
    monkeypatch.setattr (live, "check_text", sometimes)
    session = live.LiveSession ("c4", "x.mp4")
    session.run ()
    assert sorted (e ["claim"] for e in session.events if e ["type"] == "claim") == ["ایک", "تین"]
    assert [e ["index"] for e in session.events if e ["type"] == "error"] == [1] and session.events [-1] ["type"] == "done"

def test_each_progress_event_says_how_long_the_check_took (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک"], ranges = [(0.0, 2.0)])
    _slow_checker (monkeypatch, 0.15)
    session = live.LiveSession ("c5", "x.mp4")
    session.run ()
    assert [e for e in session.events if e ["type"] == "progress"] [0] ["seconds"] >= 0.1

def test_a_check_starts_while_the_next_sentence_is_still_being_transcribed (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک", "دو"], ranges = [(0.0, 1.0), (2.0, 3.0)])
    checking = threading.Event ()
    spoken = {"count": 0}
    def transcriber (audio, language = "auto"):
        spoken ["count"] += 1
        if spoken ["count"] == 2:
            # the first sentence's check must already be running: this is the overlap the streaming session promises
            assert checking.wait (2.0), "no check had started before the second sentence was transcribed"
        return {"text": "جملہ " + str (spoken ["count"]), "confidence": 0.9, "uncertain": False, "model": "fake", "language": "ur"}
    def checker (text, **kwargs):
        checking.set ()
        time.sleep (0.2)
        return {"translation": "t", "language": "ur", "overall": "Supported",
                "claims": [{"status": "Fact", "claim": text, "verdict": "Supported"}]}
    monkeypatch.setattr (live, "transcribe", transcriber)
    monkeypatch.setattr (live, "check_text", checker)
    session = live.LiveSession ("o1", "x.mp4")
    session.run ()
    assert session.status == "done" and [e ["type"] for e in session.events].count ("claim") == 2

# ------------------------------------------------------------------------------------------------ the live profile skips work its page never shows

def test_the_live_profile_skips_display_translation_and_other_readings (monkeypatch):
    assert llm_profile.wants_urdu_display () and llm_profile.tries_other_readings ()
    with llm_profile.use_profile ("live"):
        assert not llm_profile.wants_urdu_display () and not llm_profile.tries_other_readings ()
        monkeypatch.setenv ("FACTLENS_LIVE_URDU_DISPLAY", "1")
        monkeypatch.setenv ("FACTLENS_LIVE_OTHER_READINGS", "1")
        assert llm_profile.wants_urdu_display () and llm_profile.tries_other_readings ()

def _urdu_pipeline (monkeypatch, english):
    from app.coreference import resolver
    from app.verification.verifier import VerificationResult
    calls = {"display": 0, "readings": 0}
    monkeypatch.setattr (resolver, "_get_model", lambda: None)
    monkeypatch.setattr (api_main, "translate_ur_to_en", lambda text: english)
    monkeypatch.setattr (api_main, "retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "retrieve_translated", lambda *args, **kwargs: [])
    monkeypatch.setattr (api_main, "verify_with_wikipedia", lambda claim: (None, None))
    monkeypatch.setattr (api_main, "verify_claim", lambda claim, passage: VerificationResult (
        verdict = "Not Enough Evidence", confidence = 50, evidence_text = None, evidence_source = None, reason = "No evidence."))
    def display (text):
        calls ["display"] += 1
        return "اردو"
    def readings (urdu, first):
        calls ["readings"] += 1
        return None
    monkeypatch.setattr (api_main, "translate_en_to_ur", display)
    monkeypatch.setattr (api_main, "_decide_with_other_readings", readings)
    return calls

def test_a_live_request_makes_no_display_translation_calls (monkeypatch):
    calls = _urdu_pipeline (monkeypatch, "Paris is in France and Berlin is in Germany.")
    # one english sentence with two claims and no matching urdu clause: the normal checker must render each claim in urdu for display.
    # the rule-based decomposer is used so the test does not depend on the hosted claim model's output
    monkeypatch.setenv ("FACTLENS_CLAIM_LLM", "0")
    monkeypatch.setattr (api_main, "decompose", lambda text: ["Paris is in France.", "Berlin is in Germany."])
    monkeypatch.setattr (api_main, "urdu_claim_texts", lambda *args, **kwargs: [None, None])
    api_main.analyze_pipeline (api_main.AnalyzeRequest (text = "پیرس فرانس میں ہے اور برلن جرمنی میں ہے۔"))
    assert calls ["display"] > 0                         # the normal checker translates each claim back into Urdu
    calls ["display"] = 0
    with llm_profile.use_profile ("live"):
        api_main.analyze_pipeline (api_main.AnalyzeRequest (text = "پیرس فرانس میں ہے اور برلن جرمنی میں ہے۔"))
    assert calls ["display"] == 0

def test_a_live_request_skips_the_other_readings_retry (monkeypatch):
    calls = _urdu_pipeline (monkeypatch, "Paris is in France.")
    api_main.analyze_pipeline (api_main.AnalyzeRequest (text = "پیرس فرانس میں ہے۔"))
    assert calls ["readings"] == 1                       # the normal checker re-checks an undecided one-claim sentence
    with llm_profile.use_profile ("live"):
        api_main.analyze_pipeline (api_main.AnalyzeRequest (text = "پیرس فرانس میں ہے۔"))
    assert calls ["readings"] == 1                       # unchanged: the live module did not retry

# ------------------------------------------------------------------------------------------------ Wikipedia is not flooded

def test_at_most_six_wikipedia_requests_run_at_the_same_time (monkeypatch):
    import app.retrieval.wikipedia as wikipedia
    monkeypatch.setenv ("FACTLENS_WIKI_CACHE", "0")
    running, peak, lock = [0], [0], threading.Lock ()
    class Client:
        def get (self, url, params, headers):
            with lock:
                running [0] += 1
                peak [0] = max (peak [0], running [0])
            time.sleep (0.05)
            with lock:
                running [0] -= 1
            return SimpleNamespace (raise_for_status = lambda: None, json = lambda: {})
    monkeypatch.setattr (wikipedia, "_client", lambda: Client ())
    monkeypatch.setattr (wikipedia, "_user_agent", lambda: "test")
    threads = [threading.Thread (target = wikipedia._call_api, args = ({"n": n},)) for n in range (24)]
    [t.start () for t in threads]
    [t.join () for t in threads]
    assert 1 < peak [0] <= 6

# ------------------------------------------------------------------------------------------------ repetition loops and noise

class _Recording (_FakeModel):
    # remembers the transcribe () arguments and returns the segments it is given
    seen = []
    segments = None
    def transcribe (self, audio, **kwargs):
        _Recording.seen.append (kwargs)
        found = _Recording.segments if _Recording.segments is not None else [_Segment ("Paris is the capital of France.", -0.1)]
        return found, SimpleNamespace (language = kwargs.get ("language") or "en")

@pytest.fixture
def recording (fake_whisper, monkeypatch):
    import sys
    sys.modules ["faster_whisper"].WhisperModel = _Recording
    _Recording.seen, _Recording.segments = [], None
    return _Recording

def _loop_segment ():
    return _Segment ("اور یہ " * 40, -0.3)

def test_a_repetition_loop_compresses_far_better_than_speech ():
    assert asr.compression_ratio ("اور یہ " * 40) > asr.COMPRESSION_RATIO_THRESHOLD
    assert asr.compression_ratio ("Honey thousands of years old has been found in ancient Egyptian tombs.") < asr.COMPRESSION_RATIO_THRESHOLD

def test_whisper_flags_are_used_when_present ():
    assert asr.is_hallucination (SimpleNamespace (text = "short", compression_ratio = 3.1, no_speech_prob = 0.0, avg_logprob = -0.1))
    assert asr.is_hallucination (SimpleNamespace (text = "music", compression_ratio = 1.0, no_speech_prob = 0.9, avg_logprob = -1.5))
    assert not asr.is_hallucination (SimpleNamespace (text = "quiet but sure", compression_ratio = 1.0, no_speech_prob = 0.9, avg_logprob = -0.2))
    assert not asr.is_hallucination (SimpleNamespace (text = "speech", compression_ratio = 1.2, no_speech_prob = 0.1, avg_logprob = -0.3))

def test_both_passes_retry_with_higher_temperatures (recording):
    asr.transcribe (np.zeros (SR, dtype = np.float32), language = "en")
    asr.transcribe_segments (np.zeros (SR, dtype = np.float32), language = "en")
    for kwargs in recording.seen:
        assert kwargs ["temperature"] == asr.TEMPERATURES and len (asr.TEMPERATURES) > 1
        assert kwargs ["compression_ratio_threshold"] == 2.4 and kwargs ["log_prob_threshold"] == -1.0 and kwargs ["no_speech_threshold"] == 0.6

def test_the_whole_video_pass_does_not_carry_text_forward (recording):
    asr.transcribe_segments (np.zeros (SR, dtype = np.float32), language = "ur")
    assert recording.seen [0] ["condition_on_previous_text"] is False

def test_a_looping_segment_is_dropped_from_an_utterance (recording):
    recording.segments = [_Segment ("Paris is the capital of France.", -0.1), _loop_segment ()]
    heard = asr.transcribe (np.zeros (SR, dtype = np.float32), language = "en")
    assert heard ["text"] == "Paris is the capital of France." and heard ["dropped"] == 1

def test_an_utterance_that_is_only_a_loop_comes_back_empty (recording):
    recording.segments = [_loop_segment ()]
    heard = asr.transcribe (np.zeros (SR, dtype = np.float32), language = "ur")
    assert heard ["text"] == "" and heard ["dropped"] == 1

def test_a_looping_segment_is_dropped_from_the_whole_video (recording):
    good = _Segment ("Paris is the capital of France.", -0.1)
    good.start, good.end = 0.0, 2.0
    loop = _loop_segment ()
    loop.start, loop.end = 2.0, 8.0
    recording.segments = [good, loop]
    heard = asr.transcribe_segments (np.zeros (SR, dtype = np.float32), language = "en")
    assert [item ["text"] for item in heard ["segments"]] == ["Paris is the capital of France."] and heard ["dropped"] == 1

# ------------------------------------------------------------------------------------------------ sentence rows stay short

def test_unpunctuated_urdu_segments_are_not_merged_into_long_rows ():
    rows = live._sentence_rows (_segments (
        (0.0, 5.0, "شہد کبھی خراب نہیں ہوتا"),
        (5.0, 10.0, "قدیم مصری قبروں میں ہزاروں سال پرانا شہد ملا ہے"),
        (10.0, 15.0, "درخت ایک دوسرے سے بات کرتے ہیں"),
        (15.0, 20.0, "قطب شمالی پر وقت کا کوئی تصور نہیں"),
    ))
    assert all (row ["t1"] - row ["t0"] <= live._ROW_MAX_SECONDS for row in rows)
    assert len (rows) >= 2

# ------------------------------------------------------------------------------------------------ Urdu is translated before it is checked

def _checker_spies (monkeypatch, translate = None):
    seen = {"retrieve": [], "verify": [], "translate": [], "units": [], "translated": []}
    def fake_translate (text):
        from app.llm_profile import current
        seen ["translate"].append ((text, current ()))
        return translate (text) if translate else "Honey never spoils."
    class Passage:
        text = "Honey does not spoil."
        source = "FEVER"
    def fake_retrieve (query, top_k = 2, **kwargs):
        seen ["retrieve"].append ((query, top_k))
        return [Passage (), Passage ()]
    def fake_verify (claim, passage):
        seen ["verify"].append (claim)
        return SimpleNamespace (verdict = "Supported", confidence = 90, evidence_text = passage.text, evidence_source = "FEVER", reason = "ok")
    def fake_units (text):
        seen ["units"].append (text)
        return [{"text": text, "status": "Fact", "reason": None}]
    monkeypatch.delenv ("FACTLENS_LIVE_FULL_PIPELINE", raising = False)
    monkeypatch.delenv ("FACTLENS_LIVE_TRANSLATE", raising = False)
    monkeypatch.setattr ("app.translation.translator.translate_ur_to_en", fake_translate)
    monkeypatch.setattr ("app.retrieval.searcher.retrieve", fake_retrieve)
    monkeypatch.setattr ("app.retrieval.searcher.retrieve_translated", lambda query, top_k = 2, **kwargs: seen ["translated"].append ((query, top_k)) or [])
    monkeypatch.setattr ("app.verification.verifier.verify_claim", fake_verify)
    monkeypatch.setattr (live, "_claim_units", fake_units)
    monkeypatch.setenv ("FACTLENS_LIVE_COREF", "0")
    return seen

def test_urdu_is_translated_with_the_live_key_before_it_is_checked (monkeypatch):
    seen = _checker_spies (monkeypatch)
    checked = live.check_text ("شہد کبھی خراب نہیں ہوتا")
    assert seen ["translate"] == [("شہد کبھی خراب نہیں ہوتا", "live")]
    assert seen ["units"] == ["Honey never spoils."] and seen ["verify"] == ["Honey never spoils."]
    assert checked ["translation"] == "Honey never spoils." and checked ["language"] == "ur"
    assert checked ["claims"] [0] ["verdict"] == "Supported"

def test_urdu_that_cannot_be_translated_is_not_judged (monkeypatch):
    seen = _checker_spies (monkeypatch, translate = lambda text: text)        # every engine failed: the Urdu comes back
    checked = live.check_text ("شہد کبھی خراب نہیں ہوتا")
    assert seen ["verify"] == [] and seen ["retrieve"] == []
    assert checked ["claims"] [0] ["status"] == "Untranslated" and checked ["claims"] [0] ["verdict"] is None
    assert checked ["overall"] == "Not Applicable"

def test_the_translation_can_be_switched_off (monkeypatch):
    seen = _checker_spies (monkeypatch)
    monkeypatch.setenv ("FACTLENS_LIVE_TRANSLATE", "0")
    checked = live.check_text ("شہد کبھی خراب نہیں ہوتا")
    assert seen ["translate"] == [] and checked ["claims"] [0] ["status"] == "Untranslated"

def test_english_is_not_translated (monkeypatch):
    seen = _checker_spies (monkeypatch)
    checked = live.check_text ("Honey never spoils.")
    assert seen ["translate"] == [] and checked ["translation"] is None and checked ["language"] == "en"

def test_each_claim_is_judged_against_the_best_passage_only (monkeypatch):
    seen = _checker_spies (monkeypatch)
    live.check_text ("Honey never spoils.")
    assert seen ["retrieve"] == [("Honey never spoils.", 1)] and seen ["verify"] == ["Honey never spoils."]

# ------------------------------------------------------------------------------------------------ coreference over the earlier lines

def _coref_spy (monkeypatch, replacement = None):
    # a stand-in coreference resolver: records what it was given, returns the text with "They" replaced
    seen = []
    def resolve (text):
        seen.append (text)
        resolved = text.replace ("They ", replacement + " ") if replacement else text
        return SimpleNamespace (resolved_text = resolved, clusters = [])
    monkeypatch.setattr ("app.coreference.resolver.resolve", resolve)
    monkeypatch.delenv ("FACTLENS_LIVE_COREF", raising = False)
    return seen

def test_a_line_is_resolved_against_the_lines_spoken_before_it (monkeypatch):
    seen = _coref_spy (monkeypatch, "The North Pole")
    resolved = live._resolve_with_context ("They stay dark for six months.", "The North Pole has no time zone.")
    assert seen == ["The North Pole has no time zone. They stay dark for six months."]
    assert resolved == "The North Pole stay dark for six months."          # only this line's sentence is kept

def test_a_line_without_context_is_resolved_on_its_own (monkeypatch):
    seen = _coref_spy (monkeypatch)
    assert live._resolve_with_context ("Honey never spoils.", "") == "Honey never spoils." and seen == ["Honey never spoils."]

def test_coreference_can_be_switched_off_and_never_breaks_a_check (monkeypatch):
    seen = _coref_spy (monkeypatch)
    monkeypatch.setenv ("FACTLENS_LIVE_COREF", "0")
    assert live._resolve_with_context ("They stay.", "The pole is cold.") == "They stay." and seen == []
    monkeypatch.delenv ("FACTLENS_LIVE_COREF")
    monkeypatch.setattr ("app.coreference.resolver.resolve", lambda text: (_ for _ in ()).throw (RuntimeError ("model")))
    assert live._resolve_with_context ("They stay.", "The pole is cold.") == "They stay."

def test_the_resolved_line_is_what_gets_split_into_claims_and_looked_up (monkeypatch):
    seen = _checker_spies (monkeypatch)
    monkeypatch.delenv ("FACTLENS_LIVE_COREF")
    monkeypatch.setattr (live, "_resolve_with_context", lambda english, context: "RESOLVED " + english + " | " + context)
    live.check_text ("Honey never spoils.", context = "Earlier line.")
    assert seen ["units"] == ["RESOLVED Honey never spoils. | Earlier line."]

# ------------------------------------------------------------------------------------------------ the lookup

def test_a_claim_the_english_corpus_cannot_decide_is_looked_up_in_the_urdu_corpus (monkeypatch):
    seen = _checker_spies (monkeypatch)
    class Passage:
        text = "Honey does not spoil."
        source = "FEVER"
    verdicts = iter (["Not Enough Evidence", "Supported"])
    monkeypatch.setattr ("app.retrieval.searcher.retrieve_translated", lambda query, top_k = 2, **kwargs: seen ["translated"].append ((query, top_k)) or [Passage ()])
    monkeypatch.setattr ("app.verification.verifier.verify_claim", lambda claim, passage: SimpleNamespace (
        verdict = next (verdicts), confidence = 80, evidence_text = "e", evidence_source = "Urdu corpus", reason = "r"))
    checked = live.check_text ("Honey never spoils.")
    assert seen ["translated"] == [("Honey never spoils.", 1)] and checked ["claims"] [0] ["verdict"] == "Supported"

def test_evidence_that_is_not_about_the_claim_cannot_decide_it_in_any_language (monkeypatch):
    # the text checker's relevance check, applied to every claim of a video (English too): an unrelated passage cannot decide it
    _checker_spies (monkeypatch)
    gated = []
    def gate (result, claim, passage_text, urdu):
        gated.append (urdu)
        return SimpleNamespace (**{**vars (result), "verdict": "Not Enough Evidence"})
    monkeypatch.setattr (api_main, "_urdu_relevance_gate", gate)
    english = live.check_text ("Honey never spoils.")
    urdu = live.check_text ("شہد کبھی خراب نہیں ہوتا")
    assert english ["claims"] [0] ["verdict"] == "Not Enough Evidence" and urdu ["claims"] [0] ["verdict"] == "Not Enough Evidence"
    assert gated and all (gated)

# ------------------------------------------------------------------------------------------------ whole sentences, not audio lines

SOLAR = [
    "4.6 billion years ago, there was no sun, no earth, just a cloud, a vast cloud of gas and dust",
    "drifting in the dark, until something shook it, maybe a nearby star exploding. The shockwave",
    "squeezed the cloud and it began to collapse.",
]

def _recording_checker (monkeypatch):
    seen = []
    def checker (text, context = "", urdu = None, **kwargs):
        seen.append ((text, context))
        return {"translation": None, "language": "en", "overall": "Supported",
                "claims": [{"status": "Fact", "claim": text, "verdict": "Supported"}]}
    monkeypatch.setattr (live, "check_text", checker)
    return seen

def test_a_sentence_cut_across_lines_is_checked_once_and_whole (monkeypatch):
    # the case from the screenshots: Whisper's lines start and end inside sentences
    _fake_pipeline (monkeypatch, SOLAR)
    seen = _recording_checker (monkeypatch)
    session = live.LiveSession ("s1", "x.mp4")
    session.run ()
    texts = [text for text, _context in seen]
    assert texts == [
        "4.6 billion years ago, there was no sun, no earth, just a cloud, a vast cloud of gas and dust drifting in the dark, until something shook it, maybe a nearby star exploding.",
        "The shockwave squeezed the cloud and it began to collapse.",
    ]
    # nothing of the first line is checked again with the second
    assert seen [1] [1] == texts [0]
    assembled = {e ["index"]: e for e in session.events if e ["type"] == "assembled"}
    assert assembled [0] ["carried"] is True and assembled [0] ["sentences"] == []
    claims = [(e ["index"], e ["claim"]) for e in session.events if e ["type"] == "claim"]
    assert [index for index, _claim in claims] == [1, 2]              # each sentence shows on the line that finishes it

def test_the_unfinished_sentence_at_the_end_is_still_checked (monkeypatch):
    _fake_pipeline (monkeypatch, ["Water boils at", "100 degrees Celsius at sea level and"], ranges = [(0.0, 2.0), (3.0, 5.0)])
    seen = _recording_checker (monkeypatch)
    session = live.LiveSession ("s2", "x.mp4")
    session.run ()
    assert [text for text, _context in seen] == ["Water boils at 100 degrees Celsius at sea level and"]
    claims = [e for e in session.events if e ["type"] == "claim"]
    assert [e ["index"] for e in claims] == [1] and session.events [-1] ["type"] == "done"

def test_the_coreference_context_is_the_sentences_before (monkeypatch):
    _fake_pipeline (monkeypatch, ["The North Pole has no time zone.", "Its day lasts six months.", "Its night lasts six months too."])
    seen = _recording_checker (monkeypatch)
    live.LiveSession ("s3", "x.mp4").run ()
    assert seen [0] [1] == "" and seen [1] [1] == "The North Pole has no time zone."
    assert seen [2] [1] == "The North Pole has no time zone. Its day lasts six months."

def test_an_untranslatable_line_is_reported_and_does_not_block_the_rest (monkeypatch):
    _fake_pipeline (monkeypatch, ["ایک", "The sun is a star."], ranges = [(0.0, 2.0), (3.0, 5.0)])
    monkeypatch.setattr (live, "translate_line", lambda text: (None, None) if text == "ایک" else (text, None))
    seen = _recording_checker (monkeypatch)
    session = live.LiveSession ("s4", "x.mp4")
    session.run ()
    claims = [(e ["index"], e ["status"]) for e in session.events if e ["type"] == "claim"]
    assert claims == [(0, "Untranslated"), (1, "Fact")] and [text for text, _ in seen] == ["The sun is a star."]

def test_translated_urdu_is_checked_as_urdu_speech (monkeypatch):
    _fake_pipeline (monkeypatch, ["شہد کبھی خراب نہیں ہوتا"], ranges = [(0.0, 2.0)])
    monkeypatch.setattr (live, "translate_line", lambda text: ("Honey never spoils.", "Honey never spoils."))
    urdu_flags = []
    monkeypatch.setattr (live, "check_text", lambda text, context = "", urdu = None, **kwargs: urdu_flags.append ((text, urdu)) or
                         {"translation": None, "language": "ur", "overall": "Supported", "claims": [{"status": "Fact", "claim": text, "verdict": "Supported"}]})
    session = live.LiveSession ("s5", "x.mp4")
    session.run ()
    assert urdu_flags == [("Honey never spoils.", True)]
    claim = [e for e in session.events if e ["type"] == "claim"] [0]
    assert claim ["translation"] == "Honey never spoils." and claim ["text"] == "شہد کبھی خراب نہیں ہوتا"

def test_a_pronoun_replaced_by_a_long_phrase_is_left_alone (monkeypatch):
    monkeypatch.delenv ("FACTLENS_LIVE_COREF", raising = False)
    long_phrase = "a cloud, a vast cloud of gas and dust drifting in the dark"
    monkeypatch.setattr ("app.coreference.resolver.resolve", lambda text: SimpleNamespace (
        resolved_text = text.replace ("it began", long_phrase + " began").replace ("They orbit", "The planets orbit"), clusters = []))
    assert live._resolve_with_context ("The shockwave squeezed it and it began to collapse.", "There was a cloud.") ==         "The shockwave squeezed it and it began to collapse."
    assert live._resolve_with_context ("They orbit the sun.", "The planets formed.") == "The planets orbit the sun."

def test_punctuated_lines_are_joined_over_a_longer_stretch_than_urdu (monkeypatch):
    english = live._sentence_rows (_segments ((0.0, 9.0, "4.6 billion years ago there was just a cloud of gas and dust"),
                                              (9.0, 17.0, "drifting in the dark.")))
    urdu = live._sentence_rows (_segments ((0.0, 9.0, "شہد کبھی خراب نہیں ہوتا"), (9.0, 17.0, "قدیم مصری قبروں میں شہد ملا ہے")))
    assert len (english) == 1 and len (urdu) == 2

# ------------------------------------------------------------------------------------------------ fragments and the video's topic

def test_pieces_of_sentences_are_not_checked ():
    for piece in ("No earth.", "Just a cloud.", "Until something shook a cloud.", "Maybe a nearby star exploding."):
        assert live._is_fragment (piece), piece
    for statement in ("4.6 billion years ago there was no sun.", "It took tens of millions of years.", "Honey never spoils.",
                      "The shockwave squeezed the cloud and it began to collapse."):
        assert not live._is_fragment (statement), statement

def test_a_fragment_claim_is_reported_but_never_looked_up (monkeypatch):
    seen = _checker_spies (monkeypatch)
    checked = live.check_text ("Maybe a nearby star exploding.")
    assert seen ["retrieve"] == [] and checked ["claims"] [0] ["status"] == "Non-Checkable"

def test_the_topic_comes_from_the_file_name_and_the_words_said_most ():
    from app.live import topic_wiki
    said = ["A vast cloud of gas and dust drifted.", "The shockwave squeezed the cloud.", "The sun ignited.", "The sun grew."]
    assert topic_wiki.topic_words ("How the Solar System Was Born.mp4", said) == "Solar System cloud sun"
    assert topic_wiki.topic_words ("Video Project 5.mp4", ["Honey never spoils.", "Honey was found in tombs."]) == "honey"
    assert topic_wiki.topic_words ("final_copy.mp4", ["The sun rose."]) == ""

def test_wikipedia_is_searched_with_the_topic_as_well_as_the_claim (monkeypatch):
    from app.live import topic_wiki
    searched = []
    monkeypatch.setattr (topic_wiki.wikipedia, "fetch_wikipedia_passages", lambda claim: searched.append (("claim", claim)) or
                         [{"id": "a1", "title": "Album", "source": "Wikipedia: Album", "text": "Album: An album."}])
    monkeypatch.setattr (topic_wiki.wikipedia, "search_titles", lambda query, limit = 3: searched.append (("topic", query)) or ["Formation and evolution of the Solar System"])
    monkeypatch.setattr (topic_wiki.wikipedia, "fetch_intros", lambda titles: [(7, titles [0], "The Solar System formed 4.6 billion years ago from a collapsing cloud.")])
    monkeypatch.setattr (topic_wiki, "_TOPIC_RECORDS", {})
    records = topic_wiki.records_for ("It took tens of millions of years.", "Solar System cloud")
    assert ("claim", "It took tens of millions of years.") in searched
    assert [query for kind, query in searched if kind == "topic"] [-1] == "Solar System cloud"
    assert {record ["title"] for record in records} == {"Album", "Formation and evolution of the Solar System"}

def test_no_topic_means_only_the_claims_own_search (monkeypatch):
    from app.live import topic_wiki
    assert topic_wiki._queries ("It took tens of millions of years.", "") == []

def test_the_session_passes_the_topic_of_the_video_so_far (monkeypatch):
    _fake_pipeline (monkeypatch, ["The sun is a star.", "The sun formed from a cloud."], ranges = [(0.0, 2.0), (3.0, 5.0)])
    topics = []
    monkeypatch.setattr (live, "check_text", lambda text, context = "", urdu = None, topic = "": topics.append (topic) or
                         {"translation": None, "language": "en", "overall": "Supported", "claims": [{"status": "Fact", "claim": text, "verdict": "Supported"}]})
    live.LiveSession ("t1", "x.mp4", "How the Solar System Was Born.mp4").run ()
    assert topics [0].startswith ("Solar System") and "sun" in topics [1]

def test_the_topic_can_be_switched_off (monkeypatch):
    monkeypatch.setenv ("FACTLENS_LIVE_TOPIC", "0")
    assert live.LiveSession ("t2", "x.mp4", "How the Solar System Was Born.mp4")._topic (["The sun rose."]) == ""


# ------------------------------------------------------------------------------------------------ one claim-model call per line

def test_line_claims_replace_the_rule_based_split (monkeypatch):
    calls = []
    def fake (text, context = ""):
        calls.append ((text, context))
        return ["The formation of the planets took tens of millions of years."]
    monkeypatch.setattr ("app.live.line_claims.standalone_claims", fake)
    monkeypatch.setattr (live, "_claim_units", lambda text: pytest.fail ("the rule-based splitter is not needed"))
    monkeypatch.setattr (live, "_is_fragment", lambda sentence: False)
    seen = []
    monkeypatch.setattr (live, "_look_up", lambda sentence, *args, **kwargs: (seen.append (sentence), (None, False)) [1])
    result = live.check_text ("It took tens of millions of years.", context = "The planets formed from the leftovers.")
    assert calls == [("It took tens of millions of years.", "The planets formed from the leftovers.")]
    assert seen == ["The formation of the planets took tens of millions of years."]
    assert [claim ["claim"] for claim in result ["claims"]] == seen

def test_line_with_no_claim_is_shown_as_not_checkable (monkeypatch):
    monkeypatch.setattr ("app.live.line_claims.standalone_claims", lambda text, context = "": [])
    monkeypatch.setattr (live, "_look_up", lambda *args, **kwargs: pytest.fail ("nothing to look up"))
    result = live.check_text ("So, let's take a closer look.")
    assert [claim ["status"] for claim in result ["claims"]] == ["Non-Checkable"]

def test_failed_line_claims_fall_back_to_the_splitter (monkeypatch):
    used = []
    monkeypatch.setattr (live, "_claim_units", lambda text: (used.append (text), [{"text": text, "status": "Opinion", "reason": "x"}]) [1])
    live.check_text ("I love this video.")
    assert used == ["I love this video."]

def test_line_claims_prompt_and_switch (monkeypatch):
    from app.live import line_claims
    messages = line_claims.build_messages ("It took centuries.", "The wall is long.")
    assert messages [-1] ["content"] == "Context: The wall is long." + chr (10) + "Current: It took centuries."
    monkeypatch.setenv ("FACTLENS_LIVE_LINE_CLAIMS", "0")
    assert line_claims.is_enabled () is False

def test_the_whole_video_pass_hands_over_each_kept_segment (recording):
    good = _Segment ("Paris is the capital of France.", -0.1)
    good.start, good.end = 0.0, 2.0
    loop = _loop_segment ()
    loop.start, loop.end = 2.0, 8.0
    recording.segments = [good, loop]
    seen, languages = [], []
    asr.transcribe_segments (np.zeros (SR, dtype = np.float32), language = "en", on_segment = seen.append, on_language = languages.append)
    assert [item ["text"] for item in seen] == ["Paris is the capital of France."] and languages == ["en"]
