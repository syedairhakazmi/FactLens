"""verdict for a claim from wikipedia evidence

the corpus verifier judges one passage. wikipedia returns many sentences, some about the right fact and some
only sharing words with the claim, so this module judges every sentence and combines them with these rules:

- a sentence can only support the claim if it mentions all of the claim's entities (whole words), because the
  nli model tends to "entail" sentences that merely overlap in wording
- a present-tense claim is not supported by a past-tense or "former/replaced" sentence
- to contradict, a sentence has to mention at least one of the claim's entities
- strong support and strong contradiction together mean the sources disagree: no verdict
- with FACTLENS_WIKI_MIN_RELEVANCE set, a sentence can neither support nor contradict unless the relevance model (ms marco)
  scores it at least that high for the claim: one on-topic check, the same for english and urdu claims
- future, hypothetical and "current/today" claims are not decided from static text
"""

import json
import os
import re
import threading
from dataclasses import replace

from app.retrieval.wikipedia import retrieve_wikipedia, fetch_wikipedia_passages, is_enabled
from app.verification.grounding import extract_anchors, entity_mentioned, words, grounding as _grounding
from app.retrieval.searcher import RetrievedPassage
from app.verification.verifier import nli_probabilities, relevance_scores, VerificationResult, _get_nlp, _FABRICATED_ENTITIES
from app.verification.wiki_context import sentences_in_context

NLI_THRESHOLD = 0.90
MIN_EMBEDDING_SCORE = 0.40
CANDIDATE_SENTENCES = 8
MAX_RELATED = 3

def _min_relevance ():
    # the lowest relevance score at which a sentence may support or contradict a claim, None when the rule is off (the default,
    # until the cutoff has been chosen on the test batteries; see FACTLENS_WIKI_TRACE)
    value = os.environ.get ("FACTLENS_WIKI_MIN_RELEVANCE", "").strip ()
    try:
        return float (value) if value else None
    except ValueError:
        return None

_TRACE_LOCK = threading.Lock ()

def _trace (claim_text, rows, result, passage):
    # one json line per wikipedia check (FACTLENS_WIKI_TRACE=path): every candidate with its scores and the final verdict. it
    # lets the relevance cutoff be chosen from the scores of right and wrong verdicts without running the models again
    path = os.environ.get ("FACTLENS_WIKI_TRACE", "").strip ()
    if not path:
        return
    record = {"claim": claim_text, "verdict": result.verdict, "deciding_id": getattr (passage, "passage_id", None), "candidates": rows}
    try:
        with _TRACE_LOCK, open (path, "a", encoding = "utf-8") as file:
            file.write (json.dumps (record, ensure_ascii = False) + chr (10))
    except OSError:
        pass

_UNVERIFIABLE_WORDS = {
    "will", "would", "might", "could", "may", "possible", "possibly", "probably", "likely", "perhaps",
    "current", "currently", "now", "today", "latest", "recently", "tomorrow", "yesterday",
}
_HISTORICAL_PATTERN = re.compile (r"\b(former|formerly|previously|replaced|originally|original|until \d{4}|from \d{4} to)\b", re.I)

def _is_present_tense (claim_doc):
    for token in claim_doc:
        if token.dep_ == "ROOT":
            return token.tag_ in ("VBZ", "VBP")
    return False

def _is_historical (premise_sentence):
    if _HISTORICAL_PATTERN.search (premise_sentence):
        return True
    for token in _get_nlp () (premise_sentence):
        if token.dep_ == "ROOT":
            if token.tag_ == "VBD":
                return True
            # passive or perfect past: "was created", "had been built"
            return any (child.dep_ in ("aux", "auxpass") and child.tag_ == "VBD" for child in token.children)
    return False

def _unverifiable_reason (claim_doc):
    for token in claim_doc:
        if token.text.lower () in _UNVERIFIABLE_WORDS:
            return "Future, hypothetical or time-dependent claims cannot be decided from static encyclopedia text."
    return None

def _strip_title (passage):
    prefix = passage.title + ": "
    if passage.text.startswith (prefix):
        return passage.text [len (prefix):]
    return passage.text

def _confidence (probability):
    return max (60, min (98, int (round (probability * 100))))

def _unknown_entity (entities, records):
    # first named entity of the claim that appears in none of the sentences wikipedia returned, else None.
    # a name wikipedia has never heard of cannot be supported or refuted from it
    if len (records) == 0:
        return None
    seen_words = set ()
    for record in records:
        seen_words |= words (record ["text"])
    for entity in entities:
        if not entity_mentioned (entity, seen_words):
            return entity
    return None

def _clear_winner (supporting, contradicting):
    # when both sides have strong sentences, one side wins only with at least two independent pages against
    # at most one, and its best sentence being the more relevant one; anything closer stays undecided
    support_pages = {passage.title for _, passage in supporting}
    contradiction_pages = {passage.title for _, passage in contradicting}
    best_support = max (passage.embedding_score for _, passage in supporting)
    best_contradiction = max (passage.embedding_score for _, passage in contradicting)
    if len (support_pages) >= 2 and len (contradiction_pages) <= 1 and best_support >= best_contradiction:
        return "support"
    if len (contradiction_pages) >= 2 and len (support_pages) <= 1 and best_contradiction >= best_support:
        return "contradiction"
    return None

def _not_enough (reason):
    return VerificationResult (
        verdict = "Not Enough Evidence",
        confidence = 50,
        evidence_text = "Wikipedia did not contain clear evidence for or against this claim.",
        evidence_source = "Wikipedia (no clear evidence)",
        reason = reason,
    )

def _result (verdict, probability, passage, reason):
    return VerificationResult (
        verdict = verdict,
        confidence = _confidence (probability),
        evidence_text = _strip_title (passage),
        evidence_source = passage.source,
        reason = reason,
    )

def verify_with_wikipedia (claim_text, top_k = CANDIDATE_SENTENCES):
    # (VerificationResult, deciding passage) from wikipedia, or (None, None) when the lookup is off or finds nothing
    claim_doc = _get_nlp () (claim_text)
    reason = _unverifiable_reason (claim_doc)
    if reason is not None:
        return _not_enough (reason), None
    if any (fabricated in claim_text.lower () for fabricated in _FABRICATED_ENTITIES):
        return _not_enough ("The claim names entities that do not exist."), None

    entities, nouns = extract_anchors (claim_text)
    # the page sentences are fetched once and reused below (the fetch is also cached, this just avoids asking twice)
    records = fetch_wikipedia_passages (claim_text) if is_enabled () else []
    unknown = _unknown_entity (entities, records) if is_enabled () else None
    if unknown is not None:
        return _not_enough ("Wikipedia has nothing that mentions \"" + unknown + "\", so it cannot judge this claim."), None

    passages = [p for p in retrieve_wikipedia (claim_text, top_k = top_k) if p.embedding_score >= MIN_EMBEDDING_SCORE or p.embedding_score == 0.0]
    if len (passages) == 0:
        return None, None
    # each sentence is judged in the context of its page ("It lies in ..." -> "Mount Everest lies in ..."); the evidence
    # shown stays the original sentence
    judged = sentences_in_context (records, passages, _strip_title)
    probabilities = nli_probabilities ([(sentence, claim_text) for sentence in judged])
    if probabilities is None:
        return None, None
    cutoff = _min_relevance ()
    tracing = bool (os.environ.get ("FACTLENS_WIKI_TRACE", "").strip ())
    relevance = relevance_scores (claim_text, judged) if (cutoff is not None or tracing) else None
    rows = []

    claim_is_present = _is_present_tense (claim_doc)

    supporting = []
    contradicting = []
    related = []
    for position, (passage, (contradiction, entailment, _neutral)) in enumerate (zip (passages, probabilities)):
        sentence = _strip_title (passage)
        grounded_all, grounded_any = _grounding (entities, nouns, passage.text)
        score = float (relevance [position]) if relevance is not None else None
        # the one on-topic check: off (None) keeps the earlier behaviour, and so does a missing relevance model
        on_topic = cutoff is None or score is None or score >= cutoff
        if tracing:
            rows.append ({"id": passage.passage_id, "title": passage.title, "sentence": judged [position], "embedding": round (float (passage.embedding_score), 4),
                          "entailment": round (float (entailment), 4), "contradiction": round (float (contradiction), 4),
                          "relevance": None if score is None else round (score, 3), "grounded_all": bool (grounded_all), "grounded_any": bool (grounded_any)})
        if grounded_any and len (related) < MAX_RELATED:
            related.append ((sentence, passage.source))
        if entailment >= NLI_THRESHOLD and grounded_all and on_topic:
            if not (claim_is_present and _is_historical (sentence)):
                supporting.append ((float (entailment), passage))
        if contradiction >= NLI_THRESHOLD and grounded_any and on_topic:
            contradicting.append ((float (contradiction), passage))

    def finish (result, deciding_passage = None):
        _trace (claim_text, rows, result, deciding_passage)
        return result, deciding_passage

    if supporting and contradicting:
        winner = _clear_winner (supporting, contradicting)
        if winner is None:
            return finish (replace (_not_enough ("Wikipedia sentences disagree about this claim."), related = tuple (related)))
        if winner == "support":
            contradicting = []
        else:
            supporting = []
    if supporting:
        probability, passage = max (supporting, key = lambda pair: pair [0])
        return finish (_result ("Supported", probability, passage, "A Wikipedia sentence entails the claim."), passage)
    if contradicting:
        probability, passage = max (contradicting, key = lambda pair: pair [0])
        return finish (_result ("Refuted", probability, passage, "A Wikipedia sentence contradicts the claim."), passage)
    # undecided: the sentences that are about the claim's subject are still passed on as related information
    return finish (replace (_not_enough ("No Wikipedia sentence clearly supports or contradicts the claim."), related = tuple (related)))
