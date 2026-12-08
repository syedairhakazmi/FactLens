"""Wikipedia for the live video check only: the claim's own search plus a search with the video's topic words

Spoken narration says "it", "that cloud", "the leftovers"; searched on its own words, "It took tens of millions of years" finds an
album ("It Takes a Nation of Millions to Hold Us Back"). Adding the topic of the video ("Solar System cloud") finds the page that
answers it ("Formation and evolution of the Solar System").

This module only reads the shared Wikipedia and verification code; the text checker does not use it and is not changed by it.
The sentences are judged like verify_with_wikipedia (NLI, grounding, the same thresholds), with one addition for video: a sentence
must also be about the claim (relevance cutoff), so an unrelated page cannot support or refute it.
"""

import re
import threading
from collections import Counter

from app.retrieval import wikipedia
from app.retrieval.searcher import CorpusIndex
from app.verification import wikipedia_verifier as wv
from app.verification.grounding import extract_anchors, grounding
from app.verification.verifier import nli_probabilities, relevance_scores, _get_nlp, _FABRICATED_ENTITIES
from app.verification.wiki_context import sentences_in_context

# the text checker's cutoff for Urdu evidence (main.URDU_MIN_EVIDENCE_RELEVANCE): below it a sentence is not about the claim
MIN_RELEVANCE = -7.0
TOPIC_PAGES = 3
MAX_TOPIC_WORDS = 4
# words of a file name that say nothing about the subject ("Video Project 5.mp4", "final_copy.mp4")
_GENERIC = {"video", "project", "final", "copy", "clip", "part", "new", "edit", "edited", "version", "untitled", "recording",
            "mp4", "mov", "mkv", "webm", "how", "why", "what", "when", "who", "where", "the", "a", "an", "of", "and", "was", "is",
            "are", "were", "to", "in", "on", "for"}

_TOPIC_RECORDS = {}
_TOPIC_LOCK = threading.Lock ()

def topic_words (name, sentences):
    # a few words naming what the video is about: noun phrases of its file name, then the nouns said most often so far
    words = []
    nlp = _get_nlp ()
    title = re.sub (r"\.[A-Za-z0-9]{2,4}$", "", name or "")
    title = re.sub (r"[_\-]+", " ", title)
    if title.strip ():
        for chunk in nlp (title).noun_chunks:
            for token in chunk:
                if token.pos_ in ("PROPN", "NOUN", "ADJ") and token.lower_ not in _GENERIC and not token.like_num:
                    words.append (token.text)
    counts = Counter ()
    for sentence in sentences or []:
        for token in nlp (sentence):
            if token.pos_ in ("NOUN", "PROPN") and len (token.text) > 2 and token.lower_ not in _GENERIC:
                counts [token.lemma_.lower ()] += 1
    seen = {word.lower () for word in words}
    for lemma, count in counts.most_common ():
        if count < 2 or len (words) >= MAX_TOPIC_WORDS:
            break
        if lemma not in seen:
            words.append (lemma)
            seen.add (lemma)
    return " ".join (words [:MAX_TOPIC_WORDS])

def _queries (claim_text, topic):
    # the topic with the claim's own nouns, then the topic alone
    _entities, nouns = extract_anchors (claim_text.strip ().rstrip (".!?"))
    queries = []
    if topic:
        with_claim = (topic + " " + " ".join (nouns [:4])).strip ()
        queries.append (with_claim)
        if with_claim != topic:
            queries.append (topic)
    return queries

def _topic_records (query):
    # sentence passages of the pages found for one topic query (kept for the session's process, like the shared cache)
    with _TOPIC_LOCK:
        if query in _TOPIC_RECORDS:
            return _TOPIC_RECORDS [query]
    records = []
    try:
        for page_id, title, text in wikipedia.fetch_intros (wikipedia.search_titles (query, TOPIC_PAGES)):
            records.extend (wikipedia.split_into_passages (page_id, title, text))
    except Exception:
        return []
    with _TOPIC_LOCK:
        _TOPIC_RECORDS [query] = records
    return records

def records_for (claim_text, topic):
    # the claim's own Wikipedia sentences (the shared search) and those of the topic pages, without repeats
    records = list (wikipedia.fetch_wikipedia_passages (claim_text))
    known = {record ["id"] for record in records}
    for query in _queries (claim_text, topic):
        for record in _topic_records (query):
            if record ["id"] not in known:
                records.append (record)
                known.add (record ["id"])
    return records

def verify (claim_text, topic = "", top_k = wv.CANDIDATE_SENTENCES):
    # (VerificationResult, deciding passage) or (None, None), like verify_with_wikipedia
    claim_doc = _get_nlp () (claim_text)
    reason = wv._unverifiable_reason (claim_doc)
    if reason is not None:
        return wv._not_enough (reason), None
    if any (fabricated in claim_text.lower () for fabricated in _FABRICATED_ENTITIES):
        return wv._not_enough ("The claim names entities that do not exist."), None
    if not wikipedia.is_enabled ():
        return None, None
    entities, nouns = extract_anchors (claim_text)
    records = records_for (claim_text, topic)
    if not records:
        return None, None
    passages = [p for p in CorpusIndex (records, is_urdu_corpus = False).search (claim_text, top_k = top_k)
                if p.embedding_score >= wv.MIN_EMBEDDING_SCORE or p.embedding_score == 0.0]
    if not passages:
        return None, None
    judged = sentences_in_context (records, passages, wv._strip_title)
    probabilities = nli_probabilities ([(sentence, claim_text) for sentence in judged])
    if probabilities is None:
        return None, None
    relevance = relevance_scores (claim_text, judged)
    claim_is_present = wv._is_present_tense (claim_doc)
    supporting, contradicting, related = [], [], []
    for position, (passage, (contradiction, entailment, _neutral)) in enumerate (zip (passages, probabilities)):
        sentence = wv._strip_title (passage)
        grounded_all, grounded_any = grounding (entities, nouns, passage.text)
        score = None if relevance is None else float (relevance [position])
        on_topic = score is None or score >= MIN_RELEVANCE
        if grounded_any and on_topic and len (related) < wv.MAX_RELATED:
            related.append ((sentence, passage.source))
        if entailment >= wv.NLI_THRESHOLD and grounded_all and on_topic:
            if not (claim_is_present and wv._is_historical (sentence)):
                supporting.append ((float (entailment), passage))

        # Refutation needs the full subject anchor set too; a shared country or topic word is not enough.
        if contradiction >= wv.NLI_THRESHOLD and grounded_all and on_topic:

            contradicting.append ((float (contradiction), passage))
    if supporting and contradicting:
        winner = wv._clear_winner (supporting, contradicting)
        if winner is None:
            return wv.replace (wv._not_enough ("Wikipedia sentences disagree about this claim."), related = tuple (related)), None
        if winner == "support":
            contradicting = []
        else:
            supporting = []
    if supporting:
        probability, passage = max (supporting, key = lambda pair: pair [0])
        return wv._result ("Supported", probability, passage, "A Wikipedia sentence entails the claim."), passage
    if contradicting:
        probability, passage = max (contradicting, key = lambda pair: pair [0])
        return wv._result ("Refuted", probability, passage, "A Wikipedia sentence contradicts the claim."), passage
    return wv.replace (wv._not_enough ("No Wikipedia sentence about this claim clearly supports or contradicts it."), related = tuple (related)), None
