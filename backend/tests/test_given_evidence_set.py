import os
import sys
from collections import Counter

sys.path.insert (0, os.path.dirname (__file__))
from wiki_given_evidence_set import CASES, grade

def test_the_ids_run_from_one_without_gaps ():
    assert [case ["id"] for case in CASES] == list (range (1, len (CASES) + 1))

def test_expectations_are_known_and_complete ():
    assert {case ["expect"] for case in CASES} <= {"NEI", "REFUTED_OK", "SUPPORTED", "REFUTED"}
    counts = Counter (case ["expect"] for case in CASES)
    assert counts ["NEI"] + counts ["REFUTED_OK"] == 38          # the 38 subject-only cases
    assert counts ["SUPPORTED"] == 8 and counts ["REFUTED"] == 8  # the controls

def test_every_case_has_a_claim_and_a_sentence ():
    for case in CASES:
        assert case ["claim"].strip () and case ["sentence"].strip ()

def test_reclassified_cases_carry_a_note ():
    # a sentence that directly states the opposite fact is not "irrelevant": the reason is written down
    for case in CASES:
        if case ["expect"] == "REFUTED_OK":
            assert case ["note"]

def test_grading_rules ():
    assert grade ("NEI", "Not Enough Evidence") [0] == "PASS"
    assert grade ("NEI", "Refuted") [0] == "FAIL" and grade ("NEI", "Supported") [0] == "FAIL"
    assert grade ("REFUTED_OK", "Refuted") [0] == "PASS"
    assert grade ("REFUTED_OK", "Not Enough Evidence") [0] == "ACCEPT"
    assert grade ("REFUTED_OK", "Supported") [0] == "FAIL"
    assert grade ("SUPPORTED", "Supported") [0] == "PASS" and grade ("SUPPORTED", "Refuted") [0] == "MISS"
    assert grade ("REFUTED", "Refuted") [0] == "PASS" and grade ("REFUTED", "Not Enough Evidence") [0] == "MISS"
