"""Standalone claims for one line of a video, in one hosted-model call (the live video check only)

The text checker sends the whole typed input to the hosted claim model once and gets back standalone claims
(app.claims.llm_extractor). Narration needs that more than typed text ("It took tens of millions of years", "that cloud",
"the leftovers"), but one call per sentence costs too much. This module makes one call per checked line: the sentences that
finish on that line, with the sentences spoken just before them as context, become standalone claims.

It only reuses the shared hosted-model helpers (the request, the json parsing); the text checker does not use this module and
is not changed by it. Runs with the live key (GROQ_API_KEY_LIVE, else GROQ_API_KEY). Returns None on any failure (switched off,
no key, network, timeout, unreadable answer) and the caller uses the rule-based splitter as before.

FACTLENS_LIVE_LINE_CLAIMS=0 switches it off.
"""

import json
import os

from app.llm_profile import use_profile

INSTRUCTION = (
    "You prepare spoken narration from a video for a fact-checker. You get the sentences said just before (context) and the "
    "current sentences. List every factual claim in the current sentences only; the context is there to understand them. "
    "Write each claim as one standalone sentence: replace pronouns and vague references such as 'it', 'they', 'that' or "
    "'the leftovers' with what they refer to, taken from the context or the current sentences. Leave out questions, "
    "opinions, filler and pieces of sentences that state nothing. Keep every claim exactly as the narration states it, even "
    "if you think it is false: do not correct it, negate it or add facts. Answer only with a JSON list of strings."
)

# worked examples on topics that are not in the test videos: a pronoun resolved from the context, a vague noun resolved,
# filler left out, and a line with no claim
EXAMPLES = [
    ("The Great Wall of China runs across the north of the country.", "It took centuries to build. Amazing, right?",
     ["The Great Wall of China took centuries to build."]),
    ("Honey bees live in large colonies.", "Each one has a single queen. And the workers? They are all female.",
     ["Each honey bee colony has a single queen.", "Honey bee workers are all female."]),
    ("Mount Everest is the highest mountain on Earth.", "So, let's take a closer look.", []),
]

MAX_INPUT_CHARS = 2000

def is_enabled ():
    if os.environ.get ("FACTLENS_LIVE_LINE_CLAIMS", "1") == "0":
        return False
    from app.claims import llm_extractor
    with use_profile ("live"):
        return llm_extractor.backend () in llm_extractor.HOSTED and llm_extractor.is_enabled ()

def _turn (context, text):
    return "Context: " + (context.strip () or "(none)") + "\nCurrent: " + text.strip ()

def build_messages (text, context = ""):
    messages = [{"role": "system", "content": INSTRUCTION}]
    for example_context, example_text, example_claims in EXAMPLES:
        messages.append ({"role": "user", "content": _turn (example_context, example_text)})
        messages.append ({"role": "assistant", "content": json.dumps (example_claims)})
    messages.append ({"role": "user", "content": _turn (context, text)})
    return messages

def standalone_claims (text, context = ""):
    # the standalone claims of the current sentences (an empty list when they state nothing), or None when unavailable or failed
    text = (text or "").strip ()
    if not text or len (text) + len (context or "") > MAX_INPUT_CHARS:
        return None
    try:
        if not is_enabled ():
            return None
        from app.claims import llm_extractor
        with use_profile ("live"):
            answer = llm_extractor.ask_hosted_messages (llm_extractor.backend (), build_messages (text, context), what = "live line claims")
        if answer is None:
            return None
        return llm_extractor.parse_claims (answer)
    except Exception:
        return None
