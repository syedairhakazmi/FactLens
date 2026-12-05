"""the urdu words of each claim

a sentence written in urdu script can hold several claims ("Pakistan became independent in 1947 and Islamabad is its
current capital"). the claims are found on the english side, but an urdu claim must be shown, and searched in the urdu
corpus, in the user's own urdu words, not as a sentence that still holds the other claim. this finds the urdu clause
behind each english claim without translating anything into english or back:

1. one claim in the sentence: the whole sentence is the claim.
2. several claims: the sentence is cut at clause joiners (اور، جبکہ، لیکن ...) that follow a finished verb ("... تھا اور ..."
   is two clauses, "پاکستان اور بھارت" is not). when the number of clauses equals the number of claims they are matched in order.
3. otherwise the clauses are matched to the claims by the words they share once the clauses are put into english.
   a claim with no clear clause gets None and the caller decides what to show.
"""

import re

# words that end a finished urdu clause (to be, past, perfect and habitual forms)
_VERB_ENDINGS = {
    "ہے", "ہیں", "تھا", "تھی", "تھے", "تھیں", "ہوا", "ہوئی", "ہوئے", "ہوئیں", "گیا", "گئی", "گئے", "گئیں",
    "ہو", "ہوں", "ہوگا", "ہوگی", "ہوں گے", "ہوتا", "ہوتی", "ہوتے", "ہوتیں", "رہا", "رہی", "رہے", "رہیں",
    "کیا", "کیں", "لیا", "لی", "دیا", "دی", "سکتا", "سکتی", "سکتے", "سکتیں", "گا", "گی", "گے",
    "کرتا", "کرتی", "کرتے", "کرتیں", "ہوچکا", "چکا", "چکی", "چکے", "پڑے", "آیا", "آئی", "آئے", "ملا", "ملی", "ملے",
}

# joiners that start a new clause. "اور" is the common one; the others are only tried after a finished verb as well
_JOINERS = ("اور", "جبکہ", "جب کہ", "لیکن", "مگر", "بلکہ", "نیز", "اسی طرح")

_PUNCT = "۔.!?؟،,;:؛\"'“”‘’()[] "


def _strip (token):
    return token.strip (_PUNCT)


def split_clauses (sentence):
    # the clauses of an urdu sentence, cut at a joiner that follows a finished verb. [sentence] when there is no such cut
    tokens = sentence.strip ().split ()
    clauses = []
    start = 0
    index = 0
    while index < len (tokens):
        joiner = None
        for candidate in _JOINERS:
            words = candidate.split ()
            if [_strip (t) for t in tokens [index:index + len (words)]] == words:
                joiner = words
                break
        if joiner is not None and index - start >= 2 and _strip (tokens [index - 1]) in _VERB_ENDINGS \
                and len (tokens) - (index + len (joiner)) >= 2:
            clauses.append (" ".join (tokens [start:index]))
            start = index + len (joiner)
            index = start
            continue
        index = index + 1
    clauses.append (" ".join (tokens [start:]))
    return [_finish (clause) for clause in clauses if len (clause.strip (_PUNCT)) > 0]


def _finish (clause):
    # a clause shown as a claim ends with the urdu full stop
    return clause.strip ().rstrip ("۔.!?؟،,; ") + "۔"


def _words (text):
    return {word for word in re.findall (r"\w+", text.casefold ()) if len (word) > 2}


def urdu_claim_texts (urdu_sentence, english_claims, translate_to_english = None):
    # one urdu text (or None) for each english claim of the sentence, same order. translate_to_english (list of urdu texts ->
    # list of english texts) is only used when the clauses cannot be matched to the claims by position
    if len (english_claims) == 0:
        return []
    sentence = (urdu_sentence or "").strip ()
    if len (sentence) == 0:
        return [None for _ in english_claims]
    if len (english_claims) == 1:
        return [sentence]
    clauses = split_clauses (sentence)
    if len (clauses) == len (english_claims):
        return clauses
    if len (clauses) < 2 or translate_to_english is None:
        return [None for _ in english_claims]
    try:
        translated = translate_to_english (clauses)
    except Exception:
        return [None for _ in english_claims]
    clause_words = [_words (text) for text in translated]
    best_for = []
    for claim in english_claims:
        words = _words (claim)
        best, best_score = None, 0.0
        for position, other in enumerate (clause_words):
            union = len (words | other)
            score = len (words & other) / union if union > 0 else 0.0
            if score > best_score:
                best, best_score = position, score
        best_for.append (best if best_score >= 0.2 else None)
    # a clause is only a claim's urdu text when it belongs to that claim alone: two claims cut from one clause (admissions and
    # examinations of the same clause) would both show text that says more than the claim, so those get None
    return [clauses [position] if position is not None and best_for.count (position) == 1 else None for position in best_for]
