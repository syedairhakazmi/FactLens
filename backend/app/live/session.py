"""one live fact-checking session: a video file -> Urdu text -> claims -> verdicts, reported as a stream of events

flow (two worker threads, so the next sentence is transcribed while the previous one is being checked):
  1. the audio of the file is decoded and cut into utterances at the pauses (segmenter.py)
  2. ASR thread: each utterance -> Urdu text (asr.py, local, CPU). a "transcript" event is sent at once
  3. checker thread: the text -> the app's normal pipeline (translation, claims, corpus, Wikipedia), run in the "live" profile
     (app/llm_profile.py): the Groq key GROQ_API_KEY_LIVE and the rule-based claim splitter. one "claim" event per claim
  4. "done" when everything has been checked

events (a list that only grows; the page reads it from any position, so a reconnect loses nothing):
  status      {stage, ...}                      what the session is doing
  transcript  {index, t0, t1, text, confidence, uncertain, model}
  claim       {index, t0, t1, text, translation, claim, claim_ur, status, verdict, verdict_ur, confidence, evidence, evidence_ur, source,
               reason, wikipedia_checked, uncertain, repeat}
  progress    {done, total, seconds_processed, duration}
  error       {message, fatal}
  done        {utterances, claims, seconds}

the same sentence said twice is checked once (the second claim event has repeat = true).
"""

import os
import queue
import re
import threading
import time
import uuid

import numpy as np

from app.live import asr
from app.live.segmenter import split_speech
from app.llm_profile import use_profile

MAX_KEPT_SESSIONS = 5

def check_workers ():
    # utterances checked at the same time. most of a check is waiting (Groq, Wikipedia) so a few at once overlap well; the models still take
    # turns behind MODEL_LOCK and Wikipedia requests are capped (retrieval/wikipedia.py). FACTLENS_LIVE_CHECK_WORKERS=1 checks one at a time
    try:
        return max (1, int (os.environ.get ("FACTLENS_LIVE_CHECK_WORKERS", "3")))
    except ValueError:
        return 3

def load_audio (path):
    # mono float32 samples at 16 kHz from any audio or video file (PyAV, which ships with faster-whisper)
    from faster_whisper.audio import decode_audio
    return decode_audio (path, sampling_rate = 16000)

def load_model ():
    # loads the speech model now, so a missing model is reported at the start and not after the first sentence. returns a description for the page
    asr.get_model ()
    return asr.describe ()

def release_model ():
    # the speech model leaves the GPU as soon as the audio has been transcribed: the checker needs that memory
    asr.release_gpu_model ()

def transcribe (audio):
    return asr.transcribe (audio)

def check_text (text):
    # the verdicts of the app's own pipeline for one utterance, as plain dictionaries: {"translation", "language", "overall", "claims": [...]}
    from app.api.main import analyze_pipeline, AnalyzeRequest      # imported here: the API module imports this package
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
    def __init__ (self, session_id, path, name = None):
        self.id = session_id
        self.path = path
        self.name = name or path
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
                "duration": self.duration, "events": len (self.events)}

    # ------------------------------------------------------------------ control
    @property
    def running (self):
        return not self.finished

    def start (self):
        threading.Thread (target = self.run, name = "live-" + self.id, daemon = True).start ()

    def cancel (self):
        self._cancel.set ()

    def _finish (self, status):
        with self._cond:
            self.status = status
            self.finished = True
            self._cond.notify_all ()

    # ------------------------------------------------------------------ the work
    def run (self):
        started = time.time ()
        try:
            self.status = "loading"
            self.emit ("status", stage = "loading", message = "Reading the audio of " + self.name)
            audio = load_audio (self.path)
            self.duration = round (len (audio) / 16000.0, 1)
            utterances = split_speech (audio)
            self.status = "running"
            self.emit ("status", stage = "ready", message = str (len (utterances)) + " utterances found", utterances = len (utterances), duration = self.duration)
            if utterances:
                self.emit ("status", stage = "loading_model", message = "Loading the speech model...")
                described = load_model ()
                self.emit ("status", stage = "model_ready", message = "Speech model: " + str (described or "ready"))
            work = queue.Queue ()
            counters = {"claims": 0}
            checkers = [threading.Thread (target = self._check_loop, args = (work, counters, len (utterances)), name = "live-check-" + self.id + "-" + str (n), daemon = True)
                        for n in range (check_workers ())]
            for checker in checkers:
                checker.start ()
            for index, utterance in enumerate (utterances):
                if self._cancel.is_set ():
                    break
                self.emit ("status", stage = "transcribing", message = "Transcribing sentence " + str (index + 1) + " of " + str (len (utterances)) + "...")
                try:
                    heard = transcribe (utterance ["audio"])
                except Exception as exc:
                    self.emit ("error", message = "Speech recognition failed for utterance " + str (index + 1) + ": " + type (exc).__name__, fatal = False, index = index)
                    work.put ({"skip": True, "index": index, "t1": utterance ["end"]})
                    continue
                text = heard ["text"].strip ()
                self.emit ("transcript", index = index, t0 = round (utterance ["start"], 2), t1 = round (utterance ["end"], 2), text = text,
                           confidence = heard ["confidence"], uncertain = heard ["uncertain"], model = heard.get ("model"))
                work.put ({"index": index, "t0": utterance ["start"], "t1": utterance ["end"], "text": text, "uncertain": heard ["uncertain"]})
            release_model ()
            for _ in checkers:
                work.put (None)
            for checker in checkers:
                checker.join ()
            if self._cancel.is_set ():
                self.emit ("status", stage = "cancelled", message = "Stopped")
                self._finish ("cancelled")
            else:
                self.emit ("done", utterances = len (utterances), claims = counters ["claims"], seconds = round (time.time () - started, 1))
                self._finish ("done")
        except Exception as exc:
            try:
                release_model ()
            except Exception:
                pass
            self.emit ("error", message = type (exc).__name__ + ": " + str (exc) [:200], fatal = True)
            self._finish ("error")

    def _check_loop (self, work, counters, total):
        while True:
            item = work.get ()
            if item is None:
                return
            seconds = 0.0
            if not item.get ("skip") and item ["text"] and not self._cancel.is_set ():
                self.emit ("status", stage = "checking", message = "Checking sentence " + str (item ["index"] + 1) + "...")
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

# ------------------------------------------------------------------ the sessions of this process (one at a time: the CPU is shared)
SESSIONS = {}
_REGISTRY_LOCK = threading.Lock ()

class Busy (Exception):
    pass

def create_session (path, name = None):
    with _REGISTRY_LOCK:
        if any (session.running for session in SESSIONS.values ()):
            raise Busy ("Another live session is still running. Stop it or wait for it to finish.")
        finished = [key for key, session in SESSIONS.items () if session.finished]
        for key in finished [:max (0, len (finished) - MAX_KEPT_SESSIONS + 1)]:
            del SESSIONS [key]
        session = LiveSession (uuid.uuid4 ().hex [:12], path, name)
        SESSIONS [session.id] = session
        return session

def get_session (session_id):
    return SESSIONS.get (session_id)
