import os
import sys
from collections import Counter, defaultdict

sys.path.insert (0, os.path.dirname (__file__))
from wiki_trap_battery import CASES

def test_every_label_is_true_or_false ():
    assert {case ["truth"] for case in CASES} == {"true", "false"}

def test_every_claim_is_unique ():
    texts = [case ["text"].casefold () for case in CASES]
    assert len (texts) == len (set (texts))

def test_each_negation_pair_has_one_true_and_one_false_claim ():
    groups = defaultdict (list)
    for case in CASES:
        if case ["group"]:
            groups [case ["group"]].append (case ["truth"])
    assert len (groups) >= 25
    for name, labels in groups.items ():
        assert name.startswith ("opp:")
        assert sorted (labels) == ["false", "true"], name

def test_the_set_covers_each_failure_type ():
    cats = Counter (case ["cat"] for case in CASES)
    assert cats ["negation_pair"] >= 50 and cats ["topic_trap_true"] >= 10 and cats ["topic_trap_false"] >= 10
    assert "The Moon does not produce its own light." in {case ["text"] for case in CASES}

def test_no_claim_overlaps_the_main_english_battery_by_accident_of_labels ():
    # the same sentence must carry the same label in both sets
    import factlens_test_battery as main_battery
    main_labels = {case ["text"].casefold (): case ["truth"] for case in main_battery.CASES}
    for case in CASES:
        label = main_labels.get (case ["text"].casefold ())
        assert label is None or label == case ["truth"], case ["text"]
