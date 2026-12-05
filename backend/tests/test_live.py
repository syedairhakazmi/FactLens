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
    monkeypatch.setattr ("app.verification.verifier.verify_claim", fake_verify)
    monkeypatch.setattr ("app.verification.wikipedia_verifier.verify_with_wikipedia", lambda *args, **kwargs: (_ for _ in ()).throw (AssertionError ("wikipedia")))
    monkeypatch.setattr (api_main, "analyze_pipeline", lambda request: (_ for _ in ()).throw (AssertionError ("full pipeline")))
    checked = live.check_text ("Paris is the capital of France. I think it is beautiful.")
    assert seen == [("Paris is the capital of France.", 4)]
    assert [item ["status"] for item in checked ["claims"]] == ["Fact", "Opinion"]
    assert checked ["claims"] [0] ["verdict"] == "Supported" and checked ["claims"] [0] ["wikipedia_checked"] is False
    assert checked ["overall"] == "Supported"

def test_an_undecided_corpus_claim_is_settled_with_wikipedia (monkeypatch):
    monkeypatch.setattr (live, "_claim_units", lambda text: [{"text": "Paris is the capital of France.", "status": "Fact", "reason": None}])
    monkeypatch.setattr ("app.retrieval.searcher.retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr ("app.verification.verifier.verify_claim", lambda claim, passage: SimpleNamespace (
        verdict = "Not Enough Evidence", confidence = 40, evidence_text = "none", evidence_source = "empty", reason = "none"))
    def wiki (claim, top_k = 8):
        return SimpleNamespace (verdict = "Supported", confidence = 88, evidence_text = "Paris is the capital of France.", evidence_source = "Wikipedia", reason = "wiki"), None
    monkeypatch.setattr ("app.verification.wikipedia_verifier.verify_with_wikipedia", wiki)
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
    def fake_check (text):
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

def _fake_file_pipeline (monkeypatch, segments, checked = None):
    monkeypatch.setattr (live, "media_info", lambda path: {"duration": 10.0})
    monkeypatch.setenv ("FACTLENS_LIVE_CHECK_WORKERS", "1")
    monkeypatch.setattr (live, "load_model", lambda: "fake model on the CPU")
    monkeypatch.setattr (live, "release_model", lambda: None)
    monkeypatch.setattr (live, "audio_samples", lambda path, should_stop = None: np.zeros (10 * SR, dtype = np.float32))
    monkeypatch.setattr (live, "transcribe_all", lambda audio, language = "auto": {"language": "en", "model": "fake", "segments": segments})
    calls = []
    def fake_check (text):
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

def test_file_mode_transcribes_the_whole_video_before_checking (monkeypatch):
    segments = _segments ((0.0, 2.0, "Water boils at 100 degrees Celsius."), (3.0, 5.0, "The capital of France is Paris."))
    calls = _fake_file_pipeline (monkeypatch, segments)
    session = live.LiveSession ("f1", "x.mp4", mode = "file")
    session.run ()
    kinds = [e ["type"] for e in session.events]
    assert "hearing" not in kinds                              # no live pause-by-pause rows in file mode
    transcripts = [e for e in session.events if e ["type"] == "transcript"]
    assert [e ["text"] for e in transcripts] == [item ["text"] for item in segments]
    # every sentence is transcribed before the first check starts: the page gets the finished text at once
    first_claim = kinds.index ("claim")
    last_transcript = max (n for n, kind in enumerate (kinds) if kind == "transcript")
    assert last_transcript < first_claim and kinds.count ("transcript") == 2
    assert calls == [item ["text"] for item in segments] and session.info () ["mode"] == "file"
    progress = [e for e in session.events if e ["type"] == "progress"]
    assert [e ["total"] for e in progress] == [2, 2] and session.events [-1] ["type"] == "done"
    assert session.events [-1] ["utterances"] == 2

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

def test_auto_leaves_the_gpu_for_fact_checking (fake_whisper, monkeypatch):
    monkeypatch.setattr (asr, "_cuda_available", lambda: True)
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
    def slow (text):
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
    def sometimes (text):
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
    def checker (text):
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
