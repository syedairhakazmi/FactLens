"""
FactLens Urdu HELD-OUT batch 2: data only (run with URDU_SET=heldout2 python -m tests.run_urdu_tests).

Written after batch 1 (urdu_heldout_battery.py) had been looked at during development, so this batch is the clean
check: none of its claims overlap the tuning set or batch 1, and nothing in the system was changed because of it.
"""

from urdu_test_battery import CATEGORY_INFO  # noqa: F401

CASES = []

def add (category, truth, urdu, en, group = None):
    CASES.append ({"category": category, "truth": truth, "text": urdu, "en": en, "group": group})

# true facts
add ("true_facts", "true", "برلن جرمنی کا دارالحکومت ہے۔", "Berlin is the capital of Germany.")
add ("true_facts", "true", "زحل کے گرد حلقے ہیں۔", "Saturn has rings.")
add ("true_facts", "true", "گھوڑا ایک ممالیہ جانور ہے۔", "The horse is a mammal.")
add ("true_facts", "true", "آئزک نیوٹن نے کشش ثقل کا قانون پیش کیا۔", "Isaac Newton formulated the law of gravity.")
add ("true_facts", "true", "ماؤنٹ کلیمنجارو تنزانیہ میں ہے۔", "Mount Kilimanjaro is in Tanzania.")
add ("true_facts", "true", "انسان آکسیجن سانس کے ذریعے لیتے ہیں۔", "Humans breathe in oxygen.")

# false facts
add ("false_facts", "false", "زحل سورج کا سب سے قریبی سیارہ ہے۔", "Saturn is the closest planet to the Sun.")
add ("false_facts", "false", "گھوڑا ایک پرندہ ہے۔", "The horse is a bird.")
add ("false_facts", "false", "آئزک نیوٹن نے ٹیلی فون ایجاد کیا۔", "Isaac Newton invented the telephone.")
add ("false_facts", "false", "ماؤنٹ کلیمنجارو یورپ میں ہے۔", "Mount Kilimanjaro is in Europe.")

# wrong entity
add ("wrong_entity", "false", "میونخ جرمنی کا دارالحکومت ہے۔", "Munich is the capital of Germany.")
add ("wrong_entity", "false", "زیورخ سوئٹزرلینڈ کا دارالحکومت ہے۔", "Zurich is the capital of Switzerland.")
add ("wrong_entity", "true", "انقرہ ترکی کا دارالحکومت ہے۔", "Ankara is the capital of Turkey.")

# numbers and dates
add ("numbers_dates", "true", "ایک ہفتے میں سات دن ہوتے ہیں۔", "A week has seven days.")
add ("numbers_dates", "false", "ایک ہفتے میں دس دن ہوتے ہیں۔", "A week has ten days.")
add ("numbers_dates", "true", "چاند پر پہلا انسان 1969 میں اترا۔", "The first human landed on the Moon in 1969.")

# negation
add ("negation", "true", "سورج زمین کے گرد نہیں گھومتا۔", "The Sun does not orbit the Earth.")
add ("negation", "false", "برلن جرمنی میں نہیں ہے۔", "Berlin is not in Germany.")

# compound
add ("compound", "mixed", "برلن جرمنی کا دارالحکومت ہے اور میونخ فرانس میں ہے۔", "Berlin is the capital of Germany and Munich is in France.")

# wikipedia needed / local
add ("wikipedia_needed", "true", "شاہی قلعہ لاہور میں ہے۔", "The Lahore Fort is in Lahore.")
add ("wikipedia_needed", "true", "فیض احمد فیض اردو کے شاعر تھے۔", "Faiz Ahmed Faiz was an Urdu poet.")
add ("local_context", "true", "دریائے راوی لاہور کے قریب بہتا ہے۔", "The Ravi River flows near Lahore.")
add ("local_context", "false", "کوئٹہ سندھ کا دارالحکومت ہے۔", "Quetta is the capital of Sindh.")

# opinions, non-claims, unverifiable
add ("opinions", "opinion", "لاہور کا کھانا سب سے لذیذ ہے۔", "Lahore's food is the tastiest.")
add ("opinions", "opinion", "میرے خیال میں یہ فلم بہترین ہے۔", "I think this film is the best.")
add ("non_claims", "non_claim", "کیا برلن جرمنی کا دارالحکومت ہے؟", "Is Berlin the capital of Germany?")
add ("non_claims", "non_claim", "کیا تم کل آؤ گے", "Will you come tomorrow (no question mark)")
add ("non_claims", "non_claim", "مہربانی کر کے دروازہ کھولیں۔", "Please open the door.")
add ("unverifiable", "unverifiable", "میری بہن نے آج بریانی بنائی۔", "My sister made biryani today.")
add ("unverifiable", "unverifiable", "اگلے مہینے سونا بہت مہنگا ہو جائے گا۔", "Gold will become very expensive next month.")

# paraphrase
add ("paraphrase", "true", "انقرہ ترکی کا دارالحکومت ہے۔ ", "Ankara is the capital of Turkey (trailing space).", group = "same:ankara")
add ("paraphrase", "true", "ترکی کا دارالحکومت انقرہ ہے۔", "The capital of Turkey is Ankara.", group = "same:ankara")
