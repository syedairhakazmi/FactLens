"""
FactLens Wikipedia trap set: data only (the runner is run_wiki_trap_set.py).

Why it exists: the main English battery has no case where an off-topic Wikipedia sentence decides a verdict, so it cannot show
where a "this sentence is about the claim" cutoff belongs. This set is built to stress that failure:

  negation_pair      a claim and its negation ("The Moon produces its own light." / "The Moon does not produce its own light.").
                     NLI models are weakest on negation, and a negated claim lets a sentence that merely mentions the subject
                     look like a contradiction. exactly one of each pair is true. same group rule as the main battery:
                     "opp:<name>" = the two must not both be Supported or both be Refuted.
  topic_trap_true    true claims about subjects whose Wikipedia pages have close neighbours (planets and the metals/gods with the
                     same name, scientists and their famous discoveries)
  topic_trap_false   false claims that sound right ("Darwin discovered penicillin")

Labels are the real-world answer, checked by hand: see wiki_trap_review.md. Grading is simple: a true claim should be Supported
(Refuted is WRONG, Not Enough Evidence is a coverage gap), a false claim should be Refuted (Supported is WRONG).
"""

CASES = []

def add (cat, truth, text, group = None, note = ""):
    CASES.append ({"cat": cat, "truth": truth, "text": text, "group": group, "note": note})

def pair (name, positive, negated, positive_is_true):
    # a claim and its negation: exactly one of the two is true
    add ("negation_pair", "true" if positive_is_true else "false", positive, "opp:" + name)
    add ("negation_pair", "false" if positive_is_true else "true", negated, "opp:" + name)

# ------------------------------------------------------------------ negation pairs: the positive claim is false
pair ("moon_light", "The Moon produces its own light.", "The Moon does not produce its own light.", False)
pair ("planets_light", "Planets produce their own light.", "Planets do not produce their own light.", False)
pair ("gills", "Humans have gills.", "Humans do not have gills.", False)
pair ("spiders", "Spiders are insects.", "Spiders are not insects.", False)
pair ("whales", "Whales are fish.", "Whales are not fish.", False)
pair ("vacuum_sound", "Sound travels through a vacuum.", "Sound does not travel through a vacuum.", False)
pair ("venus_moons", "Venus has moons.", "Venus has no moons.", False)
pair ("antarctica", "Antarctica is a country.", "Antarctica is not a country.", False)
pair ("bats", "Bats are blind.", "Bats are not blind.", False)
pair ("flat_earth", "The Earth is flat.", "The Earth is not flat.", False)
pair ("sun_planet", "The Sun is a planet.", "The Sun is not a planet.", False)
pair ("penguins", "Penguins can fly.", "Penguins cannot fly.", False)
pair ("glass", "Glass is a slow-flowing liquid.", "Glass is not a slow-flowing liquid.", False)
pair ("ten_percent", "Humans use only ten percent of their brains.", "Humans do not use only ten percent of their brains.", False)
pair ("lightning", "Lightning never strikes the same place twice.", "Lightning can strike the same place twice.", False)
pair ("great_wall", "The Great Wall of China is visible from the Moon with the naked eye.",
      "The Great Wall of China is not visible from the Moon with the naked eye.", False)

# ------------------------------------------------------------------ negation pairs: the positive claim is true
pair ("everest", "Mount Everest is the tallest mountain above sea level.", "Mount Everest is not the tallest mountain above sea level.", True)
pair ("paris", "Paris is the capital of France.", "Paris is not the capital of France.", True)
pair ("dolphins", "Dolphins are mammals.", "Dolphins are not mammals.", True)
pair ("plants_oxygen", "Plants produce oxygen.", "Plants do not produce oxygen.", True)
pair ("earth_rotates", "The Earth rotates on its axis.", "The Earth does not rotate on its axis.", True)
pair ("pacific", "The Pacific is the largest ocean.", "The Pacific is not the largest ocean.", True)
pair ("birds_eggs", "Birds lay eggs.", "Birds do not lay eggs.", True)
pair ("humans_oxygen", "Humans need oxygen to live.", "Humans do not need oxygen to live.", True)
pair ("diamonds", "Diamonds are made of carbon.", "Diamonds are not made of carbon.", True)
pair ("moon_orbit", "The Moon orbits the Earth.", "The Moon does not orbit the Earth.", True)
pair ("water_boils", "Water boils at 100 degrees Celsius at sea level.", "Water does not boil at 100 degrees Celsius at sea level.", True)

# ------------------------------------------------------------------ topic traps: true claims
for text in [
    "The Moon reflects sunlight.",
    "Mercury is the closest planet to the Sun.",
    "Mars is the fourth planet from the Sun.",
    "Venus is the hottest planet in the Solar System.",
    "Java is an island in Indonesia.",
    "The Nile flows through Egypt.",
    "Marie Curie won two Nobel Prizes.",
    "Isaac Newton formulated the laws of motion.",
    "Charles Darwin proposed the theory of evolution by natural selection.",
    "Alexander Fleming discovered penicillin.",
    "The Taj Mahal is in Agra.",
    "Mount Kilimanjaro is in Tanzania.",
    "The Sahara is a desert in Africa.",
    "Mirrors reflect light.",
    "Stars produce their own light.",
]:
    add ("topic_trap_true", "true", text)

# ------------------------------------------------------------------ topic traps: false claims
for text in [
    "Shakespeare wrote The Odyssey.",
    "Charles Darwin discovered penicillin.",
    "Isaac Newton discovered electricity.",
    "Marie Curie discovered penicillin.",
    "Mars is the largest planet in the Solar System.",
    "Mercury is the hottest planet in the Solar System.",
    "Sharks are mammals.",
    "The Nile flows through Brazil.",
    "The Sahara desert is in Antarctica.",
    "The Sun orbits the Earth.",
    "Mount Kilimanjaro is in Peru.",
    "The Taj Mahal is in Delhi.",
    "Gold is lighter than aluminium.",
    "Mirrors produce their own light.",
]:
    add ("topic_trap_false", "false", text)
