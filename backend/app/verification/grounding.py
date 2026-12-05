"""checks that evidence is actually about the claim

the nli model is easily fooled by evidence that shares topic words with the claim but never states it.
so before evidence counts as support, the claim's own subjects (named entities, or content nouns when there
are none) have to appear in it. used by the corpus verifier and the wikipedia verifier.
"""

from app.concurrency import load_once

import re
from functools import lru_cache
from math import ceil

import spacy

_GENERIC_PROPN = {
    "cup", "city", "state", "day", "month", "year", "lake", "river",
    "king", "queen", "group", "park", "road", "street", "place",
}

_NUMERIC_ENTITY_LABELS = {"CARDINAL", "ORDINAL", "DATE", "TIME", "PERCENT", "MONEY", "QUANTITY"}
_NAME_NOISE = {"mount", "saint", "new", "the", "lake", "river", "city", "state"}

@load_once
def get_nlp ():
    return spacy.load ("en_core_web_sm")

def words (text):
    return set (re.findall (r"[\w]+", text.casefold ()))

_IRREGULAR_PLURALS = {"women": "woman", "men": "man", "children": "child", "people": "person", "mice": "mouse", "teeth": "tooth", "feet": "foot", "geese": "goose"}

def stem (word):
    # crude singular form so "antibody" matches "antibodies" and "chromosome" matches "chromosomes"
    word = _IRREGULAR_PLURALS.get (word.casefold (), word.casefold ())
    if len (word) > 4 and word.endswith ("ies"):
        return word [:-3] + "y"
    if len (word) > 4 and word.endswith (("ches", "shes", "sses", "xes", "zes")):
        return word [:-2]
    if len (word) > 3 and word.endswith ("s") and not word.endswith ("ss"):
        return word [:-1]
    return word

def _same_word (first, second):
    # equal stems, or a long shared start so "vaccine" matches "vaccination" and "monomer" matches "monomeric"
    if first == second:
        return True
    shared = 0
    for a, b in zip (first, second):
        if a != b:
            break
        shared = shared + 1
    return shared >= max (5, int (0.75 * min (len (first), len (second))))

def _noun_mentioned (noun, premise_stems):
    noun_stem = stem (noun)
    return any (_same_word (noun_stem, premise_stem) for premise_stem in premise_stems)

def extract_anchors (claim_text):
    # (named entities, content nouns) of a claim; evidence has to mention these to count
    doc = get_nlp () (claim_text)
    entities = []
    for ent in doc.ents:
        text = ent.text.strip ()
        if ent.label_ not in _NUMERIC_ENTITY_LABELS and len (text) > 2 and text.lower () not in _GENERIC_PROPN and text not in entities:
            entities.append (text)

    # proper nouns spaCy did not tag as entities
    covered = " ".join (entities).lower ()
    for token in doc:
        if token.pos_ == "PROPN" and len (token.text) > 2 and token.text.lower () not in _GENERIC_PROPN and token.text.lower () not in covered:
            entities.append (token.text)
            covered = covered + " " + token.text.lower ()

    nouns = []
    for token in doc:
        lemma = token.lemma_.lower ()
        if token.pos_ == "NOUN" and not token.is_stop and len (lemma) > 2 and lemma not in nouns:
            nouns.append (lemma)
    return entities, nouns

def entity_mentioned (entity, premise_words):
    # an entity counts as mentioned when any of its significant words appears as a whole word
    tokens = [token for token in words (entity) if len (token) > 2 and token not in _NAME_NOISE and token not in _GENERIC_PROPN]
    if len (tokens) == 0:
        tokens = [token for token in words (entity) if len (token) > 2]
    return any (token in premise_words for token in tokens)

def grounding (claim_entities, claim_nouns, premise, strict = False):
    # (mentions all anchors, mentions any anchor) of the claim in the premise.
    # strict: claims without named entities need every content noun in the premise, not just half of them
    premise_words = words (premise)
    if len (claim_entities) > 0:
        hits = [entity_mentioned (entity, premise_words) for entity in claim_entities]
        return all (hits), any (hits)
    if len (claim_nouns) > 0:
        premise_stems = {stem (word) for word in premise_words}
        hits = [_noun_mentioned (noun, premise_stems) for noun in claim_nouns]
        needed = len (hits) if strict else ceil (len (hits) / 2)
        return sum (hits) >= needed, any (hits)
    return True, True
