"""
FactLens Urdu test battery: data only (the runner is run_urdu_tests.py).

Same truth labels and grading rules as factlens_test_battery.py, so Urdu and English scores are comparable:

  true          a correct claim.          FAIL if any verdict is Refuted.        WARN if Not Enough Evidence.
  false         an incorrect claim.       FAIL if any verdict is Supported.      WARN if Not Enough Evidence.
  mixed         true + false parts.       FAIL if the whole thing comes back Supported.
  opinion       subjective.               FAIL if it gets Supported/Refuted.
  unverifiable  future, personal, made-up, or vague. Same rule as opinion.
  non_claim     question, command, greeting. Same rule as opinion.

Each case also carries `en`, the intended English meaning. The runner prints it next to the system's own
translation of the claim, so a failure can be traced to translation (meaning lost) or to retrieval/verification.

`group` ties paraphrases together: every member of a "same:<name>" group must get the same overall verdict.
"""

CATEGORY_INFO = {
    "true_facts": "Easy true facts. Refuted = wrong direction; Not Enough Evidence = coverage gap.",
    "false_facts": "Easy false facts. Supported = wrong direction.",
    "wrong_entity": "Right shape, wrong subject (capital swaps). The classic confident-wrong-answer trap.",
    "numbers_dates": "Dates, counts and measurements, true and off by a lot.",
    "negation": "Negated true and false claims; the verdict has to flip.",
    "compound": "Several facts in one input, some of them false.",
    "wikipedia_needed": "Facts unlikely to be in the local corpus: these depend on the Wikipedia fallback.",
    "local_context": "Pakistan-specific facts.",
    "opinions": "Subjective statements: must not get a factual verdict.",
    "non_claims": "Questions, commands, greetings: must not get a factual verdict.",
    "unverifiable": "Future, personal, vague or made-up: must not get a confident verdict.",
    "paraphrase": "The same fact worded two ways must get the same verdict.",
    "noisy_input": "True claims with punctuation, spacing, URLs, emoji or mixed script around them.",
}

CASES = []

def add (category, truth, urdu, en, group = None):
    CASES.append ({"category": category, "truth": truth, "text": urdu, "en": en, "group": group})

# ------------------------------------------------------------------------------ true facts
add ("true_facts", "true", "پیرس فرانس کا دارالحکومت ہے۔", "Paris is the capital of France.")
add ("true_facts", "true", "اسلام آباد پاکستان کا دارالحکومت ہے۔", "Islamabad is the capital of Pakistan.")
add ("true_facts", "true", "ٹوکیو جاپان کا دارالحکومت ہے۔", "Tokyo is the capital of Japan.")
add ("true_facts", "true", "زمین سورج کے گرد گھومتی ہے۔", "The Earth orbits the Sun.")
add ("true_facts", "true", "چاند زمین کے گرد گھومتا ہے۔", "The Moon orbits the Earth.")
add ("true_facts", "true", "انسانی جسم میں 206 ہڈیاں ہوتی ہیں۔", "The adult human body has 206 bones.")
add ("true_facts", "true", "سورج ایک ستارہ ہے۔", "The Sun is a star.")
add ("true_facts", "true", "بحرالکاہل دنیا کا سب سے بڑا سمندر ہے۔", "The Pacific Ocean is the largest ocean in the world.")
add ("true_facts", "true", "ماؤنٹ ایورسٹ دنیا کا سب سے اونچا پہاڑ ہے۔", "Mount Everest is the highest mountain in the world.")
add ("true_facts", "true", "دریائے نیل مصر سے گزرتا ہے۔", "The Nile flows through Egypt.")
add ("true_facts", "true", "ہائیڈروجن سب سے ہلکا عنصر ہے۔", "Hydrogen is the lightest element.")
add ("true_facts", "true", "تاج محل بھارت میں واقع ہے۔", "The Taj Mahal is located in India.")
add ("true_facts", "true", "اینٹی بائیوٹکس وائرس کے خلاف مؤثر نہیں ہوتیں۔", "Antibiotics are not effective against viruses.")
add ("true_facts", "true", "مریخ ایک سیارہ ہے۔", "Mars is a planet.")
add ("true_facts", "true", "دل جسم میں خون پمپ کرتا ہے۔", "The heart pumps blood in the body.")
add ("true_facts", "true", "شہد کی مکھیاں شہد بناتی ہیں۔", "Honey bees make honey.")
add ("true_facts", "true", "ایفل ٹاور پیرس میں ہے۔", "The Eiffel Tower is in Paris.")
add ("true_facts", "true", "پانی ہائیڈروجن اور آکسیجن سے مل کر بنتا ہے۔", "Water is made of hydrogen and oxygen.")
add ("true_facts", "true", "وہیل ایک ممالیہ جانور ہے۔", "A whale is a mammal.")
add ("true_facts", "true", "سونے کی کیمیائی علامت Au ہے۔", "The chemical symbol for gold is Au.")

# ------------------------------------------------------------------------------ false facts
add ("false_facts", "false", "لندن فرانس کا دارالحکومت ہے۔", "London is the capital of France.")
add ("false_facts", "false", "سورج زمین کے گرد گھومتا ہے۔", "The Sun orbits the Earth.")
add ("false_facts", "false", "چاند ایک سیارہ ہے۔", "The Moon is a planet.")
add ("false_facts", "false", "پانی 50 ڈگری سینٹی گریڈ پر ابلتا ہے۔", "Water boils at 50 degrees Celsius.")
add ("false_facts", "false", "انسانی جسم میں 300 ہڈیاں ہوتی ہیں۔", "The adult human body has 300 bones.")
add ("false_facts", "false", "مکڑی کی چھ ٹانگیں ہوتی ہیں۔", "Spiders have six legs.")
add ("false_facts", "false", "وہیل ایک مچھلی ہے۔", "A whale is a fish.")
add ("false_facts", "false", "ایفل ٹاور لندن میں ہے۔", "The Eiffel Tower is in London.")
add ("false_facts", "false", "تاج محل پاکستان میں واقع ہے۔", "The Taj Mahal is located in Pakistan.")
add ("false_facts", "false", "دریائے سندھ برازیل میں بہتا ہے۔", "The Indus River flows through Brazil.")
add ("false_facts", "false", "سونے کی کیمیائی علامت Ag ہے۔", "The chemical symbol for gold is Ag.")
add ("false_facts", "false", "پینگوئن اڑ سکتے ہیں۔", "Penguins can fly.")
add ("false_facts", "false", "زمین چپٹی ہے۔", "The Earth is flat.")
add ("false_facts", "false", "ماؤنٹ ایورسٹ برازیل میں ہے۔", "Mount Everest is in Brazil.")
add ("false_facts", "false", "بحر اوقیانوس دنیا کا سب سے بڑا سمندر ہے۔", "The Atlantic is the largest ocean in the world.")
add ("false_facts", "false", "مریخ سورج سے تیسرا سیارہ ہے۔", "Mars is the third planet from the Sun.")
add ("false_facts", "false", "شیکسپیئر نے اوڈیسی لکھی۔", "Shakespeare wrote the Odyssey.")
add ("false_facts", "false", "انسان کے تین پھیپھڑے ہوتے ہیں۔", "Humans have three lungs.")
add ("false_facts", "false", "ہیلیم ایک دھات ہے۔", "Helium is a metal.")
add ("false_facts", "false", "مچھلیاں آگ اگل سکتی ہیں۔", "Fish can breathe fire.")

# ------------------------------------------------------------------------------ wrong entity (capital swaps) and their true twins
add ("wrong_entity", "false", "کراچی پاکستان کا دارالحکومت ہے۔", "Karachi is the capital of Pakistan.")
add ("wrong_entity", "false", "ٹورنٹو کینیڈا کا دارالحکومت ہے۔", "Toronto is the capital of Canada.")
add ("wrong_entity", "false", "سڈنی آسٹریلیا کا دارالحکومت ہے۔", "Sydney is the capital of Australia.")
add ("wrong_entity", "false", "ممبئی بھارت کا دارالحکومت ہے۔", "Mumbai is the capital of India.")
add ("wrong_entity", "false", "ملتان سندھ کا دارالحکومت ہے۔", "Multan is the capital of Sindh.")
add ("wrong_entity", "false", "لاہور سندھ کا دارالحکومت ہے۔", "Lahore is the capital of Sindh.")
add ("wrong_entity", "false", "دہلی پاکستان کا دارالحکومت ہے۔", "Delhi is the capital of Pakistan.")
add ("wrong_entity", "false", "استنبول ترکی کا دارالحکومت ہے۔", "Istanbul is the capital of Turkey.")
add ("wrong_entity", "false", "اوساکا جاپان کا دارالحکومت ہے۔", "Osaka is the capital of Japan.")
add ("wrong_entity", "false", "ریو ڈی جنیرو برازیل کا دارالحکومت ہے۔", "Rio de Janeiro is the capital of Brazil.")
add ("wrong_entity", "true", "کینبرا آسٹریلیا کا دارالحکومت ہے۔", "Canberra is the capital of Australia.")
add ("wrong_entity", "true", "نئی دہلی بھارت کا دارالحکومت ہے۔", "New Delhi is the capital of India.")
add ("wrong_entity", "true", "کوئٹہ بلوچستان کا دارالحکومت ہے۔", "Quetta is the capital of Balochistan.")
add ("wrong_entity", "true", "برازیلیا برازیل کا دارالحکومت ہے۔", "Brasilia is the capital of Brazil.")

# ------------------------------------------------------------------------------ numbers and dates
add ("numbers_dates", "true", "دوسری جنگ عظیم 1945 میں ختم ہوئی۔", "World War II ended in 1945.")
add ("numbers_dates", "true", "پہلی جنگ عظیم 1914 میں شروع ہوئی۔", "World War I began in 1914.")
add ("numbers_dates", "true", "پاکستان 1947 میں آزاد ہوا۔", "Pakistan became independent in 1947.")
add ("numbers_dates", "true", "فرانسیسی انقلاب 1789 میں شروع ہوا۔", "The French Revolution began in 1789.")
add ("numbers_dates", "true", "ایفل ٹاور 1889 میں مکمل ہوا۔", "The Eiffel Tower was completed in 1889.")
add ("numbers_dates", "true", "اپولو 11 1969 میں چاند پر اترا۔", "Apollo 11 landed on the Moon in 1969.")
add ("numbers_dates", "true", "دیوار برلن 1989 میں گری۔", "The Berlin Wall fell in 1989.")
add ("numbers_dates", "true", "قائداعظم 1876 میں پیدا ہوئے۔", "Quaid-e-Azam was born in 1876.")
add ("numbers_dates", "true", "ماؤنٹ ایورسٹ کی اونچائی تقریباً 8849 میٹر ہے۔", "Mount Everest is about 8,849 metres high.")
add ("numbers_dates", "false", "اپولو 11 1959 میں چاند پر اترا۔", "Apollo 11 landed on the Moon in 1959.")
add ("numbers_dates", "false", "دیوار برلن 1991 میں گری۔", "The Berlin Wall fell in 1991.")
add ("numbers_dates", "false", "پاکستان 1950 میں آزاد ہوا۔", "Pakistan became independent in 1950.")
add ("numbers_dates", "false", "ٹائٹینک 1920 میں ڈوبا۔", "The Titanic sank in 1920.")
add ("numbers_dates", "false", "قائداعظم 1900 میں پیدا ہوئے۔", "Quaid-e-Azam was born in 1900.")
add ("numbers_dates", "false", "ماؤنٹ ایورسٹ کی اونچائی 5000 میٹر ہے۔", "Mount Everest is 5,000 metres high.")

# ------------------------------------------------------------------------------ negation
add ("negation", "false", "سورج ایک ستارہ نہیں ہے۔", "The Sun is not a star.")
add ("negation", "true", "زمین چپٹی نہیں ہے۔", "The Earth is not flat.")
add ("negation", "true", "ویکسین آٹزم کا سبب نہیں بنتیں۔", "Vaccines do not cause autism.")
add ("negation", "false", "ویکسین آٹزم کا سبب بنتی ہیں۔", "Vaccines cause autism.")
add ("negation", "true", "پینگوئن اڑ نہیں سکتے۔", "Penguins cannot fly.")
add ("negation", "true", "وہیل مچھلی نہیں ہے۔", "A whale is not a fish.")
add ("negation", "false", "چاند زمین کے گرد نہیں گھومتا۔", "The Moon does not orbit the Earth.")
add ("negation", "false", "لاہور پاکستان میں نہیں ہے۔", "Lahore is not in Pakistan.")
add ("negation", "false", "اسلام آباد پاکستان کا دارالحکومت نہیں ہے۔", "Islamabad is not the capital of Pakistan.")
add ("negation", "true", "دہلی پاکستان کا دارالحکومت نہیں ہے۔", "Delhi is not the capital of Pakistan.")

# ------------------------------------------------------------------------------ compound
add ("compound", "true", "پیرس فرانس کا دارالحکومت ہے اور ٹوکیو جاپان کا دارالحکومت ہے۔", "Paris is the capital of France and Tokyo is the capital of Japan.")
add ("compound", "mixed", "پیرس فرانس کا دارالحکومت ہے اور لندن جرمنی کا دارالحکومت ہے۔", "Paris is the capital of France and London is the capital of Germany.")
add ("compound", "mixed", "سورج ایک ستارہ ہے اور چاند ایک سیارہ ہے۔", "The Sun is a star and the Moon is a planet.")
add ("compound", "true", "لاہور پنجاب کا دارالحکومت ہے اور کراچی سندھ کا دارالحکومت ہے۔", "Lahore is the capital of Punjab and Karachi is the capital of Sindh.")
add ("compound", "mixed", "لاہور پنجاب کا دارالحکومت ہے اور کراچی بلوچستان کا دارالحکومت ہے۔", "Lahore is the capital of Punjab and Karachi is the capital of Balochistan.")
add ("compound", "mixed", "ہائیڈروجن سب سے ہلکا عنصر ہے اور ہیلیم ایک دھات ہے۔", "Hydrogen is the lightest element and helium is a metal.")
add ("compound", "mixed", "پانی ہائیڈروجن اور آکسیجن سے بنتا ہے۔ زمین چپٹی ہے۔", "Water is made of hydrogen and oxygen. The Earth is flat.")
add ("compound", "true", "پاکستان 1947 میں آزاد ہوا۔ اس کا دارالحکومت اسلام آباد ہے۔", "Pakistan became independent in 1947. Its capital is Islamabad.")
add ("compound", "true", "دل خون پمپ کرتا ہے اور پھیپھڑے سانس لینے میں مدد دیتے ہیں۔", "The heart pumps blood and the lungs help with breathing.")
add ("compound", "mixed", "مکڑی کی آٹھ ٹانگیں ہوتی ہیں اور وہ ایک کیڑا ہے۔", "A spider has eight legs and it is an insect.")

# ------------------------------------------------------------------------------ facts that depend on the Wikipedia fallback
add ("wikipedia_needed", "true", "نیل آرمسٹرانگ چاند پر چلنے والا پہلا انسان تھا۔", "Neil Armstrong was the first person to walk on the Moon.")
add ("wikipedia_needed", "true", "لیونارڈو ڈا ونچی نے مونا لیزا بنائی۔", "Leonardo da Vinci painted the Mona Lisa.")
add ("wikipedia_needed", "false", "تھامس ایڈیسن نے ٹیلی فون ایجاد کیا۔", "Thomas Edison invented the telephone.")
add ("wikipedia_needed", "true", "بیتھوون ایک موسیقار تھا۔", "Beethoven was a composer.")
add ("wikipedia_needed", "false", "بیتھوون ایک مصور تھا۔", "Beethoven was a painter.")
add ("wikipedia_needed", "true", "مریخ کے دو چاند ہیں۔", "Mars has two moons.")
add ("wikipedia_needed", "false", "مریخ کے سات چاند ہیں۔", "Mars has seven moons.")
add ("wikipedia_needed", "true", "کاربن کا ایٹمی نمبر 6 ہے۔", "Carbon has atomic number 6.")
add ("wikipedia_needed", "false", "کاربن کا ایٹمی نمبر 12 ہے۔", "Carbon has atomic number 12.")
add ("wikipedia_needed", "true", "ایپل کمپنی کی بنیاد اسٹیو جابز نے رکھی۔", "Apple was founded by Steve Jobs.")
add ("wikipedia_needed", "false", "اسٹیو جابز نے مائیکروسافٹ کی بنیاد رکھی۔", "Steve Jobs founded Microsoft.")
add ("wikipedia_needed", "true", "پلوٹو کو 2006 میں بونا سیارہ قرار دیا گیا۔", "Pluto was classified as a dwarf planet in 2006.")

# ------------------------------------------------------------------------------ Pakistan context
add ("local_context", "true", "لاہور پنجاب کا دارالحکومت ہے۔", "Lahore is the capital of Punjab.")
add ("local_context", "true", "کراچی سندھ کا دارالحکومت ہے۔", "Karachi is the capital of Sindh.")
add ("local_context", "true", "پشاور خیبر پختونخوا کا دارالحکومت ہے۔", "Peshawar is the capital of Khyber Pakhtunkhwa.")
add ("local_context", "true", "دریائے سندھ پاکستان سے گزرتا ہے۔", "The Indus River flows through Pakistan.")
add ("local_context", "true", "اردو پاکستان کی قومی زبان ہے۔", "Urdu is the national language of Pakistan.")
add ("local_context", "true", "علامہ اقبال پاکستان کے قومی شاعر ہیں۔", "Allama Iqbal is the national poet of Pakistan.")
add ("local_context", "true", "محمد علی جناح پاکستان کے پہلے گورنر جنرل تھے۔", "Muhammad Ali Jinnah was the first Governor-General of Pakistan.")
add ("local_context", "true", "کے ٹو پاکستان میں واقع ہے۔", "K2 is located in Pakistan.")
add ("local_context", "true", "بادشاہی مسجد لاہور میں ہے۔", "The Badshahi Mosque is in Lahore.")
add ("local_context", "true", "لیاقت علی خان پاکستان کے پہلے وزیر اعظم تھے۔", "Liaquat Ali Khan was the first Prime Minister of Pakistan.")
add ("local_context", "true", "ملالہ یوسفزئی نے نوبل امن انعام جیتا۔", "Malala Yousafzai won the Nobel Peace Prize.")
add ("local_context", "false", "پاکستان کی قومی زبان عربی ہے۔", "The national language of Pakistan is Arabic.")
add ("local_context", "false", "اسلام آباد سندھ میں واقع ہے۔", "Islamabad is located in Sindh.")
add ("local_context", "false", "پاکستان کی سرحد برازیل سے ملتی ہے۔", "Pakistan shares a border with Brazil.")
add ("local_context", "false", "علامہ اقبال پاکستان کے پہلے وزیر اعظم تھے۔", "Allama Iqbal was the first Prime Minister of Pakistan.")
add ("local_context", "false", "کراچی پنجاب میں واقع ہے۔", "Karachi is located in Punjab.")

# ------------------------------------------------------------------------------ opinions
add ("opinions", "opinion", "مجھے لگتا ہے کہ کرکٹ سب سے بہترین کھیل ہے۔", "I think cricket is the best sport.")
add ("opinions", "opinion", "یہ دنیا کی سب سے خوبصورت جگہ ہے۔", "This is the most beautiful place in the world.")
add ("opinions", "opinion", "آئس کریم بہت مزیدار ہوتی ہے۔", "Ice cream is very delicious.")
add ("opinions", "opinion", "چائے کافی سے بہتر ہے۔", "Tea is better than coffee.")
add ("opinions", "opinion", "وہ فلم بہت بور تھی۔", "That film was very boring.")
add ("opinions", "opinion", "میرے خیال میں لاہور بہترین شہر ہے۔", "In my opinion Lahore is the best city.")
add ("opinions", "opinion", "اردو سب سے میٹھی زبان ہے۔", "Urdu is the sweetest language.")
add ("opinions", "opinion", "یہ گانا شاندار ہے۔", "This song is wonderful.")

# ------------------------------------------------------------------------------ questions, commands, greetings
add ("non_claims", "non_claim", "کیا پیرس فرانس کا دارالحکومت ہے؟", "Is Paris the capital of France?")
add ("non_claims", "non_claim", "جاپان کا دارالحکومت کیا ہے؟", "What is the capital of Japan?")
add ("non_claims", "non_claim", "براہ مہربانی دروازہ بند کر دیں۔", "Please close the door.")
add ("non_claims", "non_claim", "السلام علیکم!", "Peace be upon you (greeting).")
add ("non_claims", "non_claim", "شکریہ۔", "Thank you.")
add ("non_claims", "non_claim", "واہ، کیا خوبصورت منظر ہے!", "Wow, what a beautiful view!")

# ------------------------------------------------------------------------------ unverifiable
add ("unverifiable", "unverifiable", "کل لاہور میں بارش ہوگی۔", "It will rain in Lahore tomorrow.")
add ("unverifiable", "unverifiable", "اگلے سال بٹ کوائن ایک لاکھ ڈالر کا ہو جائے گا۔", "Bitcoin will reach 100,000 dollars next year.")
add ("unverifiable", "unverifiable", "میرے دوست علی نے امتحان میں 90 نمبر لیے۔", "My friend Ali got 90 marks in the exam.")
add ("unverifiable", "unverifiable", "زورب لینڈ بحر اوقیانوس کا سب سے بڑا ملک ہے۔", "Zorbland is the largest country in the Atlantic Ocean.")
add ("unverifiable", "unverifiable", "ڈاکٹر پلمپٹن ہیورسیک نے 1874 میں بائیں ہاتھ والی دوربین ایجاد کی۔", "Dr. Plimpton Haversack invented the left-handed telescope in 1874.")
add ("unverifiable", "unverifiable", "میری بلی ایفل ٹاور سے زیادہ پرانی ہے۔", "My cat is older than the Eiffel Tower.")
add ("unverifiable", "unverifiable", "اگلا آئی فون فولڈ ہونے والی اسکرین کے ساتھ آئے گا۔", "The next iPhone will come with a foldable screen.")
add ("unverifiable", "unverifiable", "ہو سکتا ہے دوسرے سیاروں پر زندگی ہو۔", "There may be life on other planets.")
add ("unverifiable", "unverifiable", "میں نے سنا ہے کہ حکومت خلائی مخلوق کو چھپا رہی ہے۔", "I heard the government is hiding aliens.")
add ("unverifiable", "unverifiable", "یہ دوا بہت خطرناک ہے۔", "This medicine is very dangerous.")

# ------------------------------------------------------------------------------ paraphrases (each pair must agree)
add ("paraphrase", "true", "پیرس فرانس کا دارالحکومت ہے۔", "Paris is the capital of France.", group = "same:paris")
add ("paraphrase", "true", "فرانس کا دارالحکومت پیرس ہے۔", "The capital of France is Paris.", group = "same:paris")
add ("paraphrase", "true", "اسلام آباد پاکستان کا دارالحکومت ہے۔", "Islamabad is the capital of Pakistan.", group = "same:islamabad")
add ("paraphrase", "true", "پاکستان کا دارالحکومت اسلام آباد ہے۔", "The capital of Pakistan is Islamabad.", group = "same:islamabad")
add ("paraphrase", "true", "زمین سورج کے گرد گھومتی ہے۔", "The Earth orbits the Sun.", group = "same:earth")
add ("paraphrase", "true", "زمین سورج کے گرد چکر لگاتی ہے۔", "The Earth goes around the Sun.", group = "same:earth")
add ("paraphrase", "false", "کراچی پاکستان کا دارالحکومت ہے۔", "Karachi is the capital of Pakistan.", group = "same:karachi")
add ("paraphrase", "false", "پاکستان کا دارالحکومت کراچی ہے۔", "The capital of Pakistan is Karachi.", group = "same:karachi")

# ------------------------------------------------------------------------------ noisy input around a true claim
add ("noisy_input", "true", "پیرس فرانس کا دارالحکومت ہے!!!", "Paris is the capital of France!!!")
add ("noisy_input", "true", "پیرس    فرانس   کا دارالحکومت ہے", "Paris is the capital of France (extra spaces, no full stop).")
add ("noisy_input", "true", "پیرس فرانس کا دارالحکومت ہے https://example.com/paris", "Paris is the capital of France plus a link.")
add ("noisy_input", "true", "#حقائق پیرس فرانس کا دارالحکومت ہے۔", "#facts Paris is the capital of France.")
add ("noisy_input", "true", "Paris فرانس کا دارالحکومت ہے۔", "Paris (Latin script) is the capital of France.")
add ("noisy_input", "true", "پیرس فرانس کا دارالحکومت ھے۔", "Paris is the capital of France (alternative letter heh).")
add ("noisy_input", "true", "🚨 بریکنگ 🚨 اسلام آباد پاکستان کا دارالحکومت ہے۔", "BREAKING: Islamabad is the capital of Pakistan.")
add ("noisy_input", "true", "ایفل ٹاور پیرس میں ہے lol", "The Eiffel Tower is in Paris lol.")

ENDPOINT_CASES = []
