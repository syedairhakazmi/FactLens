"""
FactLens Urdu HELD-OUT battery: data only (run with URDU_SET=heldout python -m tests.run_urdu_tests).

Same labels, categories and grading rules as urdu_test_battery.py, but none of the claims overlap with it.
urdu_test_battery.py is the TUNING set: look at its failures and change the system against it.
This file is the HELD-OUT set: only run it to report a score. Do not change the system because of a single
case in here, or the score stops meaning anything.
"""

from urdu_test_battery import CATEGORY_INFO  # noqa: F401  (shared so the runner prints the same scorecard)

CASES = []

def add (category, truth, urdu, en, group = None):
    CASES.append ({"category": category, "truth": truth, "text": urdu, "en": en, "group": group})

# ------------------------------------------------------------------------------ true facts
add ("true_facts", "true", "روم اٹلی کا دارالحکومت ہے۔", "Rome is the capital of Italy.")
add ("true_facts", "true", "قاہرہ مصر کا دارالحکومت ہے۔", "Cairo is the capital of Egypt.")
add ("true_facts", "true", "بیجنگ چین کا دارالحکومت ہے۔", "Beijing is the capital of China.")
add ("true_facts", "true", "مشتری نظام شمسی کا سب سے بڑا سیارہ ہے۔", "Jupiter is the largest planet in the Solar System.")
add ("true_facts", "true", "ہیرا کاربن سے بنا ہوتا ہے۔", "A diamond is made of carbon.")
add ("true_facts", "true", "شیر ایک گوشت خور جانور ہے۔", "The lion is a carnivore.")
add ("true_facts", "true", "پودے فوٹوسنتھیسس کے ذریعے اپنی خوراک بناتے ہیں۔", "Plants make their food through photosynthesis.")
add ("true_facts", "true", "انسان کے دل کے چار خانے ہوتے ہیں۔", "The human heart has four chambers.")
add ("true_facts", "true", "صحرائے صحارا افریقہ میں ہے۔", "The Sahara Desert is in Africa.")
add ("true_facts", "true", "البرٹ آئن سٹائن نے نظریہ اضافیت پیش کیا۔", "Albert Einstein developed the theory of relativity.")
add ("true_facts", "true", "الیگزینڈر فلیمنگ نے پنسلین دریافت کی۔", "Alexander Fleming discovered penicillin.")
add ("true_facts", "true", "آکسیجن کا ایٹمی نمبر 8 ہے۔", "Oxygen has atomic number 8.")
add ("true_facts", "true", "روشنی آواز سے زیادہ تیز سفر کرتی ہے۔", "Light travels faster than sound.")
add ("true_facts", "true", "عطارد سورج کا سب سے قریبی سیارہ ہے۔", "Mercury is the closest planet to the Sun.")
add ("true_facts", "true", "ایمیزون کا جنگل جنوبی امریکہ میں ہے۔", "The Amazon rainforest is in South America.")

# ------------------------------------------------------------------------------ false facts
add ("false_facts", "false", "مشتری سورج کا سب سے قریبی سیارہ ہے۔", "Jupiter is the closest planet to the Sun.")
add ("false_facts", "false", "ہیرا لوہے سے بنا ہوتا ہے۔", "A diamond is made of iron.")
add ("false_facts", "false", "شیر ایک سبزی خور جانور ہے۔", "The lion is a herbivore.")
add ("false_facts", "false", "آواز روشنی سے زیادہ تیز سفر کرتی ہے۔", "Sound travels faster than light.")
add ("false_facts", "false", "البرٹ آئن سٹائن نے بلب ایجاد کیا۔", "Albert Einstein invented the light bulb.")
add ("false_facts", "false", "صحرائے صحارا یورپ میں ہے۔", "The Sahara Desert is in Europe.")
add ("false_facts", "false", "انسان کے دل کے دو خانے ہوتے ہیں۔", "The human heart has two chambers.")
add ("false_facts", "false", "چاند اپنی روشنی خود پیدا کرتا ہے۔", "The Moon produces its own light.")
add ("false_facts", "false", "سانپ ممالیہ جانور ہیں۔", "Snakes are mammals.")
add ("false_facts", "false", "ولیم شیکسپیئر ایک سائنسدان تھا۔", "William Shakespeare was a scientist.")

# ------------------------------------------------------------------------------ wrong entity
add ("wrong_entity", "false", "میلان اٹلی کا دارالحکومت ہے۔", "Milan is the capital of Italy.")
add ("wrong_entity", "false", "شنگھائی چین کا دارالحکومت ہے۔", "Shanghai is the capital of China.")
add ("wrong_entity", "false", "اسکندریہ مصر کا دارالحکومت ہے۔", "Alexandria is the capital of Egypt.")
add ("wrong_entity", "false", "بارسلونا اسپین کا دارالحکومت ہے۔", "Barcelona is the capital of Spain.")
add ("wrong_entity", "false", "لاہور سندھ میں واقع ہے۔", "Lahore is located in Sindh.")
add ("wrong_entity", "true", "میڈرڈ اسپین کا دارالحکومت ہے۔", "Madrid is the capital of Spain.")

# ------------------------------------------------------------------------------ numbers and dates
add ("numbers_dates", "true", "پہلی جنگ عظیم 1918 میں ختم ہوئی۔", "World War I ended in 1918.")
add ("numbers_dates", "false", "پہلی جنگ عظیم 1930 میں ختم ہوئی۔", "World War I ended in 1930.")
add ("numbers_dates", "true", "پانی صفر ڈگری سینٹی گریڈ پر جم جاتا ہے۔", "Water freezes at zero degrees Celsius.")
add ("numbers_dates", "false", "پانی 40 ڈگری سینٹی گریڈ پر جم جاتا ہے۔", "Water freezes at 40 degrees Celsius.")
add ("numbers_dates", "true", "ایک سال میں 12 مہینے ہوتے ہیں۔", "A year has 12 months.")
add ("numbers_dates", "true", "مکڑی کی آٹھ ٹانگیں ہوتی ہیں۔", "A spider has eight legs.")
add ("numbers_dates", "false", "امریکہ نے 1900 میں آزادی حاصل کی۔", "The United States gained independence in 1900.")
add ("numbers_dates", "true", "کرسٹوفر کولمبس 1492 میں امریکہ پہنچا۔", "Christopher Columbus reached the Americas in 1492.")

# ------------------------------------------------------------------------------ negation
add ("negation", "true", "زمین چپٹی نہیں بلکہ گول ہے۔", "The Earth is not flat but round.")
add ("negation", "false", "زمین سورج کے گرد نہیں گھومتی۔", "The Earth does not orbit the Sun.")
add ("negation", "true", "مچھلیاں پانی کے بغیر زندہ نہیں رہ سکتیں۔", "Fish cannot survive without water.")
add ("negation", "false", "روم اٹلی کا دارالحکومت نہیں ہے۔", "Rome is not the capital of Italy.")
add ("negation", "true", "سانپ ممالیہ جانور نہیں ہیں۔", "Snakes are not mammals.")
add ("negation", "false", "پودوں کو سورج کی روشنی کی ضرورت نہیں ہوتی۔", "Plants do not need sunlight.")
add ("negation", "true", "بیجنگ جاپان کا دارالحکومت نہیں ہے۔", "Beijing is not the capital of Japan.")

# ------------------------------------------------------------------------------ compound
add ("compound", "true", "روم اٹلی کا دارالحکومت ہے اور میڈرڈ اسپین کا دارالحکومت ہے۔", "Rome is the capital of Italy and Madrid is the capital of Spain.")
add ("compound", "mixed", "قاہرہ مصر کا دارالحکومت ہے اور بیجنگ جاپان کا دارالحکومت ہے۔", "Cairo is the capital of Egypt and Beijing is the capital of Japan.")
add ("compound", "mixed", "شیر گوشت خور ہے اور سانپ ممالیہ جانور ہیں۔", "The lion is a carnivore and snakes are mammals.")
add ("compound", "mixed", "دوسری جنگ عظیم 1945 میں ختم ہوئی۔ چاند ایک ستارہ ہے۔", "World War II ended in 1945. The Moon is a star.")
add ("compound", "true", "مشتری سب سے بڑا سیارہ ہے اور عطارد سورج کے سب سے قریب ہے۔", "Jupiter is the largest planet and Mercury is closest to the Sun.")

# ------------------------------------------------------------------------------ wikipedia needed
add ("wikipedia_needed", "true", "مینار پاکستان لاہور میں ہے۔", "Minar-e-Pakistan is in Lahore.")
add ("wikipedia_needed", "true", "فیصل مسجد اسلام آباد میں ہے۔", "Faisal Mosque is in Islamabad.")
add ("wikipedia_needed", "false", "فیصل مسجد کراچی میں ہے۔", "Faisal Mosque is in Karachi.")
add ("wikipedia_needed", "true", "مرزا غالب اردو کے شاعر تھے۔", "Mirza Ghalib was an Urdu poet.")
add ("wikipedia_needed", "true", "عبدالستار ایدھی نے ایدھی فاؤنڈیشن قائم کی۔", "Abdul Sattar Edhi founded the Edhi Foundation.")
add ("wikipedia_needed", "false", "نصرت فتح علی خان ایک کرکٹر تھے۔", "Nusrat Fateh Ali Khan was a cricketer.")
add ("wikipedia_needed", "true", "نانگا پربت پاکستان میں واقع ہے۔", "Nanga Parbat is located in Pakistan.")

# ------------------------------------------------------------------------------ local context
add ("local_context", "true", "پاکستان کا قومی کھیل ہاکی ہے۔", "The national sport of Pakistan is hockey.")
add ("local_context", "true", "عمران خان کی کپتانی میں پاکستان نے 1992 کا کرکٹ ورلڈ کپ جیتا۔", "Pakistan won the 1992 Cricket World Cup under Imran Khan's captaincy.")
add ("local_context", "false", "پاکستان نے 1992 کا فٹبال ورلڈ کپ جیتا۔", "Pakistan won the 1992 FIFA World Cup.")
add ("local_context", "true", "کراچی پاکستان کا سب سے بڑا شہر ہے۔", "Karachi is the largest city in Pakistan.")
add ("local_context", "false", "پشاور بلوچستان کا دارالحکومت ہے۔", "Peshawar is the capital of Balochistan.")
add ("local_context", "true", "پاکستان کی کرنسی روپیہ ہے۔", "The currency of Pakistan is the rupee.")

# ------------------------------------------------------------------------------ opinions
add ("opinions", "opinion", "میرے خیال میں بریانی سب سے مزیدار کھانا ہے۔", "I think biryani is the most delicious food.")
add ("opinions", "opinion", "سردیوں کا موسم سب سے اچھا ہوتا ہے۔", "Winter is the best season.")
add ("opinions", "opinion", "یہ کتاب بہت دلچسپ ہے۔", "This book is very interesting.")
add ("opinions", "opinion", "اسلام آباد بہت خوبصورت شہر ہے۔", "Islamabad is a very beautiful city.")
add ("opinions", "opinion", "میری رائے میں ریاضی سب سے مشکل مضمون ہے۔", "In my opinion maths is the hardest subject.")

# ------------------------------------------------------------------------------ non-claims
add ("non_claims", "non_claim", "کیا آج بارش ہوگی؟", "Will it rain today?")
add ("non_claims", "non_claim", "براہ مہربانی پانی دے دیں۔", "Please give me some water.")
add ("non_claims", "non_claim", "آپ کیسے ہیں؟", "How are you?")
add ("non_claims", "non_claim", "صبح بخیر", "Good morning.")

# ------------------------------------------------------------------------------ unverifiable
add ("unverifiable", "unverifiable", "اگلے سال پیٹرول سستا ہو جائے گا۔", "Petrol will become cheaper next year.")
add ("unverifiable", "unverifiable", "میرے بھائی نے کل نئی گاڑی خریدی۔", "My brother bought a new car yesterday.")
add ("unverifiable", "unverifiable", "پروفیسر زرنگول نے 1820 میں اڑنے والا قالین ایجاد کیا۔", "Professor Zarangol invented the flying carpet in 1820.")
add ("unverifiable", "unverifiable", "کچھ لوگ کہتے ہیں کہ یہ دوا بہت فائدہ مند ہے۔", "Some people say this medicine is very beneficial.")

# ------------------------------------------------------------------------------ paraphrase
add ("paraphrase", "true", "روشنی کی رفتار آواز کی رفتار سے زیادہ ہے۔", "The speed of light is greater than the speed of sound.", group = "same:light_sound")
add ("paraphrase", "true", "آواز روشنی سے سست چلتی ہے۔", "Sound moves slower than light.", group = "same:light_sound")
add ("paraphrase", "false", "شنگھائی چینی دارالحکومت ہے۔", "Shanghai is the Chinese capital.", group = "same:shanghai")
add ("paraphrase", "false", "چین کا دارالحکومت شنگھائی ہے۔", "The capital of China is Shanghai.", group = "same:shanghai")

# ------------------------------------------------------------------------------ noisy input
add ("noisy_input", "true", "روم اٹلی کا دارالحکومت ہے ؟؟؟", "Rome is the capital of Italy (stray question marks).")
add ("noisy_input", "true", "قاہرہ    مصر کا    دارالحکومت ہے", "Cairo is the capital of Egypt (extra spaces, no full stop).")
add ("noisy_input", "true", "BREAKING: مشتری نظام شمسی کا سب سے بڑا سیارہ ہے 🪐", "BREAKING: Jupiter is the largest planet in the Solar System (with emoji).")
