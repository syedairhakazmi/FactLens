"""one live fact-checking session: a video file -> text -> claims -> verdicts, reported as a stream of events

two modes, chosen when the session is created:
  stream  the audio is followed as it is decoded, so text and verdicts appear while the video is still being read (the live case)
  file    an uploaded video is read in full first: Whisper transcribes it in one pass, the segments are stitched into sentences,
          all transcripts are sent, then the sentences are checked in parallel. the player shows the file beside the results

flow of the stream mode (speech is segmented, transcribed and checked as three overlapping stages so verdicts keep pace with what is being said):
  1. the audio of the file is decoded incrementally (stream/stream.py) and cut into utterances at the pauses as it arrives (segmenter.py)
     a "hearing" event is sent as soon as a stretch of speech is cut, so the page can mark that moment while ASR still runs
  2. ASR worker: each utterance -> text (asr.py, local, CPU or GPU; language = auto | en | ur | mixed). a "transcript" event is sent at once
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
from types import SimpleNamespace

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

def transcribe_all (audio, language = "auto", on_segment = None, on_language = None):
    # the whole file in one pass (file mode): Whisper's segments, not one call per pause-cut utterance, each passed to
    # on_segment as soon as it is decoded
    return asr.transcribe_segments (audio, language = language, on_segment = on_segment, on_language = on_language)

# Urdu speech often comes back from Whisper without sentence punctuation, so "join a segment that does not end a sentence" joined
# almost everything into half-minute rows: the page could not show the sentence being spoken. a joined row stays this short
_ROW_MAX_SECONDS = 12.0
# English comes back punctuated, so a line that stops without punctuation really was cut inside a sentence: joined up to 30 s
_ROW_MAX_SECONDS_PUNCTUATED = 30.0
_URDU_LETTERS = re.compile ("[\u0600-\u06FF]")

_OPINION_STARTS = ("i think", "i believe", "i feel", "in my opinion", "we believe", "it seems", "i hope")
_MAX_LIVE_CLAIMS = 6

# a segment that does not end in punctuation was cut inside a sentence ("... lightning never strikes" | "the same place twice")
def _ends_sentence (text):
    return (text or "").rstrip ().endswith ((".", "!", "?", "۔"))

def _needs_continuation (text):
    stripped = (text or "").rstrip ()
    return bool (stripped) and not _ends_sentence (stripped)

class _RowBuilder:
    # Whisper's segments are sentence-like but not always sentence-complete; one that stops without punctuation is joined
    # to the next, so a pause inside a sentence ("… about 70% of" / "the world's fresh water?") is never checked as fragments.
    # segments come in one at a time: add () returns the rows that are complete (they end a sentence, are too long to join, or
    # the next segment did not join them), finish () the last one
    def __init__ (self):
        self.row = None

    @staticmethod
    def _limit (row):
        return _ROW_MAX_SECONDS if _URDU_LETTERS.search (row ["text"]) else _ROW_MAX_SECONDS_PUNCTUATED

    def _closed (self, finished):
        # the current row too when nothing can join it any more: it is shown at once instead of when the next segment is decoded
        row = self.row
        if row is not None and (not _needs_continuation (row ["text"]) or row ["t1"] - row ["t0"] >= self._limit (row)):
            self.row = None
            finished = finished + [row]
        return finished

    def add (self, segment):
        text = (segment.get ("text") or "").strip ()
        if not text:
            return []
        end = round (float (segment.get ("end", 0.0)), 3)
        row = self.row
        if row is not None:
            if _needs_continuation (row ["text"]) and end - row ["t0"] <= self._limit (row):
                row ["text"] = row ["text"].rstrip () + " " + text
                row ["t1"] = max (row ["t1"], end)
                row ["confidence"] = min (row ["confidence"], segment.get ("confidence", row ["confidence"]))
                row ["uncertain"] = row ["confidence"] < asr.UNCERTAIN_BELOW
                return self._closed ([])
        self.row = {
            "t0": round (float (segment.get ("start", 0.0)), 3),
            "t1": end,
            "text": text,
            "confidence": segment.get ("confidence", 0.0),
            "uncertain": bool (segment.get ("uncertain", False)),
        }
        return self._closed ([row] if row is not None else [])

    def finish (self):
        row, self.row = self.row, None
        return [row] if row is not None else []

def _sentence_rows (segments):
    # the rows of a list of segments (see _RowBuilder)
    builder = _RowBuilder ()
    rows = []
    for segment in segments or []:
        rows.extend (builder.add (segment))
    return rows + builder.finish ()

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


def _enhance_claim (claim, claim_text, is_urdu):
    # Reuse the same online services and verdict guard as /api/analyze enhanced mode.
    from app.api import main as text_pipeline
    from app.online import search as online_search

    original_verdict = claim.get ("verdict")
    online_result = online_search.search_online (claim_text, is_urdu = is_urdu)
    evidence = [text_pipeline.OnlineEvidence (**item) for item in online_result.get ("items", [])]
    candidate = SimpleNamespace (
        text = claim_text, verdict = original_verdict, verdict_ur = claim.get ("verdict_ur"),
        confidence = claim.get ("confidence"), evidence = claim.get ("evidence"),
        evidence_ur = claim.get ("evidence_ur"), evidence_ur_pending = False,
        tense_note = None, source = claim.get ("source"), source_title = None, source_id = None,
        bm25_score = None, embedding_score = None, related_evidence = [], evidence_conflicts = [],
        reason = claim.get ("reason"), reason_ur = None, online_evidence = evidence,
    )
    text_pipeline._apply_online_decision (candidate, is_urdu, claim_text)
    claim.update ({
        "verdict": candidate.verdict, "verdict_ur": candidate.verdict_ur,
        "confidence": candidate.confidence, "evidence": candidate.evidence,
        "evidence_ur": candidate.evidence_ur, "source": candidate.source,
        "source_title": candidate.source_title, "source_id": candidate.source_id,
        "reason": candidate.reason, "online_checked": bool (online_result.get ("checked")),
        "online_services": list (online_result.get ("services") or []),
        "online_evidence": list (online_result.get ("items") or []),
        "online_errors": list (online_result.get ("errors") or []),
        "online_elapsed_ms": online_result.get ("elapsed_ms"),
        "online_verdict_changed": candidate.verdict != original_verdict,
        "online_previous_verdict": original_verdict if candidate.verdict != original_verdict else None,
    })
    return claim


def _to_english (text):
    # the English reading of an Urdu sentence (live Groq key), or None when it cannot be translated.
    # the claim splitter and the checker are English models: judging the raw Urdu gave near-random verdicts
    if os.environ.get ("FACTLENS_LIVE_TRANSLATE", "1") == "0":
        return None
    try:
        from app.translation.translator import translate_ur_to_en
        with use_profile ("live"):
            english = (translate_ur_to_en (text) or "").strip ()
    except Exception:
        return None
    if not english or _URDU_LETTERS.search (english):
        return None             # the translator hands back the Urdu itself when every engine failed
    return english

# how many earlier whole sentences are put in front of a sentence so that "they" / "it" / "there" can be resolved
_COREF_LINES = 2
# an unfinished sentence longer than this is checked anyway (speech that never gets punctuation)
_MAX_TAIL_WORDS = 60

def _finished (sentence):
    # a sentence ends with sentence punctuation; Urdu text that could not be translated is never joined to the next line
    return _ends_sentence (sentence) or bool (_URDU_LETTERS.search (sentence or ""))

def _coref_lines ():
    try:
        return max (0, int (os.environ.get ("FACTLENS_LIVE_COREF_LINES", str (_COREF_LINES))))
    except ValueError:
        return _COREF_LINES

# a pronoun replaced by a long phrase ("it" -> "a cloud, a vast cloud of gas and dust drifting in the dark") makes a sentence
# that matches no evidence; such a replacement is not used for that sentence
_MAX_ADDED_CHARS = 30

def split_sentences (text):
    # the text checker's sentence splitter (spaCy), or a punctuation split when it cannot be loaded
    text = (text or "").strip ()
    if not text:
        return []
    try:
        from app.claims.detector import extract_sentences
        return [sentence for sentence in extract_sentences (text) if sentence.strip ()]
    except Exception:
        parts = re.split (r"(?<=[.!?۔])\s+", text)
        return [part.strip () for part in parts if part.strip ()]

def _resolve_with_context (english, context):
    # the same coreference step as the text checker, run over the sentences spoken just before (context, always whole sentences)
    # plus this text, so a pronoun can find its subject earlier; only this text's sentences are kept. the original text on failure
    if os.environ.get ("FACTLENS_LIVE_COREF", "1") == "0":
        return english
    try:
        from app.coreference.resolver import resolve
        context = (context or "").strip ()
        originals = split_sentences (english)
        if not originals:
            return english
        resolved = split_sentences (resolve ((context + " " + english) if context else english).resolved_text or "")
        if len (resolved) < len (originals):
            return english
        kept = []
        for original, changed in zip (originals, resolved [-len (originals):]):
            kept.append (changed if len (changed) - len (original) <= _MAX_ADDED_CHARS else original)
        return " ".join (kept)
    except Exception:
        return english

def _is_fragment (sentence):
    # a piece of a sentence rather than a statement: no finite verb ("Maybe a nearby star exploding.", "No earth.") or a clause
    # that hangs on another ("Until something shook a cloud."). nothing to check, and searched it only finds noise
    try:
        doc = _get_spacy () (sentence)
    except Exception:
        return False
    if not any ("Fin" in token.morph.get ("VerbForm") for token in doc):
        return True
    roots = [token for token in doc if token.dep_ == "ROOT"]
    return bool (roots) and any (child.dep_ == "mark" for child in roots [0].children)

def _get_spacy ():
    from app.verification.verifier import _get_nlp
    return _get_nlp ()

def _look_up (sentence, urdu, use_wikipedia, topic = ""):
    # (result, whether Wikipedia decided it) for one claim: the best English corpus passage, then the best passage of the Urdu
    # corpus (through its English translations), then Wikipedia searched with the video's topic words (app.live.topic_wiki).
    # one passage per corpus: the text checker's first pass. every claim of a video gets the text checker's relevance and
    # refutation checks (the text checker applies them to Urdu only), so evidence that is not about the claim cannot decide it
    from app.api import main as text_pipeline
    from app.retrieval import searcher
    from app.verification.verifier import verify_claim

    def judged (passage, passage_text):
        result = verify_claim (sentence, passage)
        result = text_pipeline._urdu_relevance_gate (result, sentence, passage_text, True)
        return text_pipeline._urdu_refutation_gate (result, sentence, passage_text, True)

    result = None
    for search in (searcher.retrieve, searcher.retrieve_translated):
        try:
            passages = search (sentence, top_k = 1) or []
        except Exception:
            passages = []
        if not passages:
            continue
        found = judged (passages [0], passages [0].text)
        if result is None:
            result = found                  # shown as the evidence when nothing decides the claim
        if found.verdict != "Not Enough Evidence":
            result = found
            break
    if use_wikipedia and (result is None or result.verdict == "Not Enough Evidence"):
        try:
            from app.live import topic_wiki
            wiki_result, _wiki_passage = topic_wiki.verify (sentence, topic)
        except Exception:
            wiki_result = None
        if wiki_result is not None and wiki_result.verdict in ("Supported", "Refuted"):
            return wiki_result, True
    if result is None:
        result = verify_claim (sentence, None)
    return result, False

def _line_claim_units (english, context):
    # the line's standalone claims from one hosted-model call (app.live.line_claims), like the text checker's claim model;
    # [] when the line states nothing, None when the model is off or failed
    try:
        from app.live import line_claims
        found = line_claims.standalone_claims (english, context)
    except Exception:
        return None
    if found is None:
        return None
    return [{"text": claim, "status": "Fact", "reason": None} for claim in found [:_MAX_LIVE_CLAIMS]]

def translate_line (text):
    # (english, translation) of one spoken line: English is its own English (translation None); Urdu is translated with the live
    # key, and (None, None) when it could not be
    if not _URDU_LETTERS.search (text or ""):
        return text, None
    english = _to_english (text)
    return english, english

def _overall (claims):
    verdicts = [item ["verdict"] for item in claims if item.get ("verdict")]
    if "Refuted" in verdicts:
        return "Refuted"
    if "Supported" in verdicts:
        return "Supported"
    if verdicts:
        return "Not Enough Evidence"
    return "Not Applicable"


def check_text (text, context = "", urdu = None, topic = "", enhanced = False):

    # the text checker's steps for whole sentences: Urdu is translated, coreference is resolved against the sentences spoken just
    # before (context), the text is split into claims, and each factual claim is looked up. urdu says the speech was Urdu (the
    # session passes it for sentences it already translated, so the Urdu evidence checks still apply)
    # FACTLENS_LIVE_FULL_PIPELINE=1 runs the full text pipeline instead. FACTLENS_LIVE_WIKIPEDIA=0 skips the Wikipedia step.
    if os.environ.get ("FACTLENS_LIVE_FULL_PIPELINE", "0") == "1":

        return _check_text_full (text, mode = "enhanced" if enhanced else "baseline")

    use_wikipedia = os.environ.get ("FACTLENS_LIVE_WIKIPEDIA", "1") != "0"
    in_urdu = bool (_URDU_LETTERS.search (text or ""))
    translation = None
    english = text
    if in_urdu:
        translation = _to_english (text)
        if translation is None:
            claim = _blank_claim (text, "Untranslated", "The Urdu sentence could not be translated, so it was not checked.")
            return {"translation": None, "language": "ur", "overall": "Not Applicable", "claims": [claim]}
        english = translation
    spoken_urdu = in_urdu if urdu is None else bool (urdu)
    claims = []
    units = _line_claim_units (english, context)
    if units is None:
        units = _claim_units (_resolve_with_context (english, context))      # no hosted model: coreference and the rule-based splitter
    elif not units:
        units = [{"text": english, "status": "Non-Checkable", "reason": "No factual claim in this sentence."}]
    for unit in units:
        sentence = unit ["text"]
        if unit ["status"] != "Fact":
            claims.append (_blank_claim (sentence, unit ["status"], unit.get ("reason") or "Not a factual claim"))
            continue
        if _is_fragment (sentence):
            claims.append (_blank_claim (sentence, "Non-Checkable", "Not a complete statement, so it was not checked."))
            continue
        result, wikipedia = _look_up (sentence, spoken_urdu, use_wikipedia, topic)

        claim = _as_claim (sentence, "Fact", result, wikipedia = wikipedia)
        if enhanced:
            try:
                _enhance_claim (claim, sentence, spoken_urdu)
            except Exception as exc:
                claim.update ({"online_checked": False, "online_services": [], "online_evidence": [],
                               "online_errors": ["Online retrieval failed: " + type (exc).__name__],
                               "online_elapsed_ms": 0, "online_verdict_changed": False})
        claims.append (claim)

    return {"translation": translation, "language": "ur" if spoken_urdu else "en", "overall": _overall (claims), "claims": claims}

def _check_text_full (text, mode = "baseline"):
    # the full app pipeline, kept behind a flag for when speed does not matter
    from app.api.main import analyze_pipeline, AnalyzeRequest
    with use_profile ("live"):
        result = analyze_pipeline (AnalyzeRequest (text = text, mode = mode))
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
            "online_checked": bool (getattr (item, "online_checked", False)),
            "online_services": getattr (item, "online_services", None) or [],
            "online_evidence": [entry.model_dump () for entry in (getattr (item, "online_evidence", None) or [])],
            "online_errors": getattr (item, "online_errors", None) or [],
            "online_elapsed_ms": getattr (item, "online_elapsed_ms", None) or 0,
            "online_verdict_changed": bool (item.reason and ("Verdict changed based on" in item.reason or "Provisional verdict changed" in item.reason)),
        })
    return {"translation": result.original_text_en, "language": result.language, "overall": result.fact_check.overall_verdict, "claims": claims}

def _key (text):
    # the same sentence with different spacing or punctuation counts as the same
    return re.sub (r"[\s\W_]+", " ", text, flags = re.UNICODE).strip ().casefold ()

class LiveSession:
    def __init__ (self, session_id, path, name = None, language = "auto", mode = "stream", verification_mode = "baseline"):
        self.id = session_id
        self.path = path
        self.name = name or path
        self.language = asr.normalize_language (language)
        self.mode = mode if mode in ("file", "stream") else "stream"
        self.verification_mode = verification_mode if verification_mode in ("baseline", "enhanced") else "baseline"
        self._locked_language = None if self.language in ("auto", "mixed") else self.language
        self.events = []
        self.status = "created"
        self.finished = False
        self.duration = None
        self._cond = threading.Condition ()
        self._cancel = threading.Event ()
        self._seen = {}
        self._seen_lock = threading.Lock ()
        # whole sentences are checked, not audio lines: a line cut inside a sentence waits for the line that finishes it
        self._assemble_lock = threading.Lock ()
        self._lines = {}                # line index -> its item, English and translation, once that line is translated
        self._next_line = 0             # the first line not yet assembled into sentences (lines are assembled in spoken order)
        self._last_line = None
        self._tail = ""                 # the unfinished sentence carried into the next line
        self._sentences_done = []       # every whole sentence so far, for the coreference context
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
                "verification_mode": self.verification_mode,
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
        # file mode: one Whisper pass over the whole video; each line is shown and checked as soon as it is written
        # stream mode: speech is segmented, transcribed and checked while the audio is still being decoded
        if self.mode == "file":
            return self._run_file ()
        return self._run_stream ()

    def _run_file (self):
        # one Whisper pass over the whole audio (better sentences than pause-cut utterances), but each line is shown and checked as
        # soon as Whisper has written it, so the video can play alongside instead of waiting for the whole transcript
        started = time.time ()
        check_work = queue.Queue ()
        counters = {"claims": 0}
        checkers = []
        rows = []
        builder = _RowBuilder ()
        heard_until = [-1.0]          # end time of the last segment used: a CPU retry after a GPU failure starts again from 0

        def send_rows (finished):
            for row in finished:
                index = len (rows)
                rows.append (row)
                if index == 0:
                    self.emit ("status", stage = "first_line", message = "Playing. Each sentence and its fact check appear as it is spoken.")
                self.emit ("transcript", index = index, t0 = row ["t0"], t1 = row ["t1"], text = row ["text"],
                           confidence = row ["confidence"], uncertain = row ["uncertain"], model = described, language = self._locked_language or self.language)
                check_work.put ({"index": index, "t0": row ["t0"], "t1": row ["t1"], "text": row ["text"], "uncertain": row ["uncertain"]})

        def on_language (spoken):
            if self.language == "auto" and spoken in ("en", "ur") and self._locked_language is None:
                self._locked_language = spoken
                self.emit ("status", stage = "language", message = "Detected speech language: " + ("English" if spoken == "en" else "Urdu"), language = spoken)

        def on_segment (segment):
            if self._cancel.is_set ():
                raise asr.Stopped ()
            if segment ["end"] <= heard_until [0]:
                return
            heard_until [0] = segment ["end"]
            send_rows (builder.add (segment))

        def stop_checkers ():
            for _ in checkers:
                check_work.put (None)
            for checker in checkers:
                checker.join ()

        described = None
        try:
            self.status = "loading"
            self.emit ("status", stage = "loading", message = "Opening the audio of " + self.name)
            info = media_info (self.path)
            self.duration = info.get ("duration")
            self.status = "running"

            lang_label = {"auto": "auto-detect English/Urdu", "en": "English", "ur": "Urdu", "mixed": "mixed English/Urdu"}.get (self.language, self.language)

            self.emit ("status", stage = "ready", message = "Processing the video in the backend (" + lang_label + ") — it plays as soon as the first sentence is written",
                       duration = self.duration, language = self.language, mode = "file")
            self.emit ("status", stage = "loading_model", message = "Loading the speech model...")
            described = load_model ()
            self.emit ("status", stage = "model_ready", message = "Speech model: " + str (described or "ready"))
            self.emit ("status", stage = "transcribing", message = "Transcribing...")
            audio = audio_samples (self.path, should_stop = self._cancel.is_set)
            if self._cancel.is_set ():
                self.emit ("status", stage = "cancelled", message = "Stopped")
                self._finish ("cancelled")
                return
            checkers = [threading.Thread (target = self._check_loop, args = (check_work, counters, None),
                                          name = "live-check-" + self.id + "-" + str (n), daemon = True)
                        for n in range (check_workers ())]
            for checker in checkers:
                checker.start ()
            try:
                heard = transcribe_all (audio, language = self._locked_language or self.language, on_segment = on_segment, on_language = on_language)
            except asr.Stopped:
                heard = None
            del audio
            if heard is not None:
                send_rows (builder.finish ())
            release_model ()
            self.emit ("status", stage = "transcribed", message = "The whole video is transcribed; checking the last sentences...",
                       lines = len (rows))
            if heard and heard.get ("dropped"):
                self.emit ("status", stage = "skipped_audio", message = "Skipped " + str (heard ["dropped"]) + " stretch(es) of music or unclear audio")
            stop_checkers ()
            if rows:
                self._flush_sentences (counters)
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
            lang_label = {"auto": "auto-detect English/Urdu", "en": "English", "ur": "Urdu", "mixed": "mixed English/Urdu"}.get (self.language, self.language)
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
            self._flush_sentences (counters)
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
                       confidence = heard ["confidence"], uncertain = heard ["uncertain"], model = heard.get ("model"), language = spoken,
                       dropped = heard.get ("dropped", 0))
            check_work.put ({"index": index, "t0": item ["t0"], "t1": item ["t1"], "text": text, "uncertain": heard ["uncertain"]})

    def _check_loop (self, work, counters, total):
        while True:
            item = work.get ()
            if item is None:
                return
            seconds = 0.0
            started = time.time ()
            try:
                if not item.get ("skip") and item ["text"] and not self._cancel.is_set ():
                    self.emit ("status", stage = "checking", message = "Checking sentence " + str (item ["index"] + 1) + "…")
                    try:
                        self._translate_line (item, counters)
                    except Exception as exc:
                        self.emit ("error", message = "Checking utterance " + str (item ["index"] + 1) + " failed: " + type (exc).__name__, fatal = False, index = item ["index"])
            finally:
                # whatever happened to this line (skipped, failed, cancelled), the lines after it are not held up by it
                self._publish_line (item, None, None)
            if not self._cancel.is_set ():
                for unit in self._assemble ():
                    self._check_unit (unit, counters)
            seconds = time.time () - started
            with self._count_lock:
                self._done += 1
                done = self._done
            self.emit ("progress", done = done, total = total, seconds_processed = round (item.get ("t1", 0), 2), duration = self.duration, seconds = round (seconds, 1))

    def _translate_line (self, item, counters):
        english, translation = translate_line (item ["text"])
        if english is None:
            claim = _blank_claim (item ["text"], "Untranslated", "The Urdu sentence could not be translated, so it was not checked.")
            with self._count_lock:
                counters ["claims"] += 1
            self.emit ("claim", index = item ["index"], t0 = round (item ["t0"], 2), t1 = round (item ["t1"], 2), text = item ["text"],
                       translation = None, uncertain = item ["uncertain"], repeat = False, **claim)
        self._publish_line (item, english, translation)

    def _publish_line (self, item, english, translation):
        # the first answer for a line wins
        with self._assemble_lock:
            if item ["index"] not in self._lines:
                self._lines [item ["index"]] = {"item": item, "english": english, "translation": translation}

    def _assemble (self, flush = False):
        # the whole sentences that the lines translated so far complete, in spoken order. each unit belongs to the line that
        # finishes its sentences; a line that only starts a sentence is "carried" and its sentence is checked with the next line.
        # flush (the end of the video): the unfinished sentence that is left is checked too
        units = []
        with self._assemble_lock:
            while self._next_line in self._lines:
                line = self._lines [self._next_line]
                self._next_line += 1
                english = (line ["english"] or "").strip ()
                if not english:
                    units.append (self._unit (line, [], bool (self._tail)))
                    continue
                sentences = split_sentences ((self._tail + " " + english).strip ())
                tail = ""
                if sentences and not _finished (sentences [-1]):
                    tail = sentences.pop ()
                if len (tail.split ()) > _MAX_TAIL_WORDS:
                    sentences.append (tail)             # speech without punctuation: do not wait forever for its end
                    tail = ""
                self._tail = tail
                self._last_line = line
                units.append (self._unit (line, sentences, bool (tail)))
            if flush and self._tail and self._last_line is not None:
                units.append (self._unit (self._last_line, [self._tail], False))
                self._tail = ""
        return units

    def _unit (self, line, sentences, carried):
        count = _coref_lines ()
        context = " ".join (self._sentences_done [-count:]) if count else ""
        self._sentences_done.extend (sentences)
        return {"line": line, "sentences": sentences, "context": context, "carried": carried, "said": list (self._sentences_done)}

    def _check_unit (self, unit, counters):
        item = unit ["line"] ["item"]
        self.emit ("assembled", index = item ["index"], sentences = unit ["sentences"], carried = unit ["carried"])
        if not unit ["sentences"]:
            return
        text = " ".join (unit ["sentences"])
        try:
            topic = self._topic (unit ["said"])
            checked, repeat = self._checked (_key (text), text, context = unit ["context"], urdu = bool (_URDU_LETTERS.search (item.get ("text") or "")), topic = topic)
        except Exception as exc:
            self.emit ("error", message = "Checking utterance " + str (item ["index"] + 1) + " failed: " + type (exc).__name__, fatal = False, index = item ["index"])
            return
        for claim in checked ["claims"]:
            with self._count_lock:
                counters ["claims"] += 1
            self.emit ("claim", index = item ["index"], t0 = round (item ["t0"], 2), t1 = round (item ["t1"], 2), text = item.get ("text"),
                       translation = unit ["line"] ["translation"], uncertain = item.get ("uncertain", False), repeat = repeat,
                       sentence = text, **claim)

    def _topic (self, said):
        # what the video is about so far (its file name, the nouns said most often), for the Wikipedia search; "" on any failure
        if os.environ.get ("FACTLENS_LIVE_TOPIC", "1") == "0":
            return ""
        try:
            from app.live import topic_wiki
            return topic_wiki.topic_words (self.name, said)
        except Exception:
            return ""

    def _flush_sentences (self, counters):
        # the end of the video: the sentence still waiting for its end is checked on the last line
        if self._cancel.is_set ():
            return
        for unit in self._assemble (flush = True):
            self._check_unit (unit, counters)

    def _checked (self, key, text, context = "", urdu = None, topic = ""):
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

                check_options = {"context": context, "urdu": urdu, "topic": topic}
                if self.verification_mode == "enhanced":
                    check_options ["enhanced"] = True
                entry ["result"] = check_text (text, **check_options)

            except Exception as exc:
                entry ["error"] = exc
            finally:
                entry ["done"].set ()
        else:
            entry ["done"].wait ()
        if entry ["error"] is not None:
            raise entry ["error"]
        return entry ["result"], not owner

def _clock (seconds):
    s = max (0, int (seconds or 0))
    return str (s // 60) + ":" + str (s % 60).zfill (2)

# ------------------------------------------------------------------ the sessions of this process (one at a time: the CPU is shared)
SESSIONS = {}
_REGISTRY_LOCK = threading.Lock ()

class Busy (Exception):
    pass

def create_session (path, name = None, language = "auto", mode = "stream", verification_mode = "baseline"):
    with _REGISTRY_LOCK:
        if any (session.running for session in SESSIONS.values ()):
            raise Busy ("Another live session is still running. Stop it or wait for it to finish.")
        finished = [key for key, session in SESSIONS.items () if session.finished]
        for key in finished [:max (0, len (finished) - MAX_KEPT_SESSIONS + 1)]:
            del SESSIONS [key]
        session = LiveSession (uuid.uuid4 ().hex [:12], path, name, language = language, mode = mode, verification_mode = verification_mode)
        SESSIONS [session.id] = session
        return session

def get_session (session_id):
    return SESSIONS.get (session_id)

def get_active_session ():
    with _REGISTRY_LOCK:
        return next ((session for session in SESSIONS.values () if session.running), None)
