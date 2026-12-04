"""which API key and settings a piece of work uses: the main app, or the live video module

two profiles:
- "default": everything in the app. its Groq key is GROQ_API_KEY (OpenRouter: OPENROUTER_API_KEY), claims use the hosted model when
  one is set up
- "live": the live video fact-checker. its Groq key is GROQ_API_KEY_LIVE (OpenRouter: OPENROUTER_API_KEY_LIVE); when that is empty it
  falls back to the main key. claims come from the rule-based splitter unless FACTLENS_LIVE_CLAIM_LLM=1

the live module switches itself on with `with use_profile ("live"):` around its work. the profile is a context variable, so it follows the
code that runs inside that block. a thread started inside the block does NOT inherit it by itself: use submit () / map_in_context ()
below (the app's own thread pools do) so the work in the thread keeps the profile.

separate keys help to see what each part of the app uses. rate limits belong to the Groq organization, so two keys of one organization
share the same limits.
"""

import contextvars
import os

_PROFILE = contextvars.ContextVar ("factlens_llm_profile", default = "default")

def current ():
    return _PROFILE.get ()

class use_profile:
    def __init__ (self, name):
        self.name = name
        self.token = None
    def __enter__ (self):
        self.token = _PROFILE.set (self.name)
        return self
    def __exit__ (self, *exc_info):
        _PROFILE.reset (self.token)
        return False

def key_names (key_env):
    # environment names to look for, most specific first: the live profile asks for GROQ_API_KEY_LIVE, then GROQ_API_KEY
    if current () == "live":
        return [key_env + "_LIVE", key_env]
    return [key_env]

def api_key (key_env):
    # the key of the current profile for a provider whose main key variable is `key_env`, "" when none is set
    for name in key_names (key_env):
        value = os.environ.get (name, "").strip ()
        if value:
            return value
    return ""

def claims_use_model ():
    # False for the live module (rule-based claims) unless FACTLENS_LIVE_CLAIM_LLM=1
    return not (current () == "live" and os.environ.get ("FACTLENS_LIVE_CLAIM_LLM", "0") != "1")

def wants_urdu_display ():
    # False for the live module: the page shows the English claim and the Urdu transcript, so the pipeline need not translate every claim and
    # every opinion sentence back into Urdu (one Groq call each). FACTLENS_LIVE_URDU_DISPLAY=1 turns it back on
    return current () != "live" or os.environ.get ("FACTLENS_LIVE_URDU_DISPLAY", "0") == "1"

def tries_other_readings ():
    # False for the live module: when a one-claim urdu sentence is undecided the app re-checks it with other readings of the Urdu (another
    # model call and up to two more full evidence searches, 5-10 s). worth it in the text checker, too slow while a video plays.
    # FACTLENS_LIVE_OTHER_READINGS=1 turns it back on
    return current () != "live" or os.environ.get ("FACTLENS_LIVE_OTHER_READINGS", "0") == "1"

def submit (pool, function, *args, **kwargs):
    # pool.submit that runs the function with the CALLER's profile (a copy of the caller's context)
    return pool.submit (contextvars.copy_context ().run, function, *args, **kwargs)

def map_in_context (pool, function, items):
    # pool.map that runs the function for each item with the caller's profile. the contexts are copied here, in the caller's thread
    items = list (items)
    contexts = [contextvars.copy_context () for _ in items]
    return pool.map (lambda pair: pair [0].run (function, pair [1]), list (zip (contexts, items)))
