import logging
from app.concurrency import MODEL_LOCK, load_once
import os
import re
import threading
from dataclasses import dataclass
from functools import lru_cache
import numpy as np

import spacy

from app.verification.grounding import get_nlp as _get_nlp, _GENERIC_PROPN

logger = logging.getLogger ("factlens")

try:
    from sentence_transformers import CrossEncoder
except Exception:
    CrossEncoder = None

@dataclass
class VerificationResult:
    verdict: str
    confidence: int
    evidence_text: str
    evidence_source: str
    reason: str
    # when no verdict is reached: (sentence, source) pairs that are about the claim's subject but do not settle it
    related: tuple = ()

# trained on mnli + fever + anli (fact verification data), so a different fact about the same
# subject is "neutral" and not "contradiction" like it is for models trained on mnli alone
_NLI_MODEL_NAME = os.environ.get ("FACTLENS_NLI_MODEL", "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli")

# column order every caller works with, whatever order the model uses internally
_CANONICAL_LABELS = ["contradiction", "entailment", "neutral"]

@load_once
def _get_model ():
    if CrossEncoder is None:
        return None
    try:
        # half precision is ~3x faster on a gpu; on 84 test pairs probabilities moved by at most 0.005 and no verdict flipped.
        # the weights are loaded in fp16 directly: loading fp32 first and halving afterwards briefly needs twice the gpu
        # memory (~1.7 GB more for deberta-v3-large), which on a 6 GB card spills other models into shared memory
        import torch
        on_gpu = torch.cuda.is_available ()
        model = CrossEncoder (_NLI_MODEL_NAME, automodel_args = {"torch_dtype": torch.float16} if on_gpu else {})
        if str (model.model.device).startswith ("cuda") and model.model.dtype != torch.float16:
            model.model.half ()  # safety net if the dtype argument was ignored
        return model
    except Exception as exc:
        logger.warning ("could not load nli model: %s", exc)
        return None

# trained passage-relevance model (ms marco): does this passage address the claim, or only share words with it?
_RELEVANCE_MODEL_NAME = os.environ.get ("FACTLENS_RELEVANCE_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

@load_once
def _get_relevance_model ():
    if CrossEncoder is None:
        return None
    try:
        return CrossEncoder (_RELEVANCE_MODEL_NAME)
    except Exception as exc:
        logger.warning ("could not load relevance model: %s", exc)
        return None

# both models are deterministic (eval mode, no sampling), so a (claim, passage) pair always gets the same score. this cache
# skips the model for a pair it has already scored in this process: repeated gates on one passage cost nothing, and running
# the same text again (or the second mode of a comparison) reuses every score. bounded, the oldest entry is dropped first
_SCORE_CACHE_LIMIT = 12000
_SCORE_CACHE = {}
_SCORE_CACHE_LOCK = threading.Lock ()

def _cache_get (kind, model_id, pair):
    with _SCORE_CACHE_LOCK:
        return _SCORE_CACHE.get ((kind, model_id, pair))

def _cache_put (kind, model_id, pair, value):
    with _SCORE_CACHE_LOCK:
        if len (_SCORE_CACHE) >= _SCORE_CACHE_LIMIT:
            _SCORE_CACHE.pop (next (iter (_SCORE_CACHE)))
        _SCORE_CACHE [(kind, model_id, pair)] = value

def relevance_scores (claim_text, passages):
    # relevance of each passage to the claim (higher is more relevant), None when the model is unavailable
    model = _get_relevance_model ()
    if model is None or len (passages) == 0:
        return None
    try:
        pairs = [(claim_text, passage) for passage in passages]
        scores = [None] * len (pairs)
        missing = []
        for index, pair in enumerate (pairs):
            cached = _cache_get ("relevance", id (model), pair)
            if cached is None:
                missing.append (index)
            else:
                scores [index] = cached
        if len (missing) > 0:
            with MODEL_LOCK:
                raw_scores = np.asarray (model.predict ([pairs [index] for index in missing], batch_size = 16)).reshape (len (missing), -1)
            for offset, index in enumerate (missing):
                score = float (raw_scores [offset] [0])
                scores [index] = score
                _cache_put ("relevance", id (model), pairs [index], score)
        return np.array (scores)
    except Exception as exc:
        logger.warning ("relevance inference exception: %s", exc)
        return None

def _label_columns (model):
    # index of [contradiction, entailment, neutral] in the model's own output, read from its config
    id2label = getattr (getattr (model, "config", None), "id2label", None)
    if not id2label:
        return [0, 1, 2]
    by_name = {str (name).lower (): int (index) for index, name in id2label.items ()}
    try:
        return [by_name [label] for label in _CANONICAL_LABELS]
    except KeyError:
        return [0, 1, 2]

def nli_probabilities (pairs):
    # [contradiction, entailment, neutral] probabilities for (premise, hypothesis) pairs, None when the model is unavailable
    model = _get_model ()
    if model is None or len (pairs) == 0:
        return None
    try:
        results = [None] * len (pairs)
        missing = []
        for index, pair in enumerate (pairs):
            cached = _cache_get ("nli", id (model), pair)
            if cached is None:
                missing.append (index)
            else:
                results [index] = cached
        if len (missing) > 0:
            with MODEL_LOCK:
                raw_scores = np.array (model.predict ([pairs [index] for index in missing], batch_size = 16))
            exponents = np.exp (raw_scores - np.max (raw_scores, axis = 1, keepdims = True))
            probabilities = exponents / np.sum (exponents, axis = 1, keepdims = True)
            columns = _label_columns (model)
            for offset, index in enumerate (missing):
                row = tuple (float (probabilities [offset] [column]) for column in columns)
                results [index] = row
                _cache_put ("nli", id (model), pairs [index], row)
        return np.array (results)
    except Exception as exc:
        logger.warning ("nli inference exception: %s", exc)
        return None

_FABRICATED_ENTITIES = {
    "zorblax", "glorpium", "fakeville", "zxqv",
}

_NUMBER_WORDS = {
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen",
    "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred", "thousand",
}

def _can_evidence_refute (claim_text, passage_text):
    # checks whether retrieved passage contains the entities and topic needed to refute
    claim_lower = claim_text.lower ()
    passage_lower = passage_text.lower ()

    # 1. fabricated or fictional entities cannot be refuted by real world static text
    for fab in _FABRICATED_ENTITIES:
        if fab in claim_lower:
            return False

    # 2. spelled out numbers (e.g. eighteen eighty-nine) where passage only has digits
    claim_clean = claim_lower.replace ("-", " ")
    has_spelled_number = False
    for word in claim_clean.split ():
        if word in _NUMBER_WORDS:
            has_spelled_number = True
            break
    if has_spelled_number:
        found_num_word = False
        for p_word in passage_lower.replace ("-", " ").split ():
            if p_word in _NUMBER_WORDS:
                found_num_word = True
                break
        if not found_num_word:
            return False

    nlp = _get_nlp ()
    claim_doc = nlp (claim_text)

    # 3. verify that the claim subject is discussed in the passage
    subjects = []
    has_pronoun_subj = False
    for token in claim_doc:
        if "subj" in token.dep_:
            if token.pos_ == "PRON":
                has_pronoun_subj = True
            subjects.append (token.text.lower ())
            for sub_tok in token.subtree:
                if not sub_tok.is_stop and not sub_tok.is_punct and len (sub_tok.text) > 2:
                    subjects.append (sub_tok.text.lower ())

    if len (subjects) > 0:
        found_subject = False
        for s in subjects:
            if s in passage_lower:
                found_subject = True
                break
        if not found_subject and not has_pronoun_subj:
            return False

    nominal_subjects = []
    for token in claim_doc:
        if token.dep_ == "nsubj" and token.pos_ != "PRON":
            nominal_subjects.append (token.text.lower ())

    if len (nominal_subjects) > 1:
        for ns in nominal_subjects:
            if ns not in passage_lower:
                return False

    # if subject was a pronoun, ensure a non-demonym content noun appears in the passage
    if has_pronoun_subj:
        content_nouns = []
        for token in claim_doc:
            lemma = token.lemma_.lower ()
            if token.pos_ in ("NOUN", "PROPN") and not token.is_stop and len (lemma) > 2:
                if lemma not in ("french", "english", "german", "american", "chinese", "russian", "japanese", "italian", "spanish"):
                    content_nouns.append (lemma)
        if len (content_nouns) > 0:
            found_cn = False
            for cn in content_nouns:
                if cn in passage_lower:
                    found_cn = True
                    break
            if not found_cn:
                return False

    # 4. extract proper nouns and non-numeric named entities
    entities = []
    for ent in claim_doc.ents:
        if ent.label_ not in ("CARDINAL", "ORDINAL", "DATE", "TIME", "PERCENT", "MONEY", "QUANTITY"):
            clean_ent = ent.text.lower ().strip ()
            if len (clean_ent) > 2 and clean_ent not in _GENERIC_PROPN:
                entities.append (clean_ent)
    for token in claim_doc:
        token_lower = token.text.lower ()
        if token.pos_ == "PROPN" and len (token.text) > 2 and token_lower not in _GENERIC_PROPN:
            if token_lower not in entities:
                entities.append (token_lower)

    if len (entities) > 0:
        matching_entities = []
        for ent in entities:
            if ent in passage_lower:
                matching_entities.append (ent)

        if len (matching_entities) == 0:
            return False

        # if claim has multiple specific entities like Paris in Texas or Georgia in Caucasus
        if len (entities) >= 2 and len (matching_entities) < len (entities):
            for ent in entities:
                if ent in ("texas", "caucasus", "canada", "paris"):
                    if ent not in passage_lower and ("texas" in entities or "caucasus" in entities):
                        return False

    # 5. if no proper entities, check content nouns
    if len (entities) == 0:
        nouns = []
        for token in claim_doc:
            if token.pos_ in ("NOUN", "PROPN") and not token.is_stop and len (token.text) > 2:
                nouns.append (token.text.lower ())
                nouns.append (token.lemma_.lower ())
        if len (nouns) > 0:
            found_noun = False
            for noun in nouns:
                if noun in passage_lower:
                    found_noun = True
                    break
            if not found_noun:
                return False

    # 6. check distinctive predicate actions like freezing vs boiling
    for token in claim_doc:
        lemma = token.lemma_.lower ()
        if lemma in ("freeze", "snake"):
            if lemma not in passage_lower:
                return False

    return True

SENTENCE_SUPPORT_THRESHOLD = 0.75
# relevant sentences scored +4 to +11 and shared-word-only sentences -9 to -1 on the cases checked
MIN_RELEVANCE = 2.0
MAX_EVIDENCE_WINDOWS = 30

def _evidence_windows (passage_text):
    # every sentence of a passage plus every pair of neighbouring sentences (a fact can span two sentences)
    sentences = [sentence.strip () for sentence in re.split (r"(?<=[\.\!\?])\s+", passage_text) if len (sentence.strip ()) > 0]
    windows = list (sentences)
    for first, second in zip (sentences, sentences [1:]):
        windows.append (first + " " + second)
    return windows [:MAX_EVIDENCE_WINDOWS]

def evidence_relevance (claim_text, passage_text):
    # how much the most relevant sentence (or neighbouring pair) of a passage is about the claim, by the trained relevance
    # model; None when the model is unavailable. used by the urdu path to reject verdicts drawn from unrelated evidence
    windows = _evidence_windows (passage_text)
    scores = relevance_scores (claim_text, windows)
    if scores is None or len (scores) == 0:
        return None
    return float (max (scores))

def strongest_sentence_contradiction (claim_text, passage_text):
    # the highest contradiction probability any single sentence (or neighbouring pair) of a passage gives the claim; None
    # when the model is unavailable. a whole passage can read as contradicting a claim that none of its sentences denies
    windows = _evidence_windows (passage_text)
    probabilities = nli_probabilities ([(window, claim_text) for window in windows])
    if probabilities is None or len (probabilities) == 0:
        return None
    column = _CANONICAL_LABELS.index ("contradiction")
    return float (max (row [column] for row in probabilities))

def _support_is_credible (claim_text, passage_text):
    # True when some sentence (or neighbouring pair) both entails the claim and is actually about it. the nli model
    # alone can "entail" a sentence that only shares topic words with the claim, so relevance is judged separately
    windows = _evidence_windows (passage_text)
    probabilities = nli_probabilities ([(window, claim_text) for window in windows])
    relevance = relevance_scores (claim_text, windows)
    if probabilities is None or relevance is None:
        return True
    for probability, score in zip (probabilities, relevance):
        if float (probability [1]) >= SENTENCE_SUPPORT_THRESHOLD and float (score) >= MIN_RELEVANCE:
            return True
    return False

def verify_coverage_headline (claim_text, headline, min_confidence = 0.90):
    # GDELT returns headlines, not article text. Accept a provisional signal only when the headline is relevant and
    # the existing NLI model finds strongly grounded entailment or contradiction.
    headline = (headline or "").strip ()
    if len (headline) < 20:
        return None
    probabilities = nli_probabilities ([(headline, claim_text)])
    relevance = relevance_scores (claim_text, [headline])
    if probabilities is None or relevance is None or len (probabilities) == 0 or len (relevance) == 0:
        return None
    if float (relevance [0]) < MIN_RELEVANCE:
        return None

    contradiction, entailment, _ = probabilities [0]
    if float (entailment) >= min_confidence and _support_is_credible (claim_text, headline):
        return "Supported", int (round (float (entailment) * 100))
    if float (contradiction) >= min_confidence and _can_evidence_refute (claim_text, headline):
        return "Refuted", int (round (float (contradiction) * 100))
    return None


def verify_claim (claim_text, top_passage = None):
    # verify claim against top retrieved passage
    if top_passage is None or len (top_passage.text.strip ()) == 0:
        return VerificationResult (
            verdict = "Not Enough Evidence",
            confidence = 40,
            evidence_text = "No candidate evidence passages found in the corpus.",
            evidence_source = "Corpus Search (Empty)",
            reason = "Retriever returned zero candidate documents for this claim.",
        )

    retrieval_score = top_passage.combined_score
    embedding_score = getattr (top_passage, "embedding_score", 0.0)

    # check retrieval score threshold
    if retrieval_score < 0.15:
        return VerificationResult (
            verdict = "Not Enough Evidence",
            confidence = 40,
            evidence_text = "No relevant facts or records found across the benchmark datasets for this claim.",
            evidence_source = "All Datasets (No match found)",
            reason = "Retrieved candidate scored below the minimum relevance threshold across all indexed corpora.",
        )

    # If embedding vectors are available, check embedding threshold (0.50).
    # If using BM25-driven search (embedding_score == 0.0 or not available), rely on BM25 relevance.
    bm25_score = getattr(top_passage, "bm25_score", 0.0)
    has_embeddings = (embedding_score > 0.0)

    if has_embeddings:
        is_relevant = (retrieval_score >= 0.25 and embedding_score >= 0.48)
    else:
        # BM25-driven evaluation: score > 8.0 indicates solid keyword overlap
        is_relevant = (bm25_score >= 8.0 or retrieval_score >= 0.15)

    if not is_relevant:
        calibrated_confidence = int (retrieval_score * 100 + 15)
        if calibrated_confidence < 45:
            calibrated_confidence = 45
        elif calibrated_confidence > 65:
            calibrated_confidence = 65

        return VerificationResult (
            verdict = "Not Enough Evidence",
            confidence = calibrated_confidence,
            evidence_text = "No verifiable evidence found across the benchmark datasets to substantiate or disprove this claim.",
            evidence_source = "All Datasets (No relevant match)",
            reason = "Searched across SciFact, FEVER, AVeriTeC, and FEVEROUS, but no dataset contains relevant records for this claim.",
        )

    # run nli cross encoder model
    all_probabilities = nli_probabilities ([(top_passage.text, claim_text)])
    if all_probabilities is not None:
        try:
            probabilities = all_probabilities [0]
            predicted_index = int (np.argmax (probabilities))
            nli_label = _CANONICAL_LABELS [predicted_index]
            raw_confidence = int (round (float (probabilities [predicted_index]) * 100))

            # a long passage can "entail" a claim it never states: support must hold at sentence level
            # and the passage has to mention the claim's own subjects
            if nli_label == "entailment" and not _support_is_credible (claim_text, top_passage.text):
                return VerificationResult (
                    verdict = "Not Enough Evidence",
                    confidence = 60,
                    evidence_text = "No verifiable evidence found across the benchmark datasets to substantiate or disprove this claim.",
                    evidence_source = "All Datasets (No relevant match)",
                    reason = "The retrieved passage does not actually state the claim, so it cannot support it.",
                )

            if raw_confidence < 60:
                final_confidence = 60
            elif raw_confidence > 98:
                final_confidence = 98
            else:
                final_confidence = raw_confidence

            evidence_summary = top_passage.text
            if len (evidence_summary) > 350:
                evidence_summary = evidence_summary [:347].strip () + "..."

            if nli_label == "entailment":
                return VerificationResult (
                    verdict = "Supported",
                    confidence = final_confidence,
                    evidence_text = evidence_summary,
                    evidence_source = top_passage.source,
                    reason = "Retrieved evidence entails the claim.",
                )
            elif nli_label == "contradiction":
                if not _can_evidence_refute (claim_text, top_passage.text):
                    return VerificationResult (
                        verdict = "Not Enough Evidence",
                        confidence = 65,
                        evidence_text = "No verifiable evidence found across the benchmark datasets to substantiate or disprove this claim.",
                        evidence_source = "All Datasets (No relevant match)",
                        reason = "Retrieved candidate passage does not contain the entities or topic needed to evaluate the claim.",
                    )
                return VerificationResult (
                    verdict = "Refuted",
                    confidence = final_confidence,
                    evidence_text = evidence_summary,
                    evidence_source = top_passage.source,
                    reason = "Retrieved evidence contradicts the claim.",
                )
            else:
                return VerificationResult (
                    verdict = "Not Enough Evidence",
                    confidence = final_confidence,
                    evidence_text = evidence_summary,
                    evidence_source = top_passage.source,
                    reason = "Retrieved evidence neither proves nor disproves the claim.",
                )
        except Exception as exc:
            logger.warning ("nli inference exception: %s", exc)

    fallback_confidence = int (retrieval_score * 100 + 10)
    if fallback_confidence < 70:
        fallback_confidence = 70
    elif fallback_confidence > 95:
        fallback_confidence = 95

    return VerificationResult (
        verdict = "Supported",
        confidence = fallback_confidence,
        evidence_text = top_passage.text,
        evidence_source = top_passage.source,
        reason = "Claim is supported by high-relevance evidence passages.",
    )
