from dataclasses import replace
import os
import logging
import time
import json
import queue
import re
import threading
from concurrent.futures import Future, ThreadPoolExecutor

from app.concurrency import claim_workers
from app.llm_profile import submit as submit_in_context, map_in_context, wants_urdu_display, tries_other_readings
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.encoders import jsonable_encoder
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
from app.verification.verifier import verify_claim, evidence_relevance, strongest_sentence_contradiction, verify_coverage_headline
from app.online import search as online_search
from app.translation.translator import translate_many, translate_ur_to_en_alternatives
from app.decomposition.urdu_claims import urdu_claim_texts
from app.translation.nllb import split_sentences as split_original_sentences
from app.translation.translator import is_urdu, translate_ur_to_en, translate_en_to_ur, get_urdu_verdict, get_urdu_reason

# wikipedia asks automated clients to identify themselves: the project url is used unless FACTLENS_WIKI_CONTACT is set
# (FACTLENS_WIKIPEDIA=0 still switches the lookup off)
os.environ.setdefault ("FACTLENS_WIKI_CONTACT", "https://github.com/syedairhakazmi/FactLens")

def _prepare_runtime ():
    # on a cpu-only machine sentence-transformers leaves torch on the physical core count; on the laptop this project runs on
    # (4 cores / 8 threads) the nli model measured faster with the hyperthreads enabled. FACTLENS_TORCH_THREADS overrides it
    try:
        import torch
        if torch.cuda.is_available ():
            return
        try:
            threads = int (os.environ.get ("FACTLENS_TORCH_THREADS", 8))
        except ValueError:
            threads = 8
        torch.set_num_threads (max (1, threads))
    except Exception:
        pass

_prepare_runtime ()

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

from app.live.router import router as live_router
app.include_router (live_router)
from app.workspace_router import router as workspace_router
app.include_router (workspace_router)

def _load_all_models ():
    # load the models at startup instead of inside the first analysis, which otherwise spends its first ~2 minutes of the
    # progress bar on disk reads and tokenizers (the page shows "waiting for the server" until the first model is up)
    from app.claims.detector import _get_model as subjectivity_model, _get_nlp as claim_nlp
    from app.coreference.resolver import _get_model as coreference_model
    from app.retrieval.searcher import _get_embedding_model
    from app.verification.grounding import get_nlp as grounding_nlp
    from app.verification.verifier import _get_model as nli_model, _get_relevance_model
    started = time.perf_counter ()
    for name, load in (("spacy", claim_nlp), ("coreference", coreference_model), ("subjectivity", subjectivity_model),
                       ("embeddings", _get_embedding_model), ("nli", nli_model), ("relevance", _get_relevance_model),
                       ("grounding", grounding_nlp)):
        try:
            load ()
        except Exception as exc:
            logging.getLogger ("factlens").warning ("warm-up: %s model failed to load: %s", name, exc)
    logging.getLogger ("factlens").info ("warm-up finished in %.1fs", time.perf_counter () - started)

@app.on_event ("startup")
def _warm_up_models ():
    threading.Thread (target = _load_all_models, name = "model-warmup", daemon = True).start ()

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
    # baseline: the existing evidence chain only. enhanced: the same chain, plus the optional online services for
    # claims that stay Not Enough Evidence. online evidence is shown as context and never decides a verdict.
    mode: str = "baseline"

RETRIEVAL_MODES = ("baseline", "enhanced")

def _checked_mode (mode):
    if mode not in RETRIEVAL_MODES:
        raise HTTPException (status_code = 400, detail = "mode must be 'baseline' or 'enhanced'.")
    return mode

class CorefLink (BaseModel):
    from_mention: str
    to_mention: str

class RelatedEvidence (BaseModel):
    text: str
    source: str

class EvidenceConflict (BaseModel):
    verdict: str
    confidence: Optional [int] = None
    evidence: str
    source: str
    source_title: Optional [str] = None
    source_id: Optional [str] = None

class OnlineEvidence (BaseModel):
    # one online item: a prior fact-check (kind fact_check) or discovered coverage (kind coverage). both carry metadata
    # and a link only; neither is a passage the NLI model judged.
    kind: str
    title: str
    url: Optional [str] = None
    publisher: Optional [str] = None
    rating: Optional [str] = None
    date: Optional [str] = None
    language: Optional [str] = None
    country: Optional [str] = None
    note: Optional [str] = None

class SubClaimResult (BaseModel):
    text: str
    text_ur: Optional [str] = None
    # the sentence of the user's own text (urdu script, roman urdu, english, as written) this claim came from; None for english input
    source_text: Optional [str] = None
    resolved_text: Optional [str] = None
    status: str
    status_ur: Optional [str] = None
    verdict: Optional [str] = None
    verdict_ur: Optional [str] = None
    confidence: Optional [int] = None
    evidence: Optional [str] = None
    evidence_ur: Optional [str] = None
    source: Optional [str] = None
    source_title: Optional [str] = None
    source_id: Optional [str] = None
    reason: Optional [str] = None
    reason_ur: Optional [str] = None
    # past-tense claim read against a present-tense record: what the verdict means for something that may have changed
    tense_note: Optional [str] = None
    bm25_score: Optional [float] = None
    embedding_score: Optional [float] = None
    wikipedia_checked: bool = False
    wikipedia_note: Optional [str] = None
    # true when the urdu evidence was not ready in time: the client fetches it from /api/translate (evidence -> ur)
    evidence_ur_pending: bool = False
    # not enough evidence: wikipedia sentences about the claim's subject that do not settle the claim (shown as related information)
    related_evidence: List [RelatedEvidence] = []
    # additional local passages whose NLI decision disagrees with this claim's verdict, when found
    evidence_conflicts: List [EvidenceConflict] = []
    # enhanced mode only: what the online services found for this claim, and how they answered (empty for baseline)
    online_checked: bool = False
    online_services: List [str] = []
    online_evidence: List [OnlineEvidence] = []
    online_errors: List [str] = []
    online_elapsed_ms: Optional [int] = None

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
    # which retrieval mode ran, and what the online services did (enhanced mode only)
    mode: str = "baseline"
    used_online_retrieval: bool = False
    online_services: List [str] = []
    online_errors: List [str] = []
    # wall time of the whole analysis, for comparing the two modes on the same claim
    analysis_time_ms: Optional [int] = None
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

# articles and tense/aspect markers carry no fact of their own, so the same assertion in another tense shares a key
# ("Paris is in France" and "Paris was in France"); "not" and every other word stay, so different facts never collide
_FACT_KEY_WORDS = {"a", "an", "the", "is", "was", "are", "were", "be", "been", "am",
                   "do", "does", "did", "has", "have", "had"}

def _fact_key (claim):
    # the claim's words, sorted, without articles and tense markers; None when no content word is left
    words = re.findall (r"[^\W_]+", (claim or "").casefold ())
    kept = sorted (word for word in words if word not in _FACT_KEY_WORDS)
    return " ".join (kept) or None

# copula forms, enough to see whether a statement is about the present or about the past
_PAST_COPULAS = {"was", "were"}
_PRESENT_COPULAS = {"is", "are", "am"}

def _copula_tense (text):
    words = set (re.findall (r"[a-z']+", (text or "").casefold ()))
    if words & _PAST_COPULAS:
        return "past"
    if words & _PRESENT_COPULAS:
        return "present"
    return None

def _tense_note (claim_text, evidence_text, verdict):
    # something said in the past can have been true then and no longer be true, or have been true and still be. the
    # verdict compares the statement with the record as it is; this says what the tense means for the result
    if _copula_tense (claim_text) != "past" or _copula_tense (evidence_text) != "present":
        return None
    if verdict == "Supported":
        return "The claim is in the past tense and the evidence states it in the present: it was, and still is, the case."
    if verdict == "Refuted":
        return "The claim is in the past tense while the evidence describes the present: it may have been true earlier and no longer hold."
    return "The claim is in the past tense while the evidence describes the present, so the evidence does not settle whether it was true earlier."

def _repeat_result (original, text, text_ur, source_text, resolved_text, first_claim_number):
    # a later claim that states the same fact: its own wording, the checks of the first occurrence
    repeat = original.model_copy (deep = True)
    repeat.text = text
    repeat.text_ur = text_ur
    repeat.source_text = source_text
    repeat.resolved_text = resolved_text
    repeat.tense_note = _tense_note (resolved_text or text, repeat.evidence or "", repeat.verdict)
    if not is_urdu (text):
        repeat.reason = (original.reason or "").rstrip () + " Same fact as Claim " + str (first_claim_number) + ", already checked."
    return repeat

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
            outcomes = list (map_in_context (readings_pool, _english_chain_for_reading, to_check))
    else:
        outcomes = [_english_chain_for_reading (reading) for reading in to_check]
    decided = [(reading,) + outcome for reading, outcome in zip (to_check, outcomes) if outcome is not None]
    verdicts = {item [1].verdict for item in decided}
    if len (verdicts) == 1:
        return decided [0]
    if len (verdicts) > 1:
        return "disagree"
    return None

# when no corpus decides a claim on the first pass, every corpus is searched again with this many passages (the best one was already tried)
RETRY_TOP_K = 3

def _native_urdu_query (input_is_urdu, source_text, raw_text, claim_urdu = None):
    # the text searched natively in the urdu corpus: the claim's own urdu words (the clause of the sentence it came from) when
    # there are some, else the claim's sentence when it is written in urdu script, else None (english and roman urdu sentences
    # are searched through the english claim)
    if not input_is_urdu:
        return None
    if claim_urdu:
        return claim_urdu
    if source_text:
        return source_text if is_urdu (source_text) else None
    return raw_text if is_urdu (raw_text) else None

def _word_set (text):
    return {word for word in re.findall (r"\w+", text.casefold ()) if len (word) > 2}

def _align_sources (raw_text, english_sentences):
    # for each english sentence of the translated text, the sentence of the user's original text it came from (same length as
    # english_sentences; None where unknown). the translation merges and splits sentences, so when the counts differ each original
    # sentence is translated on its own and matched to the english sentence it shares the most words with
    try:
        originals = split_original_sentences (raw_text)
        if len (originals) == 0 or len (english_sentences) == 0:
            return [None for _ in english_sentences]
        if len (originals) == len (english_sentences):
            return originals
        translated = translate_many (originals, "ur", "en")
        original_words = [_word_set (text) for text in translated]
        aligned = []
        for sentence in english_sentences:
            words = _word_set (sentence)
            best, best_score = None, 0.0
            for index, other in enumerate (original_words):
                union = len (words | other)
                score = len (words & other) / union if union > 0 else 0.0
                if score > best_score:
                    best, best_score = index, score
            aligned.append (originals [best] if best is not None else None)
        return aligned
    except Exception:
        logging.getLogger ("factlens").exception ("aligning the original sentences failed")
        return [None for _ in english_sentences]

def _converted_from (source_text, english_sentence):
    # the user's own words when the sentence was not written in urdu script and is not the english it was read as (roman urdu, or
    # any other language): its claims are shown in english, with this as the note of where they came from. None for urdu and
    # english sentences. compared with the whole english sentence, not with one claim of it
    if not source_text or is_urdu (source_text):
        return None
    source_words = _word_set (source_text)
    english_words = _word_set (english_sentence or "")
    union = len (source_words | english_words)
    if union == 0 or len (source_words & english_words) / union >= 0.6:
        return None
    return source_text.strip ()

def _chunk_of (english_claim, english_sentence):
    # the english sentence a claim is only a part of ("chunk from"), None when the claim is the whole sentence
    def plain (text):
        return re.sub (r"\s+", " ", (text or "").casefold ()).strip (" .?!")
    if plain (english_claim) == plain (english_sentence):
        return None
    return (english_sentence or "").strip () or None

def _claim_chain (native):
    # the evidence sources tried for a claim, in order (the case file shows exactly this list)
    if native:
        return ["urdu_corpus", "translated_corpus", "translate_to_english", "english_corpus", "retry", "wikipedia"]
    return ["english_corpus", "translated_corpus", "translate_to_urdu", "urdu_corpus", "retry", "wikipedia"]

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

# the comparison view sends the same text twice (baseline, then enhanced). a finished result is kept and the second
# request reuses it: the local verdicts are never recomputed, so both modes agree on everything the local checks decided.
# enhanced then runs the online step on the stored claims, and a clear published fact-check rating may change a verdict.
_CACHED_RESULT_LIMIT = 4
_CACHED_RESULTS = {}
_CACHED_RESULTS_LOCK = threading.Lock ()

# a published fact-check rating decides a claim only when it is unambiguous. a caveated rating (mostly true, half true,
# misleading, unsupported...) never does, and neither does bare coverage (gdelt).
_FACT_CHECK_REFUTED = ("false", "untrue", "not true", "incorrect", "inaccurate", "wrong", "pants on fire", "fake", "hoax", "fabricated")
_FACT_CHECK_SUPPORTED = ("true", "correct", "accurate")
_FACT_CHECK_CAVEATED = ("mostly", "half", "partly", "partially", "mixed", "mixture", "misleading", "unsupported", "unproven",
                        "no evidence", "satire", "outdated", "exaggerat", "distort", "misrepresent")
_FACT_CHECK_CONFIDENCE = 85

def _aggregate (sub_claims):
    # the overall verdict from the per-claim results (one rule for a fresh run and for a reused one)
    factual_claims = []
    for claim_item in sub_claims:
        if claim_item.status == "Fact":
            factual_claims.append (claim_item)
    if len (factual_claims) == 0 and len (sub_claims) > 0:
        return "Not Applicable", None, True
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

    overall_confidence = None
    if len (confidence_scores) > 0:
        overall_confidence = int (sum (confidence_scores) / len (confidence_scores))
    return overall_verdict, overall_confidence, False

def _decisive_fact_check (items):
    # the first published fact-check whose rating is unambiguous, as (item, verdict); None otherwise
    for item in items:
        if item.kind != "fact_check":
            continue
        rating = (item.rating or "").strip ().lower ()
        if not rating or any (word in rating for word in _FACT_CHECK_CAVEATED):
            continue
        if any (word in rating for word in _FACT_CHECK_REFUTED):
            return item, "Refuted"
        if any (word in rating for word in _FACT_CHECK_SUPPORTED):
            return item, "Supported"
    return None

def _decisive_coverage_signal (claim_text, items):
    # GDELT headlines can make only a provisional change. Require two independent publishers to agree and abstain
    # when one publisher's headlines conflict or the title is irrelevant or neutral under the NLI model.
    publisher_votes = {}
    for item in items:
        if item.kind != "coverage" or not item.publisher:
            continue
        decision = verify_coverage_headline (claim_text, item.title)
        if decision is None:
            continue
        verdict, confidence = decision
        publisher = item.publisher.strip ().lower ()
        publisher_votes.setdefault (publisher, []).append ((item, verdict, confidence))

    decisive = []
    for votes in publisher_votes.values ():
        verdicts = {vote [1] for vote in votes}
        if len (verdicts) == 1:
            decisive.append (max (votes, key = lambda vote: vote [2]))
    if len (decisive) < 2 or len ({vote [1] for vote in decisive}) != 1:
        return None
    return decisive

def _apply_online_decision (claim_item, claim_is_urdu, claim_text = None):
    # A clear published rating may change a verdict. Otherwise, two independent, strongly aligned GDELT headlines
    # can provide a provisional change; the linked article text is never represented as reviewed.
    decisive = _decisive_fact_check (claim_item.online_evidence)
    if decisive is not None:
        item, verdict = decisive
        if claim_item.verdict == verdict:
            return
        evidence = item.title + (f' | published rating: "{item.rating}"' if item.rating else "")
        source = "Google Fact Check"
        source_title = item.title
        confidence = _FACT_CHECK_CONFIDENCE
        reason = 'Verdict changed based on a clear published fact check by ' + (item.publisher or "an external fact checker") + ' with rating "' + (item.rating or "") + '".'
    else:
        coverage_votes = _decisive_coverage_signal (claim_text or claim_item.text, claim_item.online_evidence)
        if not coverage_votes:
            return
        items = [vote [0] for vote in coverage_votes]
        verdict = coverage_votes [0] [1]
        if claim_item.verdict == verdict:
            return
        publishers = ", ".join (item.publisher or "publisher" for item in items)
        headlines = " | ".join (item.title for item in items)
        confidence = min (85, max (60, round (sum (vote [2] for vote in coverage_votes) / len (coverage_votes))))
        evidence = "GDELT headline evidence: " + headlines
        source = "GDELT provisional headline signal"
        source_title = items [0].title
        reason = (
            "Provisional verdict changed to " + verdict + " based on strongly matching headlines from " + publishers + ". "
            "FactLens compared the headline text with the claim, but did not analyze the full articles. "
            "Open the linked publisher pages to review the complete reporting before relying on this result."
        )

    claim_item.verdict = verdict
    if claim_item.verdict_ur is not None:
        claim_item.verdict_ur = get_urdu_verdict (verdict)
    claim_item.confidence = confidence
    claim_item.evidence = evidence
    claim_item.evidence_ur = None
    claim_item.evidence_ur_pending = bool (claim_is_urdu)
    claim_item.tense_note = None
    claim_item.source = source
    claim_item.source_title = source_title
    claim_item.source_id = None
    claim_item.bm25_score = None
    claim_item.embedding_score = None
    claim_item.related_evidence = []
    # These passages were judged against the local corpus result. If a published
    # fact check changes that result, retain only passages that still oppose it.
    claim_item.evidence_conflicts = [
        passage for passage in (claim_item.evidence_conflicts or [])
        if passage.verdict != verdict
    ]
    claim_item.reason = reason
    if claim_item.reason_ur is not None:
        claim_item.reason_ur = get_urdu_reason (claim_item.reason)

def _cached_result (text):
    # a deep copy of the stored result, so the caller can change it (mode, timings, online fields) without touching the entry
    with _CACHED_RESULTS_LOCK:
        entry = _CACHED_RESULTS.get (text)
    if entry is None:
        return None
    return entry [0].model_copy (deep = True), dict (entry [1])

def _store_result (text, response, online_inputs, local_claims):
    # stored with the local verdicts and without anything the mode adds (online fields), so either mode can reuse it
    local = response.model_copy (deep = True)
    fact_check = local.fact_check
    fact_check.sub_claims = [claim_item.model_copy (deep = True) for claim_item in local_claims]
    overall_verdict, overall_confidence, all_opinion = _aggregate (fact_check.sub_claims)
    fact_check.overall_verdict = overall_verdict
    fact_check.overall_confidence = overall_confidence
    fact_check.all_opinion = all_opinion
    fact_check.overall_verdict_ur = get_urdu_verdict (overall_verdict) if fact_check.language == "ur" else None
    fact_check.mode = "baseline"
    fact_check.used_online_retrieval = False
    fact_check.online_services = []
    fact_check.online_errors = []
    for claim_item in fact_check.sub_claims:
        claim_item.online_checked = False
        claim_item.online_services = []
        claim_item.online_evidence = []
        claim_item.online_errors = []
        claim_item.online_elapsed_ms = None
    with _CACHED_RESULTS_LOCK:
        if text not in _CACHED_RESULTS and len (_CACHED_RESULTS) >= _CACHED_RESULT_LIMIT:
            _CACHED_RESULTS.pop (next (iter (_CACHED_RESULTS)))
        _CACHED_RESULTS [text] = (local, dict (online_inputs))

def _add_online_context (fact_check, online_inputs):
    # the enhanced half of a reused result: ask the online services about every checked claim, and let a clear published
    # rating change the verdict (the stored copy keeps the local one)
    for claim_id, claim_item in enumerate (fact_check.sub_claims):
        entry = online_inputs.get (claim_id)
        if entry is None or claim_item.status != "Fact":
            continue
        atomic_claim, claim_is_urdu = entry
        try:
            online_result = online_search.search_online (atomic_claim, is_urdu = claim_is_urdu)
        except Exception as exc:
            online_result = {"checked": False, "services": [], "items": [], "errors": ["Online retrieval failed: " + type (exc).__name__], "elapsed_ms": 0}
        claim_item.online_checked = bool (online_result.get ("checked"))
        claim_item.online_services = list (online_result.get ("services") or [])
        claim_item.online_errors = list (online_result.get ("errors") or [])
        claim_item.online_elapsed_ms = online_result.get ("elapsed_ms")
        claim_item.online_evidence = [OnlineEvidence (**item) for item in online_result.get ("items", [])]
        _apply_online_decision (claim_item, claim_is_urdu, atomic_claim)
    fact_check.used_online_retrieval = any (claim_item.online_checked for claim_item in fact_check.sub_claims)
    online_services = []
    online_errors = []
    for claim_item in fact_check.sub_claims:
        for name in claim_item.online_services:
            if name not in online_services:
                online_services.append (name)
        for message in claim_item.online_errors:
            if message not in online_errors:
                online_errors.append (message)
    fact_check.online_services = online_services
    fact_check.online_errors = online_errors
    overall_verdict, overall_confidence, all_opinion = _aggregate (fact_check.sub_claims)
    fact_check.overall_verdict = overall_verdict
    fact_check.overall_confidence = overall_confidence
    fact_check.all_opinion = all_opinion
    fact_check.overall_verdict_ur = get_urdu_verdict (overall_verdict) if fact_check.language == "ur" else None


@app.post ("/api/analyze", response_model = FullPipelineResponse)
def analyze_pipeline (payload: AnalyzeRequest):
    return _run_analysis (payload.text, None, _checked_mode (payload.mode))

def _run_analysis (text, emit = None, mode = "baseline"):
    # the whole pipeline. emit (event dict) is called as the work moves along (stages, claims, each evidence source tried)
    # so /api/analyze/stream can show it live; with emit = None nothing is reported and the result is the same.
    # mode "enhanced" adds the optional online services after wikipedia, for claims that are still undecided.
    analysis_started = time.perf_counter ()
    enhanced = mode == "enhanced"

    def note (event, **data):
        if emit is not None:
            emit ({"event": event, **data})

    raw_text = text.strip ()
    if len (raw_text) == 0:
        raise HTTPException (status_code = 400, detail = "Input text must not be empty.")
    if len (raw_text) > 50000:
        raise HTTPException (status_code = 413, detail = "Input text exceeds maximum allowed length.")

    cached = _cached_result (raw_text)
    if cached is not None:
        # this text was already analysed: the local checks gave their verdicts then, so reuse them verbatim
        response, online_inputs = cached
        fact_check = response.fact_check
        note ("language", language = fact_check.language)
        if enhanced:
            _add_online_context (fact_check, online_inputs)
        fact_check.mode = mode
        fact_check.analysis_time_ms = int (round ((time.perf_counter () - analysis_started) * 1000))
        note ("stage", stage = "report", state = "start")
        return response

    # language detection and translation
    input_is_urdu = is_urdu (raw_text)
    if input_is_urdu:
        input_language = "ur"
        note ("language", language = "ur")
        note ("stage", stage = "translate", state = "start")
        text_for_pipeline = _timed ("translate ur->en (input)", translate_ur_to_en, raw_text)
        original_text_en = text_for_pipeline
        note ("stage", stage = "translate", state = "done", detail = text_for_pipeline)
    else:
        input_language = "en"
        note ("language", language = "en")
        text_for_pipeline = raw_text
        original_text_en = None

    # 1. coreference resolution
    note ("stage", stage = "coref", state = "start")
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

    note ("stage", stage = "coref", state = "done", count = len ([1 for cluster in (coreference_result.clusters or []) if len (cluster) > 1]))

    # 2. extract claims
    note ("stage", stage = "claims", state = "start")
    raw_sentences = extract_claims (text_for_pipeline)
    classified_sentences = extract_claims (resolved_full_text)
    display_sentences = []
    for i, item in enumerate (classified_sentences):
        # a hedge-stripped sentence is shown as the user wrote it, with the checked statement as its resolved reading
        display_sentences.append (((getattr (raw_sentences [i], "raw_text", None) or raw_sentences [i].text)) if i < len (raw_sentences) else item.text)

    # the user's own sentence behind each sentence of the english text (urdu input only)
    source_by_sentence = _timed ("align original sentences", _align_sources, raw_text, display_sentences) if input_is_urdu else [None for _ in display_sentences]
    note ("sentences", items = [{"original": original, "english": english} for original, english in zip (source_by_sentence, display_sentences)])

    # 2b. the claim model reads the whole input and returns its factual claims as standalone sentences; each claim is
    # placed under the sentence it came from. None (model off, missing or failed) keeps the rule-based decomposer
    llm_claims = _timed ("claim model", extract_claims_with_llm, text_for_pipeline)
    llm_by_sentence = assign_to_sentences (llm_claims, display_sentences) if llm_claims is not None else None
    decomposition_method = "llm" if llm_by_sentence is not None else "rules"
    note ("stage", stage = "claims", state = "done", method = decomposition_method)

    # 3. retrieve evidence and verify claims
    sub_claims = []
    # the first claim that states each fact: a later claim with the same key reuses its result instead of checking again
    checked_facts = {}
    repeat_shells = []
    used_wikipedia_fallback = False
    sentence_index = 0
    # per claim id: what the online step needs (the english claim, whether it was written in urdu script), for reuse by the
    # other mode of a comparison
    online_inputs = {}
    def check_claim (atomic_claim, atomic_claims, raw_sentence_text, sentence_claims, is_coref_modified, claim_id, source_text, claim_urdu):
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
        online_checked_val = False
        online_services_val = []
        online_items_val = []
        online_errors_val = []
        online_elapsed_val = None

        def step (source, state, **data):
            # one evidence source tried for this claim: state is checking, hit (it decided the claim) or miss
            note ("step", id = claim_id, source = source, state = state, **data)

        # the claim's own sentence as the user wrote it (urdu stays urdu, english stays english). a sentence in urdu script is
        # searched natively in the urdu corpus first; english and roman urdu are searched through the english claim
        native_query = _native_urdu_query (input_is_urdu, source_text, raw_text, claim_urdu)
        decided_natively = False
        # only a claim the user wrote in urdu script is an urdu claim (shown and answered in urdu, checked with the urdu gates);
        # english and roman urdu sentences of the same text stay english
        claim_is_urdu = input_is_urdu and (source_text is None or is_urdu (source_text))

        def judged (passage, gate_text, label):
            # the verdict of the claim against one passage, with the urdu relevance and refutation checks
            result = _timed (label, verify_claim, atomic_claim, passage)
            result = _urdu_relevance_gate (result, atomic_claim, gate_text, claim_is_urdu)
            return _urdu_refutation_gate (result, atomic_claim, gate_text, claim_is_urdu)

        # each corpus search returns (passage, result) for the first passage that decides the claim, else None. top_k passages are
        # looked at, the first `skip` of them (already tried by an earlier pass) are passed over
        # the claim as searched in the urdu corpus: its own urdu words, or (for english and roman urdu claims) its translation into
        # urdu, made by the translate_to_urdu step
        urdu_query = [native_query]

        def corpus_urdu (top_k, skip):
            if urdu_query [0] is None:
                return None
            for candidate in _timed ("urdu corpus retrieve", retrieve, urdu_query [0], top_k = top_k, lang = "ur") [skip:]:
                if candidate.combined_score <= 0.05:
                    continue
                # use the offline translation when there is one, translate at runtime as last resort
                passage_en = get_stored_translation (candidate.passage_id, "en")
                if passage_en is None:
                    passage_en = _timed ("translate ur->en (passage)", translate_ur_to_en, candidate.text)
                passage_for_verify = RetrievedPassage (
                    text = passage_en,
                    source = candidate.source,
                    bm25_score = candidate.bm25_score,
                    embedding_score = candidate.embedding_score,
                    combined_score = candidate.combined_score,
                    passage_id = candidate.passage_id,
                    title = candidate.title,
                )
                outcome = judged (passage_for_verify, passage_en, "nli (urdu passage)")
                if outcome.verdict != "Not Enough Evidence":
                    return candidate, outcome
            return None

        def corpus_translated (top_k, skip):
            # the english text searched in the urdu corpus (through the offline english translations of its passages)
            for passage in _timed ("translated corpus retrieve", retrieve_translated, atomic_claim, top_k = top_k) [skip:]:
                outcome = judged (passage, passage.text, "nli (translated passage)")
                if outcome.verdict != "Not Enough Evidence":
                    return passage, outcome
            return None

        best_english = []
        def corpus_english (top_k, skip):
            for position, passage in enumerate (_timed ("english corpus retrieve", retrieve, atomic_claim, top_k = top_k) [skip:]):
                outcome = judged (passage, passage.text, "nli (english passage)")
                if skip == 0 and position == 0:
                    # shown as the evidence when nothing decides the claim
                    best_english.append ((passage, outcome))
                if outcome.verdict != "Not Enough Evidence":
                    return passage, outcome
            return None

        def translate_to_english (top_k, skip):
            # the english reading of an urdu claim was made before the search (it is the claim shown next to the urdu); this step
            # only marks where the english sources start
            return None

        def translate_to_urdu (top_k, skip):
            # an english or roman urdu claim, put into urdu, is searched in the urdu corpus as the last corpus step
            translated = _timed ("translate en->ur (claim)", translate_en_to_ur, atomic_claim)
            if translated and is_urdu (translated):
                urdu_query [0] = translated
                step ("translate_to_urdu", "done", detail = translated)
            return None

        # urdu: urdu corpus -> the english text in the urdu corpus -> (urdu claim in english) -> english corpus.
        # english: english corpus -> the urdu corpus through its english translations -> (claim in urdu) -> urdu corpus.
        # then every corpus again, then wikipedia
        functions = {"urdu_corpus": corpus_urdu, "translated_corpus": corpus_translated, "english_corpus": corpus_english,
                     "translate_to_english": translate_to_english, "translate_to_urdu": translate_to_urdu}
        translate_steps = ("translate_to_english", "translate_to_urdu")
        corpus_order = [(source, functions [source]) for source in _claim_chain (native_query is not None) if source in functions]
        outcome = None
        outcome_source = None
        for source, function in corpus_order:
            if source in translate_steps:
                step (source, "checking")
                function (1, 0)
                step (source, "done")
                continue
            step (source, "checking")
            outcome = function (1, 0)
            step (source, "hit" if outcome is not None else "miss", verdict = outcome [1].verdict if outcome is not None else None)
            if outcome is not None:
                outcome_source = source
                break

        # nothing decided: retry every corpus again, now with the next-best passages
        if outcome is None:
            step ("retry", "checking")
            for source, function in corpus_order:
                if source in translate_steps:
                    continue
                outcome = function (RETRY_TOP_K, 1)
                if outcome is not None:
                    outcome_source = "retry"
                    break
            step ("retry", "hit" if outcome is not None else "miss", verdict = outcome [1].verdict if outcome is not None else None)

        if outcome is not None:
            top_passage, verification_result = outcome
            if outcome_source == "urdu_corpus" and claim_is_urdu:
                decided_natively = True
                evidence_ur_val = top_passage.text
        elif len (best_english) > 0:
            top_passage, verification_result = best_english [0]
        else:
            verification_result = verify_claim (atomic_claim, None)

        # still inconclusive after every corpus: optional wikipedia lookup as the last resort
        if verification_result.verdict == "Not Enough Evidence":
            step ("wikipedia", "checking")
            wikipedia_result, wikipedia_passage = _timed ("wikipedia check", verify_with_wikipedia, atomic_claim)
            if wikipedia_passage is not None:
                wikipedia_result = _urdu_relevance_gate (wikipedia_result, atomic_claim, _sentence_without_title (wikipedia_passage), claim_is_urdu)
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
            step ("wikipedia", "miss" if verification_result.verdict == "Not Enough Evidence" else "hit", verdict = verification_result.verdict)

        # one-claim urdu input still undecided: check the other likely readings of the urdu text (each reading also tries wikipedia)
        if native_query is not None and verification_result.verdict == "Not Enough Evidence" and len (classified_sentences) == 1 and len (atomic_claims) == 1 and tries_other_readings ():
            step ("other_readings", "checking")
            other = _timed ("other urdu readings", _decide_with_other_readings, native_query, atomic_claim)
            step ("other_readings", "miss" if (other is None or other == "disagree") else "hit")
            if other == "disagree":
                verification_result = replace (verification_result, reason = verification_result.reason + " Other readings of the Urdu text lead to different verdicts, so none is given.")
            elif other is not None:
                reading, other_result, other_passage, from_wikipedia = other
                verification_result = replace (other_result, reason = other_result.reason + ' (Decided using another reading of the Urdu text: "' + reading + '".)')
                top_passage = other_passage
                if from_wikipedia:
                    used_wikipedia = True

        # enhanced mode: ask the online services about every checked claim. they return discovery metadata and published
        # fact-check ratings; a clear rating can change the verdict (see _apply_online_decision), anything else is context.
        if enhanced:
            step ("online", "checking")
            try:
                online_result = online_search.search_online (atomic_claim, is_urdu = claim_is_urdu)
            except Exception as exc:
                online_result = {"checked": False, "services": [], "items": [], "errors": ["Online retrieval failed: " + type (exc).__name__], "elapsed_ms": 0}
            online_checked_val = bool (online_result.get ("checked"))
            online_services_val = list (online_result.get ("services") or [])
            online_errors_val = list (online_result.get ("errors") or [])
            online_elapsed_val = online_result.get ("elapsed_ms")
            online_items_val = [OnlineEvidence (**item) for item in online_result.get ("items", [])]
            step ("online", "hit" if online_items_val else "miss", count = len (online_items_val),
                  services = online_services_val, elapsed_ms = online_elapsed_val)

        # related information only makes sense next to a "not enough evidence" verdict
        if verification_result.verdict != "Not Enough Evidence":
            related_val = []

        # urdu evidence we already have is sent now; translating the rest takes about a second per passage, so it is left to
        # the client (/api/translate) and the verdict is not held back for it
        if claim_is_urdu and not decided_natively and verification_result.evidence_text is not None:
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
            # an urdu claim is shown in the user's own words (its clause of the sentence) instead of a round trip through english;
            # an english or roman urdu claim has no urdu text
            if claim_urdu:
                sub_text_ur = claim_urdu
            elif not claim_is_urdu:
                sub_text_ur = None
            elif len (classified_sentences) == 1 and len (atomic_claims) == 1:
                sub_text_ur = raw_text.strip ()
            else:
                sub_text_ur = translate_en_to_ur (claim_display_text) if wants_urdu_display () else None
            verdict_ur_val = get_urdu_verdict (verification_result.verdict)
            status_ur_val = get_urdu_verdict ("Fact")
            reason_ur_val = get_urdu_reason (verification_result.reason)

        # after the verdict is set, inspect a small set of other retrieved local passages for a
        # genuinely opposite NLI decision. These passages are explanatory only and never replace it.
        evidence_conflicts_val = []
        decisive_verdicts = ("Supported", "Refuted")
        try:
            alternate_passages = list (retrieve (atomic_claim, top_k = 3) or [])
            alternate_passages.extend (retrieve_translated (atomic_claim, top_k = 3) or [])
            # Native Urdu retrieval can add a genuinely different corpus record when its stored
            # English rendering is available. Avoid runtime translation just for this panel.
            if native_query is not None:
                for native_passage in retrieve (native_query, top_k = 3, lang = "ur") or []:
                    translated_text = get_stored_translation (native_passage.passage_id, "en")
                    if translated_text:
                        alternate_passages.append (RetrievedPassage (
                            text = translated_text,
                            source = native_passage.source,
                            bm25_score = native_passage.bm25_score,
                            embedding_score = native_passage.embedding_score,
                            combined_score = native_passage.combined_score,
                            passage_id = native_passage.passage_id,
                            title = native_passage.title,
                            original_text = native_passage.text,
                        ))

            seen_passages = set ()
            unique_alternates = []
            primary_text = (getattr (top_passage, "text", "") or "").strip ().casefold()
            primary_id = getattr (top_passage, "passage_id", "") if top_passage is not None else ""
            for passage in alternate_passages:
                passage_text = (getattr (passage, "text", "") or "").strip ()
                passage_id = getattr (passage, "passage_id", "")
                key = (passage_id, passage_text.casefold ())
                if not passage_text or key in seen_passages or (passage_id and passage_id == primary_id) or passage_text.casefold () == primary_text:
                    continue
                seen_passages.add (key)
                unique_alternates.append (passage)
                if len (unique_alternates) >= 4:
                    break

            opposite_passages = []
            support_passages = []
            refute_passages = []
            for alternate in unique_alternates:
                alternate_result = judged (alternate, alternate.text, "nli (evidence disagreement review)")
                if alternate_result.verdict not in decisive_verdicts:
                    continue
                record = EvidenceConflict (
                    verdict = alternate_result.verdict,
                    confidence = alternate_result.confidence,
                    evidence = alternate_result.evidence_text,
                    source = alternate.source or "Evidence corpus",
                    source_title = alternate.title or None,
                    source_id = alternate.passage_id or None,
                )
                if verification_result.verdict in decisive_verdicts:
                    if alternate_result.verdict != verification_result.verdict:
                        opposite_passages.append (record)
                        if len (opposite_passages) >= 2:
                            break
                elif alternate_result.verdict == "Supported":
                    support_passages.append (record)
                elif alternate_result.verdict == "Refuted":
                    refute_passages.append (record)
                if support_passages and refute_passages:
                    break

            if verification_result.verdict in decisive_verdicts:
                evidence_conflicts_val = opposite_passages
            elif support_passages and refute_passages:
                evidence_conflicts_val = [support_passages[0], refute_passages[0]]
        except Exception:
            logging.getLogger ("factlens").debug ("supplemental disagreement review failed", exc_info = True)

        tense_value = _tense_note (atomic_claim, verification_result.evidence_text or "", verification_result.verdict)
        sub_result = (
            SubClaimResult (
                text = claim_display_text,
                text_ur = sub_text_ur,
                source_text = claim_urdu or source_text,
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
                source_title = (top_passage.title if top_passage is not None and verification_result.evidence_source == top_passage.source and verification_result.verdict in ("Supported", "Refuted") else None),
                source_id = (top_passage.passage_id if top_passage is not None and verification_result.evidence_source == top_passage.source and verification_result.verdict in ("Supported", "Refuted") else None),
                reason = verification_result.reason,
                reason_ur = reason_ur_val,
                tense_note = tense_value,
                bm25_score = bm25_value,
                embedding_score = embedding_value,
                wikipedia_checked = wikipedia_checked_val,
                wikipedia_note = wikipedia_note_val,
                related_evidence = related_val,
                evidence_conflicts = evidence_conflicts_val,
                online_checked = online_checked_val,
                online_services = online_services_val,
                online_evidence = online_items_val,
                online_errors = online_errors_val,
                online_elapsed_ms = online_elapsed_val,
            )
        )
        note ("claim_done", id = claim_id, verdict = verification_result.verdict, confidence = verification_result.confidence, source = verification_result.evidence_source)
        online_inputs [claim_id] = (atomic_claim, claim_is_urdu)
        return sub_result, used_wikipedia

    # claims are checked at the same time (see app/concurrency.py); results are put back in input order
    pool = ThreadPoolExecutor (max_workers = claim_workers ())
    for classified_item in classified_sentences:
        raw_sentence_text = display_sentences [sentence_index]
        source_text = source_by_sentence [sentence_index]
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
            elif is_checkable and getattr (classified_item, "hedge_stripped", False):
                # a first-person hedge was removed and a factual statement is left; the claim model found no claim here,
                # so the rule-based decomposer checks the statement itself
                sentence_claims = None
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
                if len (classified_sentences) == 1:
                    sub_text_ur = raw_text.strip ()
                elif source_text and is_urdu (source_text):
                    sub_text_ur = source_text
                elif source_text:
                    sub_text_ur = None        # an english or roman urdu sentence stays english
                else:
                    sub_text_ur = translate_en_to_ur (raw_sentence_text) if wants_urdu_display () else None
                status_ur_val = get_urdu_verdict (category_label)
                reason_ur_val = get_urdu_reason (category_reason)
            note ("claim", id = len (sub_claims), text = raw_sentence_text, source = source_text if (source_text and is_urdu (source_text)) else None, converted_from = _converted_from (source_text, raw_sentence_text), kind = "skipped", category = category_label, reason = category_reason)
            sub_claims.append (
                SubClaimResult (
                    text = raw_sentence_text,
                    text_ur = sub_text_ur,
                    source_text = source_text,
                    status = category_label,
                    status_ur = status_ur_val,
                    reason = category_reason,
                    reason_ur = reason_ur_val,
                )
            )
        else:
            atomic_claims = sentence_claims if sentence_claims else decompose (classified_item.text)
            # the user's own urdu words behind each claim of an urdu sentence (None for english and roman urdu sentences)
            if input_is_urdu and source_text and is_urdu (source_text):
                urdu_parts = _timed ("urdu claim clauses", urdu_claim_texts, source_text, atomic_claims, lambda texts: translate_many (texts, "ur", "en"))
                # a claim with no clause of its own (the sentence holds more claims than clauses) is shown in its own urdu, put into
                # urdu from the english claim, so the urdu text always says what the english claim says. never the whole sentence
                if wants_urdu_display ():
                    for position, part in enumerate (urdu_parts):
                        if part is None and len (atomic_claims) > 1:
                            candidate = translate_en_to_ur (atomic_claims [position])
                            urdu_parts [position] = candidate if is_urdu (candidate) else None
            else:
                urdu_parts = [None for _ in atomic_claims]
            for atomic_claim, claim_urdu in zip (atomic_claims, urdu_parts):
                claim_id = len (sub_claims)
                shown_source = claim_urdu or (source_text if (source_text and is_urdu (source_text)) else None)
                converted = _converted_from (source_text, raw_sentence_text)
                note ("claim", id = claim_id, text = atomic_claim, source = shown_source, converted_from = converted,
                      chunk_of = None if (converted or shown_source) else _chunk_of (atomic_claim, raw_sentence_text), kind = "fact",
                      native = _native_urdu_query (input_is_urdu, source_text, raw_text, claim_urdu) is not None,
                      chain = _claim_chain (_native_urdu_query (input_is_urdu, source_text, raw_text, claim_urdu) is not None))
                fact_key = _fact_key (atomic_claim)
                if fact_key is not None and fact_key in checked_facts:
                    # the same fact stated again (in another tense): checked once, the repeat takes the first result
                    display_text = atomic_claim
                    resolved_value = None
                    if is_coref_modified or (sentence_claims and atomic_claim.strip () != raw_sentence_text.strip ()):
                        display_text = raw_sentence_text
                        resolved_value = atomic_claim
                    repeat_text_ur = None
                    if input_is_urdu:
                        if claim_urdu:
                            repeat_text_ur = claim_urdu
                        elif source_text is None or is_urdu (source_text):
                            if len (classified_sentences) == 1 and len (atomic_claims) == 1:
                                repeat_text_ur = raw_text.strip ()
                            elif wants_urdu_display ():
                                repeat_text_ur = translate_en_to_ur (display_text)
                    repeat_shells.append ((claim_id, checked_facts [fact_key], display_text, repeat_text_ur,
                                           claim_urdu or source_text, resolved_value))
                    sub_claims.append (SubClaimResult (
                        text = display_text, text_ur = repeat_text_ur, source_text = claim_urdu or source_text,
                        resolved_text = resolved_value, status = "Fact",
                        status_ur = get_urdu_verdict ("Fact") if input_is_urdu else None))
                else:
                    if fact_key is not None:
                        checked_facts [fact_key] = claim_id
                    sub_claims.append (submit_in_context (pool, check_claim, atomic_claim, atomic_claims, raw_sentence_text, sentence_claims, is_coref_modified, claim_id, source_text, claim_urdu))

    # wait for the claims still being checked and put every result back in the order of the input
    try:
        for position, item in enumerate (sub_claims):
            if isinstance (item, Future):
                sub_claims [position], from_wikipedia = item.result ()
                used_wikipedia_fallback = used_wikipedia_fallback or from_wikipedia
    finally:
        pool.shutdown (wait = True, cancel_futures = True)

    # something said twice is checked once: each repeat takes the verdict of the first claim that stated the fact
    for claim_id, first_id, display_text, repeat_text_ur, repeat_source, resolved_value in repeat_shells:
        sub_claims [claim_id] = _repeat_result (sub_claims [first_id], display_text, repeat_text_ur, repeat_source, resolved_value, first_id + 1)
        note ("claim_done", id = claim_id, verdict = sub_claims [claim_id].verdict, confidence = sub_claims [claim_id].confidence,
              source = sub_claims [claim_id].source)

    # the local verdicts before the online step touches any of them: this is what the other mode of a comparison reuses
    local_sub_claims = [claim_item.model_copy (deep = True) for claim_item in sub_claims]
    if enhanced:
        for claim_id, claim_item in enumerate (sub_claims):
            entry = online_inputs.get (claim_id)
            if entry is not None:
                _apply_online_decision (claim_item, entry [1], entry [0])
        # an online override of the first occurrence stands for its repeats too
        for claim_id, first_id, display_text, repeat_text_ur, repeat_source, resolved_value in repeat_shells:
            sub_claims [claim_id] = _repeat_result (sub_claims [first_id], display_text, repeat_text_ur, repeat_source, resolved_value, first_id + 1)

    # 4. aggregate verdict
    note ("stage", stage = "report", state = "start")
    overall_verdict, overall_confidence, all_opinion = _aggregate (sub_claims)

    overall_verdict_ur = None
    if input_is_urdu:
        overall_verdict_ur = get_urdu_verdict (overall_verdict)

    # which online services actually ran (union over the claims, each of which has its own list)
    used_online_retrieval = any (claim_item.online_checked for claim_item in sub_claims)
    online_services = []
    online_errors = []
    for claim_item in sub_claims:
        for name in claim_item.online_services:
            if name not in online_services:
                online_services.append (name)
        for message in claim_item.online_errors:
            if message not in online_errors:
                online_errors.append (message)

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

    response = FullPipelineResponse (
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
            mode = mode,
            used_online_retrieval = used_online_retrieval,
            online_services = online_services,
            online_errors = online_errors,
            analysis_time_ms = int (round ((time.perf_counter () - analysis_started) * 1000)),
            coref_resolutions = coreference_links,
            sub_claims = sub_claims,
        ),
        hate_speech = hate_response,
    )
    _store_result (raw_text, response, online_inputs, local_sub_claims)
    return response

@app.post ("/api/analyze/stream")
def analyze_stream (payload: AnalyzeRequest):
    # same analysis as /api/analyze, sent as newline-delimited json while it runs: one event per line
    # (language, stage, claim, step, claim_done), then {"event": "result", "data": <the /api/analyze response>}
    # or {"event": "error", "message": ...}
    mode = _checked_mode (payload.mode)
    events = queue.Queue ()

    def work ():
        try:
            response = _run_analysis (payload.text, events.put, mode)
            events.put ({"event": "result", "data": jsonable_encoder (response)})
        except HTTPException as exc:
            events.put ({"event": "error", "message": str (exc.detail)})
        except Exception as exc:
            logging.getLogger ("factlens").exception ("streamed analysis failed")
            events.put ({"event": "error", "message": "The analysis failed: " + str (exc)})
        finally:
            events.put (None)

    threading.Thread (target = work, name = "analyze-stream", daemon = True).start ()

    def generate ():
        while True:
            item = events.get ()
            if item is None:
                break
            yield json.dumps (item, ensure_ascii = False) + "\n"

    return StreamingResponse (generate (), media_type = "application/x-ndjson", headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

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
    # the live video module's speech model: on a machine without a usable GPU it loads in the background (about 7 s, ~1.7 GB of memory), so the
    # first live session does not wait for it. with a GPU nothing is loaded here (the model uses the GPU only while a video is transcribed).
    # FACTLENS_LIVE_PRELOAD=0 skips it
    if os.environ.get ("FACTLENS_LIVE_PRELOAD", "1") != "0":
        import threading
        from app.live import asr as _live_asr
        threading.Thread (target = _live_asr.preload, name = "live-asr-preload", daemon = True).start ()
    print ("warm-up finished in " + str (round (time.time () - started, 1)) + "s")
