from app.decomposition.urdu_claims import split_clauses, urdu_claim_texts

TWO_CLAIMS = "پاکستان 1947 میں آزاد ہوا تھا اور اسلام آباد اس کا موجودہ دارالحکومت ہے۔"


def test_two_claim_sentence_is_split_into_two_urdu_clauses():
    parts = urdu_claim_texts (TWO_CLAIMS, ["Pakistan became independent in 1947.", "Islamabad is its current capital."])
    assert parts == ["پاکستان 1947 میں آزاد ہوا تھا۔", "اسلام آباد اس کا موجودہ دارالحکومت ہے۔"]


def test_one_claim_keeps_the_whole_sentence():
    assert urdu_claim_texts (TWO_CLAIMS, ["Pakistan became independent in 1947 and Islamabad is its capital."]) == [TWO_CLAIMS]


def test_noun_conjunction_is_not_a_cut():
    assert len (split_clauses ("پاکستان اور بھارت ہمسایہ ملک ہیں۔")) == 1


def test_clauses_are_matched_by_meaning_when_counts_differ():
    sentence = "پاکستان 1947 میں آزاد ہوا تھا اور اسلام آباد دارالحکومت ہے اور کراچی بندرگاہ ہے۔"
    claims = ["Islamabad is the capital.", "Pakistan became independent in 1947."]
    english = {"پاکستان 1947 میں آزاد ہوا تھا۔": "Pakistan became independent in 1947.",
               "اسلام آباد دارالحکومت ہے۔": "Islamabad is the capital.",
               "کراچی بندرگاہ ہے۔": "Karachi is a port."}
    parts = urdu_claim_texts (sentence, claims, lambda texts: [english [t] for t in texts])
    assert parts == ["اسلام آباد دارالحکومت ہے۔", "پاکستان 1947 میں آزاد ہوا تھا۔"]


def test_no_translator_and_no_match_gives_none():
    assert urdu_claim_texts (TWO_CLAIMS, ["a", "b", "c"]) == [None, None, None]


def test_two_claims_from_one_clause_get_no_shared_text():
    sentence = "پاکستان 1947 میں آزاد ہوا تھا اور HEC داخلوں اور امتحانات کو کنٹرول کرتی ہے۔"
    claims = ["Pakistan became independent in 1947.", "HEC controls admissions.", "HEC controls examinations."]
    english = {"پاکستان 1947 میں آزاد ہوا تھا۔": "Pakistan became independent in 1947.",
               "HEC داخلوں اور امتحانات کو کنٹرول کرتی ہے۔": "HEC controls admissions and examinations."}
    parts = urdu_claim_texts (sentence, claims, lambda texts: [english [t] for t in texts])
    assert parts [0] == "پاکستان 1947 میں آزاد ہوا تھا۔"
    assert parts [1] is None and parts [2] is None
