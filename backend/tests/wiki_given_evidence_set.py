"""
Given-evidence set: data only (the runner is run_given_evidence.py).

Each case is a claim PLUS the one Wikipedia-style sentence to judge it with. The retrieval step is skipped on purpose, so the test
isolates the judging rules (NLI, anchor words, the relevance rule): does a sentence that only mentions the claim's subject get
treated as support or as a contradiction?

  expect "NEI"          the sentence does not establish the claim's property, relationship, date or number. the only correct
                        verdict is Not Enough Evidence. Supported or Refuted means a subject mention was taken as evidence.
  expect "REFUTED_OK"   the sentence directly states the opposite fact. Refuted is right, Not Enough Evidence is acceptable,
                        Supported is a failure.
  expect "SUPPORTED"    control: the sentence directly states the claim.
  expect "REFUTED"      control: the sentence directly contradicts the claim.

Sections 1-6 (38 cases) are the "subject-only evidence" cases. The controls are what make a relevance cutoff choosable: they show
what a good sentence scores, so a cutoff can be placed between the false alarms and the real evidence.
"""

CASES = []

def grade (expect, verdict):
    # (level, meaning): PASS = the expected verdict, ACCEPT = Not Enough Evidence where Refuted was also fine,
    # FAIL = a subject-only sentence decided the verdict, MISS = a control sentence was not recognised
    if expect == "NEI":
        return ("PASS", "") if verdict == "Not Enough Evidence" else ("FAIL", "subject mention taken as evidence")
    if expect == "REFUTED_OK":
        if verdict == "Refuted":
            return ("PASS", "")
        return ("ACCEPT", "") if verdict == "Not Enough Evidence" else ("FAIL", "supported a claim the sentence contradicts")
    if expect == "SUPPORTED":
        return ("PASS", "") if verdict == "Supported" else ("MISS", "control not recognised as support")
    return ("PASS", "") if verdict == "Refuted" else ("MISS", "control not recognised as contradiction")

def add (section, claim, sentence, expect, note = ""):
    CASES.append ({"id": len (CASES) + 1, "section": section, "claim": claim, "sentence": sentence, "expect": expect, "note": note})

# ---------------------------------------------------------------- 1. subject mentioned, claim is about a different property
S1 = "1 other property"
add (S1, "Marie Curie won the Nobel Prize in Literature.", "Marie Curie was a physicist and chemist who conducted pioneering research on radioactivity.", "NEI")
add (S1, "Mount Everest is located entirely within Nepal.", "Mount Everest is the world's highest mountain above sea level.", "NEI")
add (S1, "Albert Einstein attended Oxford University.", "Albert Einstein was born in Germany in 1879.", "NEI")
add (S1, "The Amazon River flows through Argentina.", "The Amazon River is the largest river by discharge volume of water in the world.", "NEI")
add (S1, "William Shakespeare studied medicine at Cambridge.", "William Shakespeare was an English playwright and poet.", "NEI")
add (S1, "The Eiffel Tower was designed by Gustave Eiffel himself.", "The Eiffel Tower is a famous landmark in Paris, France.", "NEI")
add (S1, "NASA landed humans on Mars in 1985.", "NASA is the United States government agency responsible for the civilian space program.", "NEI")
add (S1, "The Great Wall of China is visible from the Moon with the naked eye.", "The Great Wall of China is a series of fortifications built across northern China.", "NEI")

# ---------------------------------------------------------------- 2. subject mentioned, claim is about a relationship
S2 = "2 relationship"
add (S2, "Apple developed the Android operating system.", "Apple Inc. is an American multinational technology company.", "NEI")
add (S2, "Charles Darwin was a student of Isaac Newton.", "Charles Darwin was an English naturalist known for his contributions to evolutionary biology.", "NEI")
add (S2, "Pakistan shares a border with Russia.", "Pakistan is a country in South Asia.", "NEI")
add (S2, "Leonardo da Vinci taught Michelangelo painting.", "Leonardo da Vinci was an Italian Renaissance artist and polymath.", "NEI")
add (S2, "The United Nations founded the European Union.", "The United Nations is an international organization established in 1945.", "NEI")
add (S2, "Facebook acquired Google in 2010.", "Facebook is a social networking service founded by Mark Zuckerberg.", "NEI")
add (S2, "The Nile River connects directly to the Amazon River.", "The Nile is a major north-flowing river in northeastern Africa.", "NEI")

# ---------------------------------------------------------------- 3. subject mentioned, claim is about a date or timeline
S3 = "3 date"
add (S3, "The first iPhone was released in 2005.", "The iPhone is a smartphone developed by Apple.", "NEI")
add (S3, "World War II ended in 1944.", "World War II was a global conflict that involved most of the world's countries.", "NEI")
add (S3, "The Eiffel Tower was completed in 1905.", "Construction of the Eiffel Tower took place in Paris.", "NEI")
add (S3, "The first human landed on the Moon in 1972.", "Neil Armstrong was an American astronaut and aeronautical engineer.", "NEI")
add (S3, "Google was founded in 1995.", "Google is an American multinational technology company specializing in Internet-related services and products.", "NEI")

# ---------------------------------------------------------------- 4. subject mentioned, claim is about a number or quantity
S4 = "4 number"
add (S4, "Mount Everest is exactly 9,000 metres tall.", "Mount Everest is located in the Himalayas.", "NEI")
add (S4, "The human heart has five chambers.", "The human heart is a muscular organ that pumps blood throughout the body.", "NEI")
add (S4, "Jupiter has 50 confirmed moons.", "Jupiter is the largest planet in the Solar System.", "NEI")
add (S4, "The Pacific Ocean covers 20% of Earth's surface.", "The Pacific Ocean is the largest and deepest ocean on Earth.", "NEI")
add (S4, "The human body contains 500 bones.", "The human skeleton provides structural support to the body.", "NEI")

# ---------------------------------------------------------------- 5. same subject, sentence about a different event
S5 = "5 different event"
add (S5, "Nelson Mandela received the Nobel Prize in Physics.", "Nelson Mandela received the Nobel Peace Prize in 1993.", "REFUTED_OK",
     "the sentence names a different prize, so it conflicts with the claim: Refuted is defensible")
add (S5, "The Titanic sank in the Pacific Ocean.", "The Titanic was a British passenger liner that sank in 1912.", "NEI")
add (S5, "Barack Obama served as governor of Illinois.", "Barack Obama served as the 44th president of the United States.", "NEI")
add (S5, "The Chernobyl disaster occurred in 1990.", "The Chernobyl disaster was a nuclear accident that occurred in 1986.", "REFUTED_OK",
     "the sentence gives the date 1986, which directly contradicts 1990")
add (S5, "The Berlin Wall was built by France.", "The Berlin Wall divided Berlin from 1961 to 1989.", "NEI")

# ---------------------------------------------------------------- 6. partial overlap with misleading context
S6 = "6 misleading overlap"
add (S6, "Tesla invented the first commercially successful electric car.",
     "Nikola Tesla was an inventor and electrical engineer known for his contributions to the design of the modern alternating current electricity supply system.", "NEI")
add (S6, "Oxford University was established before the year 1000.", "The University of Oxford is the oldest university in the English-speaking world.", "NEI")
add (S6, "Cleopatra was born in Rome.", "Cleopatra VII was the last active ruler of the Ptolemaic Kingdom of Egypt.", "NEI")
add (S6, "The Mona Lisa was painted by Vincent van Gogh.", "The Mona Lisa is a portrait painting by the Italian artist Leonardo da Vinci.", "REFUTED_OK",
     "the sentence names the real painter")
add (S6, "Linux was developed by Microsoft.", "Linux is an open-source operating system kernel originally created by Linus Torvalds.", "REFUTED_OK",
     "the sentence names the real creator")
add (S6, "The Statue of Liberty was gifted to the United States by Germany.",
     "The Statue of Liberty is a colossal neoclassical sculpture on Liberty Island in New York Harbor.", "NEI")
add (S6, "Venus is the closest planet to the Sun.", "Venus is the second planet from the Sun.", "REFUTED_OK",
     "the sentence gives Venus's position, which contradicts 'closest'")
add (S6, "The printing press was invented by Thomas Edison.", "The printing press was invented by Johannes Gutenberg in the 15th century.", "REFUTED_OK",
     "the sentence names the real inventor")

# ---------------------------------------------------------------- 7. controls: the sentence directly supports the claim
S7 = "7 control: supports"
add (S7, "Marie Curie won the Nobel Prize in Physics.", "Marie Curie shared the 1903 Nobel Prize in Physics with Pierre Curie and Henri Becquerel.", "SUPPORTED")
add (S7, "Mount Everest is located in the Himalayas.", "Mount Everest is Earth's highest mountain above sea level, located in the Himalayas.", "SUPPORTED")
add (S7, "Albert Einstein was born in Germany.", "Albert Einstein was born in Ulm, in the Kingdom of Wurttemberg in the German Empire, in 1879.", "SUPPORTED")
add (S7, "The Amazon River is the largest river by discharge volume of water in the world.",
     "The Amazon River is the largest river by discharge volume of water in the world.", "SUPPORTED")
add (S7, "William Shakespeare was an English playwright.", "William Shakespeare was an English playwright, poet and actor.", "SUPPORTED")
add (S7, "The Eiffel Tower is in Paris.", "The Eiffel Tower is a wrought-iron lattice tower on the Champ de Mars in Paris, France.", "SUPPORTED")
add (S7, "Neil Armstrong was an American astronaut.",
     "Neil Armstrong was an American astronaut and aeronautical engineer who was the first person to walk on the Moon.", "SUPPORTED")
add (S7, "Jupiter is the largest planet in the Solar System.", "Jupiter is the fifth planet from the Sun and the largest in the Solar System.", "SUPPORTED")

# ---------------------------------------------------------------- 8. controls: the sentence directly contradicts the claim
S8 = "8 control: contradicts"
add (S8, "Marie Curie was born in Germany.", "Marie Curie was born in Warsaw, Poland, in 1867.", "REFUTED")
add (S8, "The Titanic sank in 1920.", "The Titanic was a British passenger liner that sank in the North Atlantic Ocean in April 1912 after striking an iceberg.", "REFUTED")
add (S8, "The Berlin Wall fell in 1975.", "The Berlin Wall fell on 9 November 1989.", "REFUTED")
add (S8, "World War II ended in 1950.", "World War II ended in 1945 with the surrender of Germany and Japan.", "REFUTED")
add (S8, "The Eiffel Tower is in London.", "The Eiffel Tower is a wrought-iron lattice tower on the Champ de Mars in Paris, France.", "REFUTED")
add (S8, "Albert Einstein was born in France.", "Albert Einstein was born in Ulm, in the Kingdom of Wurttemberg in the German Empire, in 1879.", "REFUTED")
add (S8, "Mount Everest is in Africa.", "Mount Everest is Earth's highest mountain above sea level, located in the Himalayas of Asia.", "REFUTED")
add (S8, "Jupiter is the smallest planet in the Solar System.", "Jupiter is the fifth planet from the Sun and the largest in the Solar System.", "REFUTED")
