import app.api.main as api_main
from app.verification.verifier import VerificationResult

def _result (verdict):
    return VerificationResult (verdict = verdict, confidence = 90, evidence_text = "some evidence", evidence_source = "FEVER", reason = "because")

def _with_cutoff (monkeypatch, cutoff, score):
    monkeypatch.setattr (api_main, "URDU_MIN_EVIDENCE_RELEVANCE", cutoff)
    monkeypatch.setattr (api_main, "evidence_relevance", lambda claim, passage: score)

def test_english_input_is_never_gated (monkeypatch):
    _with_cutoff (monkeypatch, 0.0, -9.0)
    result = _result ("Refuted")
    assert api_main._urdu_relevance_gate (result, "claim", "passage", input_is_urdu = False) is result

def test_urdu_verdict_on_unrelated_evidence_becomes_not_enough_evidence (monkeypatch):
    _with_cutoff (monkeypatch, 0.0, -9.0)
    for verdict in ("Supported", "Refuted"):
        gated = api_main._urdu_relevance_gate (_result (verdict), "claim", "passage", input_is_urdu = True)
        assert gated.verdict == "Not Enough Evidence"
        assert gated.confidence == 0

def test_urdu_verdict_on_relevant_evidence_stands (monkeypatch):
    _with_cutoff (monkeypatch, 0.0, 5.0)
    result = _result ("Supported")
    assert api_main._urdu_relevance_gate (result, "claim", "passage", input_is_urdu = True) is result

def test_undecided_results_and_missing_scores_pass_through (monkeypatch):
    _with_cutoff (monkeypatch, 0.0, -9.0)
    undecided = _result ("Not Enough Evidence")
    assert api_main._urdu_relevance_gate (undecided, "claim", "passage", input_is_urdu = True) is undecided
    _with_cutoff (monkeypatch, 0.0, None)
    decided = _result ("Refuted")
    assert api_main._urdu_relevance_gate (decided, "claim", "passage", input_is_urdu = True) is decided

def test_urdu_refutation_needs_a_sentence_that_contradicts (monkeypatch):
    monkeypatch.setattr (api_main, "URDU_MIN_SENTENCE_CONTRADICTION", 0.85)
    monkeypatch.setattr (api_main, "strongest_sentence_contradiction", lambda claim, passage: 0.40)
    gated = api_main._urdu_refutation_gate (_result ("Refuted"), "claim", "passage", input_is_urdu = True)
    assert gated.verdict == "Not Enough Evidence"
    monkeypatch.setattr (api_main, "strongest_sentence_contradiction", lambda claim, passage: 0.97)
    kept = _result ("Refuted")
    assert api_main._urdu_refutation_gate (kept, "claim", "passage", input_is_urdu = True) is kept

def test_refutation_gate_leaves_support_and_english_alone (monkeypatch):
    monkeypatch.setattr (api_main, "strongest_sentence_contradiction", lambda claim, passage: 0.0)
    supported = _result ("Supported")
    assert api_main._urdu_refutation_gate (supported, "claim", "passage", input_is_urdu = True) is supported
    refuted = _result ("Refuted")
    assert api_main._urdu_refutation_gate (refuted, "claim", "passage", input_is_urdu = False) is refuted

def _readings (monkeypatch, readings, outcomes):
    monkeypatch.setattr (api_main, "translate_ur_to_en_alternatives", lambda text, count: readings)
    monkeypatch.setattr (api_main, "_english_chain_for_reading", lambda claim: outcomes.get (claim))

def test_other_reading_that_decides_is_used (monkeypatch):
    supported = (_result ("Supported"), "passage", False)
    _readings (monkeypatch, ["The penguins can fly.", "Penguins can fly."], {"Penguins can fly.": (_result ("Refuted"), "p", True)})
    reading, result, passage, from_wikipedia = api_main._decide_with_other_readings ("urdu", "The penguins can fly.")
    assert reading == "Penguins can fly." and result.verdict == "Refuted" and from_wikipedia is True

def test_other_readings_that_disagree_decide_nothing (monkeypatch):
    _readings (monkeypatch, ["The lion is a herbivore.", "The tiger is a herbivore."],
               {"The lion is a herbivore.": (_result ("Refuted"), "p", False), "The tiger is a herbivore.": (_result ("Supported"), "q", False)})
    assert api_main._decide_with_other_readings ("urdu", "A lion is a vegetarian.") == "disagree"

def test_first_reading_and_questions_are_not_rechecked (monkeypatch):
    _readings (monkeypatch, ["The penguins can fly.", "Can penguins fly?"],
               {"The penguins can fly.": (_result ("Refuted"), "p", False), "Can penguins fly?": (_result ("Refuted"), "p", False)})
    assert api_main._decide_with_other_readings ("urdu", "The penguins can fly") is None

def test_other_readings_use_the_stricter_relevance_bar (monkeypatch):
    monkeypatch.setattr (api_main, "URDU_MIN_EVIDENCE_RELEVANCE", -7.0)
    monkeypatch.setattr (api_main, "evidence_relevance", lambda claim, passage: 0.1)
    result = _result ("Refuted")
    # first reading: 0.1 clears -7
    assert api_main._urdu_relevance_gate (result, "claim", "passage", True) is result
    # other reading: 0.1 does not clear the stricter bar
    gated = api_main._urdu_relevance_gate (result, "claim", "passage", True, api_main.URDU_ALTERNATIVE_MIN_RELEVANCE)
    assert gated.verdict == "Not Enough Evidence"
