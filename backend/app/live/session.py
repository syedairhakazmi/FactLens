"""one live fact-checking session: a video file -> text -> claims -> verdicts, reported as a stream of events

two modes, chosen when the session is created:
  stream  the audio is followed as it is decoded, so text and verdicts appear while the video is still being read (the live case)
  file    an uploaded video is read in full first: Whisper transcribes it in one pass, the segments are stitched into sentences,
          all transcripts are sent, then the sentences are checked in parallel. the player shows the file beside the results

flow of the stream mode (speech is segmented, transcribed and checked as three overlapping stages so verdicts keep pace with what is being said):
  1. the audio of the file is decoded incrementally (stream/stream.py) and cut into utterances at the pauses as it arrives (segmenter.py)
     a "hearing" event is sent as soon as a stretch of speech is cut, so the page can mark that moment while ASR still runs
  2. ASR worker: each utterance -> text (asr.py, local, CPU or GPU; language = auto | en | ur). a "transcript" event is sent at once
     decoding keeps going while this worker runs, so the next sentences are already queued
  3. checker threads: the text -> the app's normal pipeline (translation, claims, corpus, Wikipedia), run in the "live" profile
     (app/llm_profile.py): the Groq key GROQ_API_KEY_LIVE and the rule-based claim splitter. one "claim" event per claim
     the checkers start with the first utterance and keep working while the rest is still being transcribed and decoded
  4. "done" when everything has been checked

events (a list that only grows; the page reads it from any position, so a reconnect loses nothing):
  status      {stage, ...}                      what the session is doing
  hearing     {index, t0, t1}                   speech cut; ASR has not finished yet
  transcript  {index, t0, t1, text, confidence, uncertain, model, language}
  claim       {index, t0, t1, text, translation, claim, claim_ur, status, verdict, verdict_ur, confidence, evidence, evidence_ur, source,
               reason, wikipedia_checked, uncertain, repeat}
  progress    {done, total, seconds_processed, duration}
  error       {message, fatal}
  done        {utterances, claims, seconds}

the same sentence said twice is checked once (the second claim event has repeat = true).
"""

import contextlib
import os
import queue
import re
import threading
import time
import uuid

from app.live import asr
from app.llm_profile import use_profile

MAX_KEPT_SESSIONS = 5

def check_workers ():
    # one utterance at a time by default. the evidence model is the slow part and it cannot run beside itself;
    # extra workers only queue up and keep the speech model waiting. FACTLENS_LIVE_CHECK_WORKERS can raise it.
    try:
        return max (1, int (os.environ.get ("FACTLENS_LIVE_CHECK_WORKERS", "1")))
    except ValueError:
        return 1

def asr_workers ():
    # Whisper holds one model lock, so one ASR worker is enough; the win is that decoding never waits on it.
    # FACTLENS_LIVE_ASR_WORKERS is kept for experiments (values > 1 still serialize inside asr.get_model / _LOCK).
    try:
        return max (1, int (os.environ.get ("FACTLENS_LIVE_ASR_WORKERS", "1")))
    except ValueError:
        return 1

def media_info (path):
    # {"duration": seconds or None}. raises when the file cannot be opened or has no audio stream
    from app.live.stream import probe
    return probe (path)

def audio_utterances (path, should_stop = None):
    # utterances as the audio is decoded, not after the whole file: ({"start", "end", "audio"}, ...) in time order.
    # should_stop () is checked once per decoded chunk so a cancel does not wait for the rest of a long file
    from app.live.segmenter import streaming_segmenter
    from app.live.stream import open_audio
    audio = open_audio (path)
    segmenter = streaming_segmenter ()
    try:
        for chunk in audio.chunks ():
            if should_stop is not None and should_stop ():
                break
            for utterance in segmenter.feed (chunk):
                yield utterance
        else:
            for utterance in segmenter.flush ():
                yield utterance
    finally:
        audio.close ()

def audio_samples (path, should_stop = None):
    # the whole decoded audio for the file mode: transcription starts only after the file has been read
    from app.live.stream import read_all
    return read_all (path, should_stop = should_stop)

def load_model ():
    # loads the speech model now, so a missing model is reported at the start and not after the first sentence. returns a description for the page
    asr.get_model ()
    return asr.describe ()

def release_model ():
    # the speech model leaves the GPU as soon as the audio has been transcribed: the checker needs that memory
    asr.release_gpu_model ()

def transcribe (audio, language = "auto"):
    return asr.transcribe (audio, language = language)

def transcribe_all (audio, language = "auto"):
    # the whole file in one pass (file mode): Whisper's segments, not one call per pause-cut utterance
    return asr.transcribe_segments (audio, language = language)

_OPINION_STARTS = ("i think", "i believe", "i feel", "in my opinion", "we believe", "it seems", "i hope")
_MAX_LIVE_CLAIMS = 6

# a segment that does not end in punctuation was cut inside a sentence ("... lightning never strikes" | "the same place twice")
def _ends_sentence (text):
    return (text or "").rstrip ().endswith ((".", "!", "?", "۔"))

def _needs_continuation (text):
    stripped = (text or "").rstrip ()
    return bool (stripped) and not _ends_sentence (stripped)

def _sentence_rows (segments):
    # Whisper's segments are sentence-like but not always sentence-complete; one that stops without punctuation is joined
    # to the next, so a pause inside a sentence ("… about 70% of" / "the world's fresh water?") is never checked as fragments
    rows = []
    for segment in segments or []:
        text = (segment.get ("text") or "").strip ()
        if not text:
            continue
        end = round (float (segment.get ("end", 0.0)), 3)
        if rows and _needs_continuation (rows [-1] ["text"]) and end - rows [-1] ["t0"] <= 30.0:
            rows [-1] ["text"] = rows [-1] ["text"].rstrip () + " " + text
            rows [-1] ["t1"] = max (rows [-1] ["t1"], end)
            rows [-1] ["confidence"] = min (rows [-1] ["confidence"], segment.get ("confidence", rows [-1] ["confidence"]))
            rows [-1] ["uncertain"] = rows [-1] ["confidence"] < asr.UNCERTAIN_BELOW
            continue
        rows.append ({
            "t0": round (float (segment.get ("start", 0.0)), 3),
            "t1": end,
            "text": text,
            "confidence": segment.get ("confidence", 0.0),
            "uncertain": bool (segment.get ("uncertain", False)),
        })
    return rows

def _split_sentences (text):
    # used only when the claim splitter cannot be loaded
    parts = re.split (r"(?<=[.!?])\s+", (text or "").strip ())
    sentences = [part.strip () for part in parts if len (part.strip ()) > 2]
    if not sentences and (text or "").strip ():
        sentences = [text.strip ()]
    return sentences [:_MAX_LIVE_CLAIMS]

def _is_opinion (sentence):
    lowered = sentence.lower ().lstrip ("\"'")
    return lowered.startswith (_OPINION_STARTS)

def _claim_units (text):
    # the same fact / opinion split and claim decomposition as the text checker, capped so one utterance cannot run away.
    # falls back to a punctuation split if those models are unavailable.
    try:
        from app.claims.detector import extract_claims
        from app.decomposition.decomposer import decompose
        units = []
        for item in extract_claims (text):
            if not item.is_checkable:
                units.append ({"text": item.text, "status": item.category or "Opinion", "reason": item.reason})
                continue
            parts = decompose (item.text) or [item.text]
            for part in parts:
                piece = (part or "").strip ()
                if piece:
                    units.append ({"text": piece, "status": "Fact", "reason": None})
        if units:
            return units [:_MAX_LIVE_CLAIMS]
    except Exception:
        pass
    units = []
    for sentence in _split_sentences (text):
        if _is_opinion (sentence):
            units.append ({"text": sentence, "status": "Opinion", "reason": "Opinion: not checked"})
        else:
            units.append ({"text": sentence, "status": "Fact", "reason": None})
    return units

def _blank_claim (sentence, status, reason):
    return {
        "status": status,
        "claim": sentence,
        "claim_ur": None,
        "verdict": None,
        "verdict_ur": None,
        "confidence": None,
        "evidence": None,
        "evidence_ur": None,
        "source": None,
        "reason": reason,
        "wikipedia_checked": False,
    }

def _as_claim (sentence, status, result = None, reason = None, wikipedia = False):
    if result is None:
        return _blank_claim (sentence, status, reason)
    return {
        "status": status,
        "claim": sentence,
        "claim_ur": None,
        "verdict": result.verdict,
        "verdict_ur": None,
        "confidence": result.confidence,
        "evidence": result.evidence_text,
        "evidence_ur": None,
        "source": result.evidence_source,
        "reason": result.reason,
        "wikipedia_checked": wikipedia,
    }

def check_text (text):
    # each factual claim is judged against the top corpus passages, then Wikipedia if those do not decide it.
    # coreference, the urdu round-trip and the extra corpus retries stay off: they were what left a video with no verdict.
    # FACTLENS_LIVE_FULL_PIPELINE=1 restores that full pipeline. FACTLENS_LIVE_WIKIPEDIA=0 skips the Wikipedia step.
    if os.environ.get ("FACTLENS_LIVE_FULL_PIPELINE", "0") == "1":
        return _check_text_full (text)
    from app.retrieval.searcher import retrieve
    from app.verification.verifier import verify_claim
    use_wikipedia = os.environ.get ("FACTLENS_LIVE_WIKIPEDIA", "1") != "0"
    claims = []
    for unit in _claim_units (text):
        sentence = unit ["text"]
        if unit ["status"] != "Fact":
            claims.append (_blank_claim (sentence, unit ["status"], unit.get ("reason") or "Not a factual claim"))
            continue
        result = None
        try:
            passages = retrieve (sentence, top_k = 4) or []
        except Exception:
            passages = []
        for passage in passages [:4]:
            result = verify_claim (sentence, passage)
            if result.verdict in ("Supported", "Refuted"):
                break
        wikipedia = False
        if use_wikipedia and (result is None or result.verdict == "Not Enough Evidence"):
            try:
                from app.verification.wikipedia_verifier import verify_with_wikipedia
                wiki_result, _passage = verify_with_wikipedia (sentence)
            except Exception:
                wiki_result = None
            if wiki_result is not None and wiki_result.verdict in ("Supported", "Refuted"):
                result = wiki_result
                wikipedia = True
        if result is None:
            result = verify_claim (sentence, None)
        claims.append (_as_claim (sentence, "Fact", result, wikipedia = wikipedia))
    verdicts = [item ["verdict"] for item in claims if item.get ("verdict")]
    if "Refuted" in verdicts:
        overall = "Refuted"
    elif "Supported" in verdicts:
        overall = "Supported"
    elif verdicts:
        overall = "Not Enough Evidence"
    else:
        overall = "Not Applicable"
    urdu = bool (re.search (r"[\u0600-\u06FF]", text or ""))
    return {"translation": None, "language": "ur" if urdu else "en", "overall": overall, "claims": claims}

def _check_text_full (text):
    # the full app pipeline, kept behind a flag for when speed does not matter
    from app.api.main import analyze_pipeline, AnalyzeRequest
    with use_profile ("live"):
        result = analyze_pipeline (AnalyzeRequest (text = text))
    claims = []
    for item in result.fact_check.sub_claims:
        claims.append ({
            "status": item.status,
            "claim": item.resolved_text or item.text,
            "claim_ur": item.text_ur,
            "verdict": item.verdict,
            "verdict_ur": item.verdict_ur,
            "confidence": item.confidence,
            "evidence": item.evidence,
            "evidence_ur": item.evidence_ur,
            "source": item.source,
            "reason": item.reason,
            "wikipedia_checked": bool (item.wikipedia_checked),
        })
    return {"translation": result.original_text_en, "language": result.language, "overall": result.fact_check.overall_verdict, "claims": claims}

def _key (text):
    # the same sentence with different spacing or punctuation counts as the same
    return re.sub (r"[\s\W_]+", " ", text, flags = re.UNICODE).strip ().casefold ()

class LiveSession:
    def __init__ (self, session_id, path, name = None, language = "auto", mode = "stream"):
        self.id = session_id
        self.path = path
        self.name = name or path
        self.language = asr.normalize_language (language)
        self.mode = mode if mode in ("file", "stream") else "stream"
        self._locked_language = None if self.language == "auto" else self.language
        self.events = []
        self.status = "created"
        self.finished = False
        self.duration = None
        self._cond = threading.Condition ()
        self._cancel = threading.Event ()
        self._seen = {}
        self._seen_lock = threading.Lock ()
        self._count_lock = threading.Lock ()
        self._done = 0
        self._heard = 0

    # ------------------------------------------------------------------ events
    def emit (self, kind, **payload):
        with self._cond:
            event = {"id": len (self.events), "type": kind, "time": round (time.time (), 3)}
            event.update (payload)
            self.events.append (event)
            self._cond.notify_all ()
        return event

    def wait_events (self, after, timeout = 15.0):
        # (events from position `after` on, finished): waits until there are new events, the session has ended, or `timeout` seconds pass
        deadline = time.time () + timeout
        with self._cond:
            while len (self.events) <= after and not self.finished:
                remaining = deadline - time.time ()
                if remaining <= 0:
                    break
                self._cond.wait (remaining)
            return list (self.events [after:]), self.finished

    def info (self):
        return {"session_id": self.id, "name": self.name, "status": self.status, "finished": self.finished,
                "duration": self.duration, "events": len (self.events), "mode": self.mode,
                "language": self._locked_language or self.language}

    # ------------------------------------------------------------------ control
    @property
    def running (self):
        # a stopped session frees the slot at once. the workers may still be finishing the current sentence,
        # but that must not block choosing another video.
        return not self.finished and not self._cancel.is_set ()

    def start (self):
        threading.Thread (target = self.run, name = "live-" + self.id, daemon = True).start ()

    def cancel (self):
        self._cancel.set ()
        with self._cond:
            self._cond.notify_all ()

    def _finish (self, status):
        with self._cond:
            self.status = status
            self.finished = True
            self._cond.notify_all ()

    # ------------------------------------------------------------------ the work
    def run (self):
        # file mode: the whole video is transcribed before its results are shown (an uploaded file is not live)
        # stream mode: speech is segmented, transcribed and checked while the audio is still being decoded
        if self.mode == "file":
            return self._run_file ()
        return self._run_stream ()

    def _run_file (self):
        started = time.time ()
        check_work = queue.Queue ()
        counters = {"claims": 0}
        checkers = []
        try:
            self.status = "loading"
            self.emit ("status", stage = "loading", message = "Opening the audio of " + self.name)
            info = media_info (self.path)
            self.duration = info.get ("duration")
            self.status = "running"
            lang_label = {"auto": "auto-detect English/Urdu", "en": "English", "ur": "Urdu"}.get (self.language, self.language)
            self.emit ("status", stage = "ready", message = "Processing the whole video in the backend (" + lang_label + ") — results appear together when it is ready",
                       duration = self.duration, language = self.language, mode = "file")
            self.emit ("status", stage = "loading_model", message = "Loading the speech model...")
            described = load_model ()
            self.emit ("status", stage = "model_ready", message = "Speech model: " + str (described or "ready"))
            self.emit ("status", stage = "transcribing", message = "Transcribing the whole video...")
            audio = audio_samples (self.path, should_stop = self._cancel.is_set)
            if self._cancel.is_set ():
                self.emit ("status", stage = "cancelled", message = "Stopped")
                self._finish ("cancelled")
                return
            heard = transcribe_all (audio, language = self._locked_language or self.language)
            del audio
            spoken = heard.get ("language") or self.language
            if self.language == "auto" and spoken in ("en", "ur") and self._locked_language is None:
                self._locked_language = spoken
                self.emit ("status", stage = "language", message = "Detected speech language: " + ("English" if spoken == "en" else "Urdu"), language = spoken)
            rows = _sentence_rows (heard.get ("segments") or [])
            release_model ()
            if self._cancel.is_set ():
                self.emit ("status", stage = "cancelled", message = "Stopped")
                self._finish ("cancelled")
                return
            # the whole transcript is known before any verdict: the page shows the finished text beside the video
            for index, row in enumerate (rows):
                self.emit ("transcript", index = index, t0 = row ["t0"], t1 = row ["t1"], text = row ["text"],
                           confidence = row ["confidence"], uncertain = row ["uncertain"], model = heard.get ("model"), language = spoken)
            if rows:
                self.emit ("status", stage = "checking", message = "Checking " + str (len (rows)) + " sentence(s)...")
                checkers = [threading.Thread (target = self._check_loop, args = (check_work, counters, len (rows)),
                                              name = "live-check-" + self.id + "-" + str (n), daemon = True)
                            for n in range (check_workers ())]
                for checker in checkers:
                    checker.start ()
                for index, row in enumerate (rows):
                    if self._cancel.is_set ():
                        break
                    check_work.put ({"index": index, "t0": row ["t0"], "t1": row ["t1"], "text": row ["text"], "uncertain": row ["uncertain"]})
                for _ in checkers:
                    check_work.put (None)
                for checker in checkers:
                    checker.join ()
            if self._cancel.is_set ():
                self.emit ("status", stage = "cancelled", message = "Stopped")
                self._finish ("cancelled")
            else:
                self.emit ("done", utterances = len (rows), claims = counters ["claims"], seconds = round (time.time () - started, 1))
                self._finish ("done")
        except Exception as exc:
            for _ in checkers:
                check_work.put (None)
            for checker in checkers:
                checker.join (timeout = 1.0)
            try:
                release_model ()
            except Exception:
                pass
            self.emit ("error", message = type (exc).__name__ + ": " + str (exc) [:200], fatal = True)
            self._finish ("error")

    def _run_stream (self):
        started = time.time ()
        # bounded: when transcription is slower than decoding, the decoder waits instead of queueing the whole file's audio
        asr_work = queue.Queue (maxsize = max (2, asr_workers () + 1))
        check_work = queue.Queue ()
        counters = {"claims": 0}
        checkers = []
        listeners = []
        try:
            self.status = "loading"
            self.emit ("status", stage = "loading", message = "Opening the audio of " + self.name)
            info = media_info (self.path)
            self.duration = info.get ("duration")
            self.status = "running"
            lang_label = {"auto": "auto-detect English/Urdu", "en": "English", "ur": "Urdu"}.get (self.language, self.language)
            self.emit ("status", stage = "ready", message = "Streaming speech as it is spoken — claims are checked in parallel (" + lang_label + ")", duration = self.duration, language = self.language)
            self.emit ("status", stage = "loading_model", message = "Loading the speech model...")
            described = load_model ()
            self.emit ("status", stage = "model_ready", message = "Speech model: " + str (described or "ready"))
            # checkers + ASR workers start now: the first sentence is checked while later audio is still being decoded
            checkers = [threading.Thread (target = self._check_loop, args = (check_work, counters, None), name = "live-check-" + self.id + "-" + str (n), daemon = True)
                        for n in range (check_workers ())]
            for checker in checkers:
                checker.start ()
            listeners = [threading.Thread (target = self._asr_loop, args = (asr_work, check_work), name = "live-asr-" + self.id + "-" + str (n), daemon = True)
                         for n in range (asr_workers ())]
            for listener in listeners:
                listener.start ()
            count = 0
            stream = audio_utterances (self.path, should_stop = self._cancel.is_set)
            with contextlib.closing (stream):
                for utterance in stream:
                    if self._cancel.is_set ():
                        break
                    count += 1
                    index = count - 1
                    t0 = round (utterance ["start"], 2)
                    t1 = round (utterance ["end"], 2)
                    # the page learns speech was heard immediately — ASR and checking catch up in parallel
                    self.emit ("hearing", index = index, t0 = t0, t1 = t1)
                    self.emit ("status", stage = "listening", message = "Heard speech at " + _clock (t0) + "–" + _clock (t1) + "; transcribing while the next words arrive…",
                               index = index, t0 = t0, t1 = t1)
                    with self._count_lock:
                        self._heard = count
                    if not self._submit (asr_work, {"index": index, "t0": utterance ["start"], "t1": utterance ["end"], "audio": utterance ["audio"]}):
                        break
            for _ in listeners:
                asr_work.put (None)
            for listener in listeners:
                listener.join ()
            release_model ()
            for _ in checkers:
                check_work.put (None)
            for checker in checkers:
                checker.join ()
            if self._cancel.is_set ():
                self.emit ("status", stage = "cancelled", message = "Stopped")
                self._finish ("cancelled")
            else:
                self.emit ("done", utterances = count, claims = counters ["claims"], seconds = round (time.time () - started, 1))
                self._finish ("done")
        except Exception as exc:
            # ASR + checkers must not keep waiting for work after the producer failed
            for _ in listeners:
                asr_work.put (None)
            for listener in listeners:
                listener.join (timeout = 1.0)
            for _ in checkers:
                check_work.put (None)
            for checker in checkers:
                checker.join (timeout = 1.0)
            try:
                release_model ()
            except Exception:
                pass
            self.emit ("error", message = type (exc).__name__ + ": " + str (exc) [:200], fatal = True)
            self._finish ("error")

    def _submit (self, work, item):
        # (queued): a full queue means transcription is behind, so the decoder waits for a slot; a cancel must not wait for the file
        while not self._cancel.is_set ():
            try:
                work.put (item, timeout = 0.2)
                return True
            except queue.Full:
                continue
        return False

    def _asr_loop (self, asr_work, check_work):
        while True:
            item = asr_work.get ()
            if item is None:
                return
            if self._cancel.is_set ():
                check_work.put ({"skip": True, "index": item ["index"], "t1": item ["t1"]})
                continue
            index = item ["index"]
            language = self._locked_language or self.language
            self.emit ("status", stage = "transcribing", message = "Transcribing sentence " + str (index + 1) + "…")
            try:
                heard = transcribe (item ["audio"], language = language)
            except Exception as exc:
                self.emit ("error", message = "Speech recognition failed for utterance " + str (index + 1) + ": " + type (exc).__name__, fatal = False, index = index)
                check_work.put ({"skip": True, "index": index, "t1": item ["t1"]})
                continue
            text = heard ["text"].strip ()
            spoken = heard.get ("language") or language
            # lock auto-detect after the first clear result so the rest of the video stays consistent and faster
            if self.language == "auto" and spoken in ("en", "ur") and self._locked_language is None:
                self._locked_language = spoken
                self.emit ("status", stage = "language", message = "Detected speech language: " + ("English" if spoken == "en" else "Urdu"), language = spoken)
            self.emit ("transcript", index = index, t0 = round (item ["t0"], 2), t1 = round (item ["t1"], 2), text = text,
                       confidence = heard ["confidence"], uncertain = heard ["uncertain"], model = heard.get ("model"), language = spoken)
            check_work.put ({"index": index, "t0": item ["t0"], "t1": item ["t1"], "text": text, "uncertain": heard ["uncertain"]})

    def _check_loop (self, work, counters, total):
        while True:
            item = work.get ()
            if item is None:
                return
            seconds = 0.0
            if not item.get ("skip") and item ["text"] and not self._cancel.is_set ():
                self.emit ("status", stage = "checking", message = "Checking sentence " + str (item ["index"] + 1) + "…")
                started = time.time ()
                try:
                    self._check_one (item, counters)
                except Exception as exc:
                    self.emit ("error", message = "Checking utterance " + str (item ["index"] + 1) + " failed: " + type (exc).__name__, fatal = False, index = item ["index"])
                seconds = time.time () - started
            with self._count_lock:
                self._done += 1
                done = self._done
            self.emit ("progress", done = done, total = total, seconds_processed = round (item.get ("t1", 0), 2), duration = self.duration, seconds = round (seconds, 1))

    def _checked (self, key, text):
        # (the check of this text, whether it was already known). the same sentence said twice, or in two utterances being checked at the same
        # moment, is checked once: the later one waits for the first
        with self._seen_lock:
            entry = self._seen.get (key)
            owner = entry is None
            if owner:
                entry = {"done": threading.Event (), "result": None, "error": None}
                self._seen [key] = entry
        if owner:
            try:
                entry ["result"] = check_text (text)
            except Exception as exc:
                entry ["error"] = exc
            finally:
                entry ["done"].set ()
        else:
            entry ["done"].wait ()
        if entry ["error"] is not None:
            raise entry ["error"]
        return entry ["result"], not owner

    def _check_one (self, item, counters):
        checked, repeat = self._checked (_key (item ["text"]), item ["text"])
        for claim in checked ["claims"]:
            with self._count_lock:
                counters ["claims"] += 1
            self.emit ("claim", index = item ["index"], t0 = round (item ["t0"], 2), t1 = round (item ["t1"], 2), text = item ["text"],
                       translation = checked.get ("translation"), uncertain = item ["uncertain"], repeat = repeat, **claim)

def _clock (seconds):
    s = max (0, int (seconds or 0))
    return str (s // 60) + ":" + str (s % 60).zfill (2)

# ------------------------------------------------------------------ the sessions of this process (one at a time: the CPU is shared)
SESSIONS = {}
_REGISTRY_LOCK = threading.Lock ()

class Busy (Exception):
    pass

def create_session (path, name = None, language = "auto", mode = "stream"):
    with _REGISTRY_LOCK:
        if any (session.running for session in SESSIONS.values ()):
            raise Busy ("Another live session is still running. Stop it or wait for it to finish.")
        finished = [key for key, session in SESSIONS.items () if session.finished]
        for key in finished [:max (0, len (finished) - MAX_KEPT_SESSIONS + 1)]:
            del SESSIONS [key]
        session = LiveSession (uuid.uuid4 ().hex [:12], path, name, language = language, mode = mode)
        SESSIONS [session.id] = session
        return session

def get_session (session_id):
    return SESSIONS.get (session_id)
