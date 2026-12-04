from dataclasses import replace
import os
# models are loaded from the local cache only (set HF_HUB_OFFLINE=0 to let them download)
os.environ.setdefault ("HF_HUB_OFFLINE", "1")
import logging
import time
from concurrent.futures import Future, ThreadPoolExecutor

from app.concurrency import claim_workers
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.claims.detector import extract_claims
from app.claims.llm_extractor import extract_claims_with_llm, assign_to_sentences, uses_local_model as uses_local_claim_model
from app.coreference.resolver import resolve
from app.decomposition import decompose
from app.retrieval.searcher import retrieve, retrieve_translated, get_stored_translation, RetrievedPassage
from app.verification.wikipedia_verifier import verify_with_wikipedia
import app.retrieval.searcher as searcher_mod
searcher_mod._GLOBAL_INDEX = None
searcher_mod._GLOBAL_URDU_INDEX = None
# Force index refresh on server restart
from app.verification.verifier import verify_claim, evidence_relevance, strongest_sentence_contradiction
from app.translation.translator import translate_many, translate_ur_to_en_alternatives
from app.translation.translator import is_urdu, translate_ur_to_en, translate_en_to_ur, get_urdu_verdict, get_urdu_reason

# wikipedia asks automated clients to identify themselves: the project url is used unless FACTLENS_WIKI_CONTACT is set
# (FACTLENS_WIKIPEDIA=0 still switches the lookup off)
os.environ.setdefault ("FACTLENS_WIKI_CONTACT", "https://github.com/syedairhakazmi/FactLens")

app = FastAPI (
    title = "FactLens API",
    description = "Bilingual Automated Fact-Checking and Contextual Harm Detection Pipeline",
    version = "1.0.0",
)

app.add_middleware (
    CORSMiddleware,
    allow_origins = ["*"],
    allow_credentials = True,
    allow_methods = ["*"],
    allow_headers = ["*"],
)

# ---------------------------------------------------------------------------
# Cross-Device Live Synchronization Hub (Mobile Phone <-> Laptop Sync)
# ---------------------------------------------------------------------------
_LIVE_SYNC_STATE: Dict[str, Any] = {
    "text": "",
    "audioLang": "en-US",
    "status": "",
    "timestamp": 0,
}

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict, sender: Optional[WebSocket] = None):
        for connection in list(self.active_connections):
            if connection != sender:
                try:
                    await connection.send_json(message)
                except Exception:
                    pass

_ws_manager = ConnectionManager()

@app.websocket("/ws/sync")
async def websocket_sync_endpoint(websocket: WebSocket):
    await _ws_manager.connect(websocket)
    # Send current state upon connecting
    try:
        await websocket.send_json({
            "type": "INIT_STATE",
            "state": _LIVE_SYNC_STATE,
            "device_count": len(_ws_manager.active_connections),
        })
        # Broadcast updated device count to everyone
        await _ws_manager.broadcast({
            "type": "DEVICE_COUNT",
            "count": len(_ws_manager.active_connections),
        })
    except Exception:
        pass

    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            if msg_type == "UPDATE_TEXT":
                _LIVE_SYNC_STATE["text"] = data.get("text", "")
                if "audioLang" in data:
                    _LIVE_SYNC_STATE["audioLang"] = data.get("audioLang")
                if "status" in data:
                    _LIVE_SYNC_STATE["status"] = data.get("status")
                _LIVE_SYNC_STATE["timestamp"] = data.get("timestamp", 0)

                # Broadcast to other devices (e.g. laptop mirror)
                await _ws_manager.broadcast({
                    "type": "SYNC_TEXT",
                    "text": _LIVE_SYNC_STATE["text"],
                    "audioLang": _LIVE_SYNC_STATE["audioLang"],
                    "status": _LIVE_SYNC_STATE["status"],
                }, sender=websocket)

            elif msg_type == "ANALYZE_TRIGGER":
                await _ws_manager.broadcast({
                    "type": "ANALYZE_TRIGGER",
                    "text": data.get("text", _LIVE_SYNC_STATE["text"]),
                }, sender=websocket)

    except WebSocketDisconnect:
        _ws_manager.disconnect(websocket)
        await _ws_manager.broadcast({
            "type": "DEVICE_COUNT",
            "count": len(_ws_manager.active_connections),
        })
    except Exception:
        _ws_manager.disconnect(websocket)

class SyncStatePayload(BaseModel):
    text: Optional[str] = None
    audioLang: Optional[str] = None
    status: Optional[str] = None

@app.get("/api/sync/state")
def get_sync_state():
    return {
        "state": _LIVE_SYNC_STATE,
        "device_count": len(_ws_manager.active_connections),
    }

@app.post("/api/sync/state")
async def update_sync_state(payload: SyncStatePayload):
    if payload.text is not None:
        _LIVE_SYNC_STATE["text"] = payload.text
    if payload.audioLang is not None:
        _LIVE_SYNC_STATE["audioLang"] = payload.audioLang
    if payload.status is not None:
        _LIVE_SYNC_STATE["status"] = payload.status
    
    await _ws_manager.broadcast({
        "type": "SYNC_TEXT",
        "text": _LIVE_SYNC_STATE["text"],
        "audioLang": _LIVE_SYNC_STATE["audioLang"],
        "status": _LIVE_SYNC_STATE["status"],
    })
    return {"status": "ok", "state": _LIVE_SYNC_STATE}

DEFAULT_EVIDENCE_CORPUS = [
    (
        "Clinical trials and observational studies of over 1.2 million individuals confirm that "
        "the COVID-19 vaccine does not cause infertility or pregnancy complications.",
        "Local corpus",
    ),
    (
        "The COVID-19 vaccine received official emergency use authorization and subsequent full regulatory approval "
        "following Phase 3 multinational randomized clinical trials.",
        "Local corpus",
    ),
    (
        "Water boils at 100 degrees Celsius (212 degrees Fahrenheit) at standard atmospheric pressure at sea level.",
        "Local corpus",
    ),
    (
        "Antibiotics are medicines that fight bacterial infections in people and animals. "
        "They do not work against viral infections such as colds or flu.",
        "Local corpus",
    ),
    (
        "The Eiffel Tower is a wrought-iron lattice tower on the Champ de Mars in Paris, France. "
        "It was constructed from 1887 to 1889 as the entrance to the 1889 World's Fair.",
        "Local corpus",
    ),
    (
        "Paris is the capital and most populous city of France, with an estimated population of over 2.1 million residents within city limits.",
        "Local corpus",
    ),
    (
        "The Great Wall of China is a series of fortifications that were built across the historical northern borders of ancient Chinese states.",
        "Local corpus",
    ),
    (
        "Apple announced the iPhone 15 series in September 2023, introducing an aerospace-grade titanium design and USB-C connectivity.",
        "Local corpus",
    ),
    (
        "Graphene is a single layer of carbon atoms arranged in a two-dimensional honeycomb lattice with exceptional electrical and thermal conductivity.",
        "Local corpus",
    ),
    (
        "Python is a high-level, general-purpose programming language developed by Guido van Rossum and first released in 1991.",
        "Local corpus",
    ),
    (
        "Tokyo is the capital and most populous prefecture of Japan.",
        "Local corpus",
    ),
    (
        "Python is a genus of constricting snakes in the Pythonidae family native to the tropics and subtropics of the Eastern Hemisphere.",
        "Local corpus",
    ),
    (
        "Cairo is the capital and largest city of Egypt.",
        "Local corpus",
    ),
    (
        "Lightning can and frequently does strike the same location multiple times. Tall skyscrapers like the Empire State Building are struck dozens of times each year.",
        "FEVER 2018 (Physical Sciences)",
    ),
    (
        "Modern neuroimaging using functional MRI demonstrates that humans utilize virtually 100 percent of their brain throughout each day, refuting the common ten percent myth.",
        "SciFact (Cognitive Neuroscience)",
    ),
    (
        "Scientific behavioral research on teleost fish demonstrates that goldfish possess memory retention spans lasting several months rather than three seconds.",
        "SciFact (Animal Cognition)",
    ),
    (
        "The Earth revolves around the Sun once every 365.25 days, following an elliptical orbital path.",
        "FEVER 2018 (Astronomy)",
    ),
    (
        "Due to thermal expansion of its puddled iron structure in summer temperatures, the Eiffel Tower expands and grows approximately 15 centimeters taller.",
        "FEVER 2018 (Architecture)",
    ),
    (
        "There is no medical evidence supporting the claim that every person must consume eight glasses of water daily. Hydration needs vary based on age, exercise, and climate.",
        "SciFact (Clinical Medicine)",
    ),
]

class AnalyzeRequest (BaseModel):
    text: str

class CorefLink (BaseModel):
    from_mention: str
    to_mention: str

class RelatedEvidence (BaseModel):
    text: str
    source: str

class SubClaimResult (BaseModel):
    text: str
    text_ur: Optional [str] = None
    resolved_text: Optional [str] = None
    status: str
    status_ur: Optional [str] = None
    verdict: Optional [str] = None
    verdict_ur: Optional [str] = None
    confidence: Optional [int] = None
    evidence: Optional [str] = None
    evidence_ur: Optional [str] = None
    source: Optional [str] = None
    reason: Optional [str] = None
    reason_ur: Optional [str] = None
    bm25_score: Optional [float] = None
    embedding_score: Optional [float] = None
    wikipedia_checked: bool = False
    wikipedia_note: Optional [str] = None
    # true when the urdu evidence was not ready in time: the client fetches it from /api/translate (evidence -> ur)
    evidence_ur_pending: bool = False
    # not enough evidence: wikipedia sentences about the claim's subject that do not settle it (shown as related information)
    related_evidence: List [RelatedEvidence] = []

class FactCheckResponse (BaseModel):
    overall_verdict: str
    overall_verdict_ur: Optional [str] = None
    overall_confidence: Optional [int] = None
    all_opinion: bool
    language: str = "en"
    used_retry: bool = False
    used_wikipedia_fallback: bool = False
    # "llm": claims extracted by the claim model; "rules": the rule-based (spaCy) decomposer
    decomposition_method: str = "rules"
    coref_resolutions: list [CorefLink]
    sub_claims: list [SubClaimResult]

class HateSpeechResponse (BaseModel):
    classification: str
    target: str
    cues: list [str]
    reason: str

class FullPipelineResponse (BaseModel):
    original_text: str
    original_text_en: Optional [str] = None
    language: str = "en"
    fact_check: FactCheckResponse
    hate_speech: HateSpeechResponse

@app.get ("/api/health")
def health_check ():
    return {
        "status": "ok",
        "service": "FactLens API",
        "version": "1.0.0",
        "milestone": "Mid-1 Evaluation",
    }

def _is_passage_evidence (passage, evidence_text):
    # the verifier returns the passage text itself, cut to 347 chars plus "..." when long
    if evidence_text == passage.text:
        return True
    if evidence_text.endswith ("...") and passage.text.startswith (evidence_text [:-3]):
        return True
    return False

def _stored_urdu_evidence (passage, evidence_text):
    # urdu version of the evidence when we already have it (the passage's own urdu text, or a stored translation), else None
    if passage is None or not _is_passage_evidence (passage, evidence_text):
        return None
    urdu_text = passage.original_text
    if len (urdu_text) == 0:
        urdu_text = get_stored_translation (passage.passage_id, "ur")
    if urdu_text is not None and len (urdu_text) > 0:
        return urdu_text
    return None

def _urdu_evidence (passage, evidence_text):
    # urdu version of the evidence shown to the user, reusing urdu text we already have, translating otherwise
    if passage is None:
        return None
    stored = _stored_urdu_evidence (passage, evidence_text)
    if stored is not None:
        return stored
    return translate_en_to_ur (evidence_text)

# urdu claims reach the verifier through a translation, and the verifier can turn a passage that only shares a word with the
# claim into a verdict ("Beijing is the capital of China" refuted by news about the Beijing government). on the urdu path a
# Supported/Refuted verdict only stands when the relevance model scores its evidence at least this high; otherwise the next
# evidence source is tried. chosen on the urdu tuning set (tests/urdu_test_battery.py), see URDU_RELEVANCE_NOTE
NO_CLAIM_NOTE = "No standalone factual claim was found in this sentence, so it is not checked."

URDU_MIN_EVIDENCE_RELEVANCE = -7.0
URDU_RELEVANCE_NOTE = (
    "tuning set, 104 claims with a verdict from some evidence source, every source tried, wikipedia sentences scored "
    "without their page title: without the gate 100 right and 4 wrong. any cutoff from -8.0 to -5.8 removes the two wrong "
    "verdicts drawn from unrelated evidence (scored -10.5 and -8.0) and loses no right one; -7.0 is the middle of that "
    "range. higher cutoffs only lose right verdicts (92 right at 0)."
)

# a corpus passage judged as a whole can read as contradicting a claim that none of its sentences denies ("Beijing is the
# capital of China" against a news passage about the Beijing government). on the urdu path a Refuted verdict from a corpus
# passage only stands when one sentence (or neighbouring pair) contradicts the claim with at least this probability.
# chosen on the urdu tuning set, see URDU_CONTRADICTION_NOTE. wikipedia evidence is already a single sentence
URDU_MIN_SENTENCE_CONTRADICTION = 0.85
URDU_CONTRADICTION_NOTE = (
    "tuning set, corpus refutations that pass the relevance gate: 24 right ones, their strongest sentence contradicts at "
    "0.82 or more; the one wrong one (a rounded height refuted by the exact figure) peaks at 0.78. any cutoff from 0.79 to "
    "0.92 removes it and loses no right verdict; 0.85 is the middle of that range."
)

def _urdu_refutation_gate (result, claim_text, passage_text, input_is_urdu):
    # the verdict unchanged, or Not Enough Evidence when no single sentence of an urdu claim's corpus evidence denies it
    if not input_is_urdu or result is None or passage_text is None or result.verdict != "Refuted":
        return result
    strongest = strongest_sentence_contradiction (claim_text, passage_text)
    if strongest is None or strongest >= URDU_MIN_SENTENCE_CONTRADICTION:
        return result
    return replace (result, verdict = "Not Enough Evidence", confidence = 0,
                    reason = "No sentence of the evidence actually contradicts this claim, so it cannot refute it.")

def _urdu_relevance_gate (result, claim_text, passage_text, input_is_urdu, min_relevance = None):
    # the verdict unchanged, or Not Enough Evidence when an urdu claim's evidence is not about the claim
    cutoff = URDU_MIN_EVIDENCE_RELEVANCE if min_relevance is None else min_relevance
    if not input_is_urdu or cutoff is None or result is None or passage_text is None:
        return result
    if result.verdict not in ("Supported", "Refuted"):
        return result
    score = evidence_relevance (claim_text, passage_text)
    if score is None or score >= cutoff:
        return result
    return replace (result, verdict = "Not Enough Evidence", confidence = 0,
                    reason = "The evidence found is not about this claim, so it cannot support or refute it.")

def _sentence_without_title (passage):
    # a wikipedia passage's sentence without its "Page title: " prefix: the title says what the page is about, not what the
    # sentence says, and lifts the relevance score of unrelated sentences on that page
    text = passage.text
    prefix = (passage.title or "") + ": "
    if passage.title and text.startswith (prefix):
        return text [len (prefix):]
    return text

# when the first translation of a one-claim urdu input finds no deciding evidence, up to this many other readings of the urdu
# text (the translation model's next-best outputs) are checked. small wording differences ("Penguins can fly" vs "The
# penguins can fly") and ambiguous words (شیر: lion or tiger) change which evidence is found
URDU_ALTERNATIVE_READINGS = 2
# a verdict reached through another reading needs evidence the relevance model scores at least this high (instead of
# URDU_MIN_EVIDENCE_RELEVANCE): every extra reading is another try at finding evidence, so a loose match is more likely to
# turn up by chance ("Quaid-i-Azam was born in 1876" refuted by a sentence about the actor Dennis Quaid). chosen on the urdu
# tuning set, see URDU_ALTERNATIVE_NOTE
URDU_ALTERNATIVE_MIN_RELEVANCE = 3.7
URDU_ALTERNATIVE_NOTE = (
    "tuning set, 25 one-claim cases reached the other-readings step. wrong decisions had evidence relevance 3.1 or lower "
    "(adult bone count refuted by the count at birth 3.1, a conspiracy claim 2.4, Dennis Quaid 0.1); right ones 4.3 or "
    "higher, except one right only by luck via the Dennis Quaid page. any cutoff from 3.2 to 4.3 keeps 7 right and 0 "
    "wrong; 3.7 is the middle. requiring two readings to agree did not help: loose matches repeat across readings."
)

def _english_chain_for_reading (claim_text):
    # (result, passage, from wikipedia) for one english reading, through english corpus -> stored translations -> wikipedia
    # with the urdu checks and the stricter relevance bar for other readings; None when no source decides it
    found = retrieve (claim_text, top_k = 1)
    if len (found) > 0:
        result = verify_claim (claim_text, found [0])
        result = _urdu_relevance_gate (result, claim_text, found [0].text, True, URDU_ALTERNATIVE_MIN_RELEVANCE)
        result = _urdu_refutation_gate (result, claim_text, found [0].text, True)
        if result.verdict in ("Supported", "Refuted"):
            return result, found [0], False
    translated = retrieve_translated (claim_text, top_k = 1)
    if len (translated) > 0:
        result = verify_claim (claim_text, translated [0])
        result = _urdu_relevance_gate (result, claim_text, translated [0].text, True, URDU_ALTERNATIVE_MIN_RELEVANCE)
        result = _urdu_refutation_gate (result, claim_text, translated [0].text, True)
        if result.verdict in ("Supported", "Refuted"):
            return result, translated [0], False
    wikipedia_result, wikipedia_passage = verify_with_wikipedia (claim_text)
    if wikipedia_result is not None and wikipedia_passage is not None:
        wikipedia_result = _urdu_relevance_gate (wikipedia_result, claim_text, _sentence_without_title (wikipedia_passage), True, URDU_ALTERNATIVE_MIN_RELEVANCE)
        if wikipedia_result.verdict in ("Supported", "Refuted"):
            return wikipedia_result, wikipedia_passage, True
    return None

def _decide_with_other_readings (urdu_text, first_reading):
    # (reading, result, passage, from wikipedia) when the other readings of the urdu text agree on a verdict, "disagree" when
    # they reach different verdicts (the meaning is uncertain, so nothing is decided), None when none of them decides
    def normal (text):
        return text.casefold ().strip (" .?!")
    readings = [r for r in translate_ur_to_en_alternatives (urdu_text, URDU_ALTERNATIVE_READINGS + 1)
                if normal (r) != normal (first_reading) and not r.rstrip ().endswith ("?")]
    to_check = readings [:URDU_ALTERNATIVE_READINGS]
    if len (to_check) > 1 and claim_workers () > 1:
        # the readings are independent: their wikipedia waits overlap and they share the coreference cache. a pool of their
        # own, not the claims' pool: a claim waiting here would hold one of the claim workers and could starve its own readings.
        # the models still take turns behind MODEL_LOCK
        with ThreadPoolExecutor (max_workers = len (to_check)) as readings_pool:
            outcomes = list (readings_pool.map (_english_chain_for_reading, to_check))
    else:
        outcomes = [_english_chain_for_reading (reading) for reading in to_check]
    decided = [(reading,) + outcome for reading, outcome in zip (to_check, outcomes) if outcome is not None]
    verdicts = {item [1].verdict for item in decided}
    if len (verdicts) == 1:
        return decided [0]
    if len (verdicts) > 1:
        return "disagree"
    return None

def _timed (label, function, *args, **kwargs):
    # the result of function (*args, **kwargs); logs how long it took when it took a noticeable time, so a slow request
    # can be read stage by stage from the log
    started = time.time ()
    try:
        return function (*args, **kwargs)
    finally:
        elapsed = time.time () - started
        if elapsed >= 0.2:
            logging.getLogger ("factlens").info ("stage %s: %.1fs", label, elapsed)


@app.post ("/api/analyze", response_model = FullPipelineResponse)
def analyze_pipeline (payload: AnalyzeRequest):
    raw_text = payload.text.strip ()
    if len (raw_text) == 0:
        raise HTTPException (status_code = 400, detail = "Input text must not be empty.")
    if len (raw_text) > 50000:
        raise HTTPException (status_code = 413, detail = "Input text exceeds maximum allowed length.")

    # language detection and translation
    input_is_urdu = is_urdu (raw_text)
    if input_is_urdu:
        input_language = "ur"
        text_for_pipeline = _timed ("translate ur->en (input)", translate_ur_to_en, raw_text)
        original_text_en = text_for_pipeline
    else:
        input_language = "en"
        text_for_pipeline = raw_text
        original_text_en = None

    # 1. coreference resolution
    coreference_result = _timed ("coreference (input)", resolve, text_for_pipeline)
    resolved_full_text = coreference_result.resolved_text

    coreference_links = []
    if coreference_result.clusters:
        for cluster in coreference_result.clusters:
            if len (cluster) > 1:
                representative_word = max (cluster, key = len)
                for mention in cluster:
                    if mention.lower () != representative_word.lower ():
                        coreference_links.append (
                            CorefLink (
                                from_mention = mention,
                                to_mention = representative_word,
                            )
                        )

    # 2. extract claims
    raw_sentences = extract_claims (text_for_pipeline)
    classified_sentences = extract_claims (resolved_full_text)
    display_sentences = [raw_sentences [i].text if i < len (raw_sentences) else item.text for i, item in enumerate (classified_sentences)]

    # 2b. the claim model reads the whole input and returns its factual claims as standalone sentences; each claim is
    # placed under the sentence it came from. None (model off, missing or failed) keeps the rule-based decomposer
    llm_claims = _timed ("claim model", extract_claims_with_llm, text_for_pipeline)
    llm_by_sentence = assign_to_sentences (llm_claims, display_sentences) if llm_claims is not None else None
    decomposition_method = "llm" if llm_by_sentence is not None else "rules"

    # 3. retrieve evidence and verify claims
    sub_claims = []
    used_wikipedia_fallback = False
    sentence_index = 0
    def check_claim (atomic_claim, atomic_claims, raw_sentence_text, sentence_claims, is_coref_modified):
        # everything known about one claim: the evidence chain, the verdict and the result to show. returns
        # (SubClaimResult, whether wikipedia decided it). runs in a worker thread: it only reads shared state
        used_wikipedia = False
        top_passage = None
        evidence_ur_val = None
        evidence_ur_pending_val = False
        verification_result = None
        wikipedia_checked_val = False
        wikipedia_note_val = None
        related_val = []

        if input_is_urdu:
            urdu_passages = _timed ("urdu corpus retrieve", retrieve, raw_text, top_k = 1, lang = "ur")
            if len (urdu_passages) > 0 and urdu_passages [0].combined_score > 0.05:
                candidate_passage = urdu_passages [0]
                # use the offline translation when there is one, translate at runtime as last resort
                passage_en = get_stored_translation (candidate_passage.passage_id, "en")
                if passage_en is None:
                    passage_en = _timed ("translate ur->en (passage)", translate_ur_to_en, candidate_passage.text)
                passage_for_verify = RetrievedPassage (
                    text = passage_en,
                    source = candidate_passage.source,
                    bm25_score = candidate_passage.bm25_score,
                    embedding_score = candidate_passage.embedding_score,
                    combined_score = candidate_passage.combined_score,
                    passage_id = candidate_passage.passage_id,
                    title = candidate_passage.title,
                )
                v_result = _timed ("nli (urdu passage)", verify_claim, atomic_claim, passage_for_verify)
                v_result = _urdu_relevance_gate (v_result, atomic_claim, passage_en, input_is_urdu)
                v_result = _urdu_refutation_gate (v_result, atomic_claim, passage_en, input_is_urdu)
                if v_result.verdict != "Not Enough Evidence":
                    top_passage = candidate_passage
                    verification_result = v_result
                    evidence_ur_val = candidate_passage.text

        if top_passage is None:
            found_passages = _timed ("english corpus retrieve", retrieve, atomic_claim, top_k = 1)
            if len (found_passages) > 0:
                top_passage = found_passages [0]
                verification_result = _timed ("nli (english passage)", verify_claim, atomic_claim, top_passage)
                verification_result = _urdu_relevance_gate (verification_result, atomic_claim, top_passage.text, input_is_urdu)
                verification_result = _urdu_refutation_gate (verification_result, atomic_claim, top_passage.text, input_is_urdu)
            else:
                verification_result = verify_claim (atomic_claim, None)

            # native corpus was inconclusive: try urdu passages translated to english offline
            if verification_result.verdict == "Not Enough Evidence":
                translated_passages = _timed ("translated corpus retrieve", retrieve_translated, atomic_claim, top_k = 1)
                if len (translated_passages) > 0:
                    translated_result = verify_claim (atomic_claim, translated_passages [0])
                    translated_result = _urdu_relevance_gate (translated_result, atomic_claim, translated_passages [0].text, input_is_urdu)
                    translated_result = _urdu_refutation_gate (translated_result, atomic_claim, translated_passages [0].text, input_is_urdu)
                    if translated_result.verdict != "Not Enough Evidence":
                        top_passage = translated_passages [0]
                        verification_result = translated_result

            # still inconclusive after every corpus: optional wikipedia lookup as the last resort
            if verification_result.verdict == "Not Enough Evidence":
                wikipedia_result, wikipedia_passage = _timed ("wikipedia check", verify_with_wikipedia, atomic_claim)
                if wikipedia_passage is not None:
                    wikipedia_result = _urdu_relevance_gate (wikipedia_result, atomic_claim, _sentence_without_title (wikipedia_passage), input_is_urdu)
                if wikipedia_result is not None:
                    wikipedia_checked_val = True
                    wikipedia_note_val = wikipedia_result.reason
                if wikipedia_result is not None and wikipedia_result.verdict != "Not Enough Evidence":
                    top_passage = wikipedia_passage
                    verification_result = wikipedia_result
                    used_wikipedia = True
                elif wikipedia_result is not None:
                    # checked but undecided: say so, otherwise it looks like Wikipedia was never asked
                    verification_result = replace (verification_result, reason = verification_result.reason + " Wikipedia was also checked: " + wikipedia_result.reason)
                    related_val = [RelatedEvidence (text = text, source = source) for text, source in wikipedia_result.related]

            # one-claim urdu input still undecided: check the other likely readings of the urdu text
            if input_is_urdu and verification_result.verdict == "Not Enough Evidence" and len (classified_sentences) == 1 and len (atomic_claims) == 1:
                other = _timed ("other urdu readings", _decide_with_other_readings, raw_text, atomic_claim)
                if other == "disagree":
                    verification_result = replace (verification_result, reason = verification_result.reason + " Other readings of the Urdu text lead to different verdicts, so none is given.")
                elif other is not None:
                    reading, other_result, other_passage, from_wikipedia = other
                    verification_result = replace (other_result, reason = other_result.reason + ' (Decided using another reading of the Urdu text: "' + reading + '".)')
                    top_passage = other_passage
                    if from_wikipedia:
                        used_wikipedia = True

            # related information only makes sense next to a "not enough evidence" verdict
            if verification_result.verdict != "Not Enough Evidence":
                related_val = []

            # urdu evidence we already have is sent now; translating the rest takes about a second per
            # passage, so it is left to the client (/api/translate) and the verdict is not held back for it
            if input_is_urdu and verification_result.evidence_text is not None:
                evidence_ur_val = _stored_urdu_evidence (top_passage, verification_result.evidence_text)
                evidence_ur_pending_val = evidence_ur_val is None

        claim_display_text = atomic_claim
        resolved_value = None
        # a model claim is shown with the sentence as written and the claim as the resolved reading
        if is_coref_modified or (sentence_claims and atomic_claim.strip () != raw_sentence_text.strip ()):
            claim_display_text = raw_sentence_text
            resolved_value = atomic_claim

        bm25_value = None
        embedding_value = None
        if top_passage is not None:
            bm25_value = round (top_passage.bm25_score, 4)
            embedding_value = round (top_passage.embedding_score, 4)

        sub_text_ur = None
        verdict_ur_val = None
        status_ur_val = None
        reason_ur_val = None
        if input_is_urdu:
            # a one-sentence, one-claim urdu input is shown in the user's own words instead of a round trip
            if len (classified_sentences) == 1 and len (atomic_claims) == 1:
                sub_text_ur = raw_text.strip ()
            else:
                sub_text_ur = translate_en_to_ur (claim_display_text)
            verdict_ur_val = get_urdu_verdict (verification_result.verdict)
            status_ur_val = get_urdu_verdict ("Fact")
            reason_ur_val = get_urdu_reason (verification_result.reason)

        sub_result = (
            SubClaimResult (
                text = claim_display_text,
                text_ur = sub_text_ur,
                resolved_text = resolved_value,
                status = "Fact",
                status_ur = status_ur_val,
                verdict = verification_result.verdict,
                verdict_ur = verdict_ur_val,
                confidence = verification_result.confidence,
                evidence = verification_result.evidence_text,
                evidence_ur = evidence_ur_val,
                evidence_ur_pending = evidence_ur_pending_val,
                source = verification_result.evidence_source,
                reason = verification_result.reason,
                reason_ur = reason_ur_val,
                bm25_score = bm25_value,
                embedding_score = embedding_value,
                wikipedia_checked = wikipedia_checked_val,
                wikipedia_note = wikipedia_note_val,
                related_evidence = related_val,
            )
        )
        return sub_result, used_wikipedia

    # claims are checked at the same time (see app/concurrency.py); results are put back in input order
    pool = ThreadPoolExecutor (max_workers = claim_workers ())
    for classified_item in classified_sentences:
        raw_sentence_text = display_sentences [sentence_index]
        sentence_claims = llm_by_sentence [sentence_index] if llm_by_sentence is not None else None
        sentence_index = sentence_index + 1

        is_coref_modified = False
        if raw_sentence_text.strip () != classified_item.text.strip ():
            is_coref_modified = True

        # with the claim model, a sentence is checked when the model found claims in it; a "checkable" sentence it
        # found none in (a question or request such as "Can you settle this?") is not sent for checking
        is_checkable = classified_item.is_checkable
        category_label = getattr (classified_item, "category", "Non-Checkable")
        category_reason = classified_item.reason
        if sentence_claims is not None:
            if len (sentence_claims) > 0:
                is_checkable = True
            elif is_checkable:
                is_checkable = False
                category_label = "Non-Checkable"
                category_reason = NO_CLAIM_NOTE

        if not is_checkable:
            sub_text_ur = None
            status_ur_val = None
            reason_ur_val = None
            if input_is_urdu:
                # a one-sentence urdu input is shown in the user's own words instead of a round trip through english
                sub_text_ur = raw_text.strip () if len (classified_sentences) == 1 else translate_en_to_ur (raw_sentence_text)
                status_ur_val = get_urdu_verdict (category_label)
                reason_ur_val = get_urdu_reason (category_reason)
            sub_claims.append (
                SubClaimResult (
                    text = raw_sentence_text,
                    text_ur = sub_text_ur,
                    status = category_label,
                    status_ur = status_ur_val,
                    reason = category_reason,
                    reason_ur = reason_ur_val,
                )
            )
        else:
            atomic_claims = sentence_claims if sentence_claims else decompose (classified_item.text)
            for atomic_claim in atomic_claims:
                sub_claims.append (pool.submit (check_claim, atomic_claim, atomic_claims, raw_sentence_text, sentence_claims, is_coref_modified))

    # wait for the claims still being checked and put every result back in the order of the input
    try:
        for position, item in enumerate (sub_claims):
            if isinstance (item, Future):
                sub_claims [position], from_wikipedia = item.result ()
                used_wikipedia_fallback = used_wikipedia_fallback or from_wikipedia
    finally:
        pool.shutdown (wait = True, cancel_futures = True)

    # 4. aggregate verdict
    factual_claims = []
    opinion_claims = []
    for claim_item in sub_claims:
        if claim_item.status == "Fact":
            factual_claims.append (claim_item)
        elif claim_item.status == "Opinion":
            opinion_claims.append (claim_item)

    if len (factual_claims) == 0 and len (sub_claims) > 0:
        all_opinion = True
        overall_verdict = "Not Applicable"
        overall_confidence = None
    else:
        all_opinion = False
        supported_count = 0
        refuted_count = 0
        nee_count = 0
        confidence_scores = []

        for fact_claim in factual_claims:
            if fact_claim.verdict == "Supported":
                supported_count = supported_count + 1
            elif fact_claim.verdict == "Refuted":
                refuted_count = refuted_count + 1
            else:
                nee_count = nee_count + 1
            if fact_claim.confidence is not None:
                confidence_scores.append (fact_claim.confidence)

        total_claims = len (factual_claims)
        if supported_count == total_claims and total_claims > 0:
            overall_verdict = "Supported"
        elif refuted_count == total_claims and total_claims > 0:
            overall_verdict = "Refuted"
        elif nee_count == total_claims and total_claims > 0:
            overall_verdict = "Not Enough Evidence"
        else:
            overall_verdict = "Mixed"

        if len (confidence_scores) > 0:
            overall_confidence = int (sum (confidence_scores) / len (confidence_scores))
        else:
            overall_confidence = None

    overall_verdict_ur = None
    if input_is_urdu:
        overall_verdict_ur = get_urdu_verdict (overall_verdict)

    # 5. hate speech check
    lower_text = text_for_pipeline.lower ()
    hate_keywords = ["animals", "vermin", "parasites", "subhuman", "criminals", "should be thrown out", "sent back"]
    matched_words = []
    for word in hate_keywords:
        if word in lower_text:
            matched_words.append (word)

    if len (matched_words) > 0:
        hate_response = HateSpeechResponse (
            classification = "Hate",
            target = "Referenced demographic or group",
            cues = matched_words,
            reason = "Contains exclusionary or dehumanizing language generalizing about a group.",
        )
    else:
        hate_response = HateSpeechResponse (
            classification = "Normal",
            target = "None",
            cues = [],
            reason = "No targeted hate speech markers detected in the claim.",
        )

    return FullPipelineResponse (
        original_text = raw_text,
        original_text_en = original_text_en,
        language = input_language,
        fact_check = FactCheckResponse (
            overall_verdict = overall_verdict,
            overall_verdict_ur = overall_verdict_ur,
            overall_confidence = overall_confidence,
            all_opinion = all_opinion,
            language = input_language,
            used_retry = False,
            used_wikipedia_fallback = used_wikipedia_fallback,
            decomposition_method = decomposition_method,
            coref_resolutions = coreference_links,
            sub_claims = sub_claims,
        ),
        hate_speech = hate_response,
    )

class TranslateRequest (BaseModel):
    texts: list [str]
    source_lang: str = "en"
    target_lang: str = "ur"

class TranslateResponse (BaseModel):
    translations: list [str]

MAX_TRANSLATE_TEXTS = 20
MAX_TRANSLATE_CHARS = 3000

@app.post ("/api/translate", response_model = TranslateResponse)
def translate_endpoint (payload: TranslateRequest):
    # several texts translated in one batch: used by the client for urdu evidence that /api/analyze left pending
    if payload.source_lang not in ("en", "ur") or payload.target_lang not in ("en", "ur") or payload.source_lang == payload.target_lang:
        raise HTTPException (status_code = 400, detail = "source_lang and target_lang must be en and ur (different).")
    if len (payload.texts) > MAX_TRANSLATE_TEXTS:
        raise HTTPException (status_code = 400, detail = "At most " + str (MAX_TRANSLATE_TEXTS) + " texts per request.")
    if any (len (text) > MAX_TRANSLATE_CHARS for text in payload.texts):
        raise HTTPException (status_code = 400, detail = "Each text can be at most " + str (MAX_TRANSLATE_CHARS) + " characters.")
    return TranslateResponse (translations = translate_many (payload.texts, payload.source_lang, payload.target_lang))

class TranscribeRequest(BaseModel):
    audio_base64: Optional[str] = None
    language: Optional[str] = "auto"
    filename: Optional[str] = None

class TranscribeResponse(BaseModel):
    transcription: str
    detected_language: str
    confidence: float
    source: str

_WHISPER_MODEL = None

def _get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        try:
            import os
            from faster_whisper import WhisperModel
            
            # Prefer 'base' multilingual model (far superior Urdu token recognition and phonetic clarity)
            base_hub_dir = os.path.expanduser(r"~/.cache/huggingface/hub/models--Systran--faster-whisper-base/snapshots")
            tiny_hub_dir = os.path.expanduser(r"~/.cache/huggingface/hub/models--Systran--faster-whisper-tiny/snapshots")
            
            chosen_dir = None
            if os.path.isdir(base_hub_dir):
                snaps = [os.path.join(base_hub_dir, d) for d in os.listdir(base_hub_dir) if os.path.isdir(os.path.join(base_hub_dir, d))]
                if snaps and os.path.exists(os.path.join(snaps[0], "model.bin")):
                    chosen_dir = snaps[0]
            
            if not chosen_dir and os.path.isdir(tiny_hub_dir):
                snaps = [os.path.join(tiny_hub_dir, d) for d in os.listdir(tiny_hub_dir) if os.path.isdir(os.path.join(tiny_hub_dir, d))]
                if snaps and os.path.exists(os.path.join(snaps[0], "model.bin")):
                    chosen_dir = snaps[0]

            if chosen_dir:
                print(f"Loading faster-whisper from local snapshot: {chosen_dir}")
                _WHISPER_MODEL = WhisperModel(chosen_dir, device="cpu", compute_type="int8")
            else:
                _WHISPER_MODEL = WhisperModel("base", device="cpu", compute_type="int8")
                
            print("Faster-Whisper multilingual model loaded and ready!")
        except Exception as e:
            print("Whisper load warning:", e)
            _WHISPER_MODEL = None
    return _WHISPER_MODEL

@app.post("/api/transcribe", response_model=TranscribeResponse)
def transcribe_audio_endpoint(payload: TranscribeRequest):
    """
    Real Audio Speech-to-Text Transcription Service:
    Processes raw audio bytes from live microphone or uploaded audio files
    using the faster-whisper neural transcription model.
    """
    import base64
    import tempfile
    import os

    audio_data = payload.audio_base64
    if not audio_data:
        raise HTTPException(status_code=400, detail="No audio data provided.")

    model = _get_whisper_model()
    if model is None:
        raise HTTPException(status_code=500, detail="Whisper transcription engine unavailable on server.")

    # Write base64 audio to temp audio file
    raw_bytes = base64.b64decode(audio_data)
    suffix = ".wav"
    if payload.filename:
        _, ext = os.path.splitext(payload.filename)
        if ext:
            suffix = ext

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
        tmp_file.write(raw_bytes)
        tmp_path = tmp_file.name

    try:
        lang_arg = None
        initial_prompt = None
        if payload.language and payload.language not in ("auto", ""):
            lang_arg = payload.language.lower()
            if lang_arg.startswith("ur"):
                lang_arg = "ur"
                # Seed Urdu context to force Perso-Arabic Urdu script instead of Roman Urdu or hallucinated English
                initial_prompt = "پاکستان، تاریخ، سائنس، جغرافیہ، سیاست، صحت اور عمومی معلومات پر مبنی مستند بیانات۔"
            elif lang_arg.startswith("en"):
                lang_arg = "en"
                initial_prompt = "Scientific, historical, geographical, and fact-checking statements."

        # Highly robust decoding configuration:
        # - vad_filter: eliminates ambient silence/laptop fan noise preventing empty hallucination loops
        # - condition_on_previous_text=False: stops repetition loops ("Thank you so much... Donald Trump")
        # - temperature=0.0: strict greedy decoding
        # - repetition_penalty=1.2: penalizes cyclic repetitions
        segments, info = model.transcribe(
            tmp_path,
            language=lang_arg,
            initial_prompt=initial_prompt,
            beam_size=5,
            best_of=5,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500),
            condition_on_previous_text=False,
            repetition_penalty=1.2,
            temperature=0.0,
        )
        text_segments = [seg.text.strip() for seg in segments if seg.text.strip()]
        full_transcript = " ".join(text_segments).strip()

        return TranscribeResponse(
            transcription=full_transcript,
            detected_language=info.language or "en",
            confidence=round(float(info.language_probability or 0.95), 2),
            source="Faster-Whisper Neural Speech Engine"
        )
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass

WARMUP_SAMPLES = [
    "Paris is the capital of France.",
]
# an urdu sample loads indictrans2 (~2 GB) at startup: on a 6 GB gpu that pushes the english models into shared
# system memory and makes every request several times slower, so urdu models load on the first urdu request instead
WARMUP_URDU_SAMPLES = [
    "پیرس فرانس کا دارالحکومت ہے۔",
]

def _warm_up_urdu ():
    # FACTLENS_WARMUP_URDU=1 loads the urdu translators at startup too (for a gpu with room for them)
    return os.environ.get ("FACTLENS_WARMUP_URDU", "0") == "1"

@app.on_event ("startup")
def warm_up_models ():
    # models load lazily, so the first request used to take ~20 seconds: run one english claim through the whole
    # pipeline at startup instead (set FACTLENS_WARMUP=0 to skip, e.g. on a small server)
    if os.environ.get ("FACTLENS_WARMUP", "1") == "0":
        return
    samples = WARMUP_SAMPLES + (WARMUP_URDU_SAMPLES if _warm_up_urdu () else [])
    started = time.time ()
    # gpu memory is tight with the claim model: the coreference model (also used for wikipedia context) and the other
    # pipeline models load first, the claim model last. a model that loads into a nearly full gpu runs many times slower
    try:
        from app.coreference.resolver import _get_model as _load_coreference
        _load_coreference ()
    except Exception as exc:
        print ("warm-up skipped for coreference:", exc)
    claim_model_setting = os.environ.get ("FACTLENS_CLAIM_LLM")
    os.environ ["FACTLENS_CLAIM_LLM"] = "0"
    try:
        for sample in samples:
            try:
                analyze_pipeline (AnalyzeRequest (text = sample))
            except Exception as exc:
                print ("warm-up skipped for one sample:", exc)
    finally:
        if claim_model_setting is None:
            os.environ.pop ("FACTLENS_CLAIM_LLM", None)
        else:
            os.environ ["FACTLENS_CLAIM_LLM"] = claim_model_setting
    # a hosted claim model (openrouter) needs no loading and no gpu memory
    if uses_local_claim_model ():
        try:
            extract_claims_with_llm ("The Eiffel Tower is in Paris.")
        except Exception as exc:
            print ("warm-up skipped for the claim model:", exc)
    # english -> urdu (nllb) is only used to show evidence in urdu (/api/translate): it loads on the first such request
    # unless FACTLENS_WARMUP_URDU=1
    if _warm_up_urdu ():
        try:
            translate_many (["The warm-up sentence."], "en", "ur")
        except Exception as exc:
            print ("warm-up skipped for english -> urdu:", exc)
    print ("warm-up finished in " + str (round (time.time () - started, 1)) + "s")
