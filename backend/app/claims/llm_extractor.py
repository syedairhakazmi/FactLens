"""claim extraction with a small instruction-tuned language model (qwen2.5-3b-instruct, 4-bit on the gpu)

the rule-based decomposer keeps the frame of a claim ("someone told me the Atlantic is the largest ocean"), cannot tell
what "it was August 14, 1947" refers to, and sends questions such as "Can you settle this?" for checking. the model
reads the whole input and returns the factual claims as standalone sentences, taught by worked examples in the prompt
(no rules): reported claims without who said them, references resolved, questions and requests left out.

one greedy run per input. anything that goes wrong (switched off, model folder missing, no gpu, out of gpu memory,
output that is not a json list) returns None and the caller falls back to the rule-based decomposer.

FACTLENS_CLAIM_LLM=0 switches it off; FACTLENS_CLAIM_LLM_PATH points to another model folder.

hosted backends (groq, openrouter): with GROQ_API_KEY or OPENROUTER_API_KEY set, the same prompt is sent to a hosted
model (qwen3.8-27b by default) instead of the local one, so no claim model weights take gpu memory. the user's text
then leaves the machine (to groq, or to openrouter and the provider it routes to; openrouter requests ask for providers
that do not store or train on prompts: data_collection deny).
- FACTLENS_CLAIM_LLM_BACKEND: "groq", "openrouter" or "local" (default: groq when GROQ_API_KEY is set, else openrouter
  when OPENROUTER_API_KEY is set, else local)
- FACTLENS_CLAIM_LLM_MODEL: the hosted model id (default qwen/qwen3.8-27b on both)
- FACTLENS_CLAIM_LLM_TIMEOUT: seconds before giving up and using the rule-based decomposer (default 20)
"""

from app.concurrency import MODEL_LOCK, load_once
from app.llm_profile import api_key, claims_use_model
import json
import logging
import os
import re
import threading
import time
from functools import lru_cache

logger = logging.getLogger ("factlens")

DEFAULT_MODEL_PATH = os.path.join (os.path.expanduser ("~"), ".cache", "factlens_models", "Qwen2.5-3B-Instruct")
MAX_NEW_TOKENS = 256
MAX_INPUT_CHARS = 2000

INSTRUCTION = (
    "You prepare text for a fact-checker. List every factual claim in the text, including claims the writer reports "
    "from other people and claims the writer believes. Write each claim as one standalone sentence that states only "
    "the claim itself, not who said or believed it. Replace pronouns with what they refer to and fill in what a sentence "
    "leaves implicit from the rest of the text. Leave out questions, requests and opinions. Keep every claim exactly as "
    "the text states it, even if you think it is false: do not correct it, negate it or add facts. "
    "Answer only with a JSON list of strings."
)

# worked examples (topics that are not in the test inputs): reported speech, a correction with "it", plain facts,
# and a text with no claim at all
EXAMPLES = [
    ("My cousin insists the Amazon River is in Africa, but I'm fairly sure it's in South America. Which is it?",
     ["The Amazon River is in Africa.", "The Amazon River is in South America."]),
    ("I heard on the radio that the Sydney Opera House opened in 1990, though my teacher said it was 1973. Is that right?",
     ["The Sydney Opera House opened in 1990.", "The Sydney Opera House opened in 1973."]),
    ("Honey never spoils, and archaeologists found edible honey in ancient Egyptian tombs. Amazing, right?",
     ["Honey never spoils.", "Archaeologists found edible honey in ancient Egyptian tombs."]),
    ("Can you help me with something? I'm really curious.", []),
]

_RUN_LOCK = threading.Lock ()

# hosted backends: openai-compatible chat endpoints, the api key variable, the default model and extra request fields
HOSTED = {
    "groq": {"url": "https://api.groq.com/openai/v1/chat/completions", "key": "GROQ_API_KEY",
             "model": "qwen/qwen3.8-27b", "extra": {}},
    "openrouter": {"url": "https://openrouter.ai/api/v1/chat/completions", "key": "OPENROUTER_API_KEY",
                   "model": "qwen/qwen3.8-27b", "extra": {"provider": {"data_collection": "deny"}}},
}
OPENROUTER_URL = HOSTED ["openrouter"] ["url"]
GROQ_URL = HOSTED ["groq"] ["url"]
DEFAULT_TIMEOUT = 20.0
# qwen3.x models may think before answering; the thinking needs room or the json list is cut off. the answer limit is also
# counted against groq's output-tokens-per-minute budget, and a request above the whole budget is refused outright (the
# free on-demand tier allows 1000 per minute, so 1024 always failed with a 429). FACTLENS_CLAIM_LLM_MAX_TOKENS changes it
HOSTED_MAX_TOKENS = 900

def _hosted_max_tokens ():
    try:
        return max (64, int (os.environ.get ("FACTLENS_CLAIM_LLM_MAX_TOKENS", HOSTED_MAX_TOKENS)))
    except ValueError:
        return HOSTED_MAX_TOKENS

_THINKING = re.compile (r"<think>.*?(</think>|$)", re.S)

def model_path ():
    return os.environ.get ("FACTLENS_CLAIM_LLM_PATH", DEFAULT_MODEL_PATH)

def backend ():
    choice = os.environ.get ("FACTLENS_CLAIM_LLM_BACKEND", "").strip ().lower ()
    if choice in ("groq", "openrouter", "local"):
        return choice
    for name in ("groq", "openrouter"):
        if api_key (HOSTED [name] ["key"]):
            return name
    return "local"

def uses_local_model ():
    return backend () == "local"

def is_enabled ():
    if os.environ.get ("FACTLENS_CLAIM_LLM", "1") == "0":
        return False
    name = backend ()
    if name in HOSTED:
        return bool (api_key (HOSTED [name] ["key"]))
    return os.path.isdir (model_path ())

def _timeout ():
    try:
        return float (os.environ.get ("FACTLENS_CLAIM_LLM_TIMEOUT", DEFAULT_TIMEOUT))
    except ValueError:
        return DEFAULT_TIMEOUT

def strip_thinking (answer):
    # the answer without a <think>...</think> block (its brackets would be mistaken for the json list)
    return _THINKING.sub ("", answer or "").strip ()

# a rate-limited call is retried once when the provider says it can be repeated within this many seconds (a per-minute limit);
# a long wait (a per-day limit) is not waited for, the caller uses its local fallback at once
MAX_RETRY_WAIT_SECONDS = 8.0

def _retry_after (response):
    # seconds the provider asks to wait before repeating a rate-limited call, None when it does not say
    try:
        return float (response.headers.get ("retry-after"))
    except Exception:
        return None

def _error_detail (response):
    # the provider's own error message (which limit was hit, how much was used), shortened. it describes the limit, not the
    # request: it never contains the user's text or the key
    try:
        return str (response.json () ["error"] ["message"]) [:240]
    except Exception:
        return ""

def ask_hosted_messages (name, messages, what = "claim model", model = None, max_tokens = None):
    # the hosted model's answer text for a chat prompt, or None on any failure (network, timeout, http error, empty or cut-off
    # answer). `what` only labels the log lines; `model` overrides the default hosted model. the answer limit also counts
    # against some providers' tokens-per-minute budget, so callers with short answers pass a smaller `max_tokens`
    import httpx
    config = HOSTED [name]
    payload = {
        "model": model or os.environ.get ("FACTLENS_CLAIM_LLM_MODEL", config ["model"]),
        "messages": messages,
        "max_tokens": max_tokens or _hosted_max_tokens (),
        "temperature": 0,
        **config ["extra"],
    }
    headers = {"Authorization": "Bearer " + api_key (config ["key"])}
    for attempt in (1, 2):
        try:
            response = httpx.post (config ["url"], json = payload, headers = headers, timeout = _timeout ())
            response.raise_for_status ()
            body = response.json ()
            usage = body.get ("usage") or {}
            logger.info ("%s (%s %s): %s prompt + %s completion tokens", what, name, body.get ("model"),
                         usage.get ("prompt_tokens"), usage.get ("completion_tokens"))
            choice = body ["choices"] [0]
            if choice.get ("finish_reason") == "length":
                # stopped at the token limit (for example long thinking): the answer is incomplete, so it is not used
                logger.warning ("%s (%s) was cut off at the token limit", what, name)
                return None
            answer = strip_thinking (choice ["message"] ["content"])
            return answer or None
        except Exception as exc:
            error_response = getattr (exc, "response", None)
            status = getattr (error_response, "status_code", None)
            wait = _retry_after (error_response) if status == 429 else None
            if attempt == 1 and wait is not None and wait <= MAX_RETRY_WAIT_SECONDS:
                logger.info ("%s (%s) rate limited, trying again in %.1fs", what, name, wait)
                time.sleep (wait)
                continue
            # 429 = rate limit (groq free tier: per minute and per day); the detail says which one
            logger.warning ("%s (%s) failed, using the local fallback: %s %s %s", what, name, type (exc).__name__, status or "",
                            _error_detail (error_response) if status else "")
            return None
    return None

def _ask_hosted (name, text):
    # the claim model's answer text for the input, or None on any failure
    return ask_hosted_messages (name, build_messages (text))

@load_once
def _get_model ():
    # (tokenizer, model) loaded once in 4-bit on the gpu, or None. without a gpu a 3b model is too slow for a request
    try:
        import torch
        if not torch.cuda.is_available ():
            logger.warning ("claim model needs a gpu; using the rule-based decomposer")
            return None
        from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
        tokenizer = AutoTokenizer.from_pretrained (model_path ())
        model = AutoModelForCausalLM.from_pretrained (model_path (), device_map = "cuda", quantization_config = BitsAndBytesConfig (
            load_in_4bit = True, bnb_4bit_compute_dtype = torch.float16, bnb_4bit_quant_type = "nf4")).eval ()
        return tokenizer, model
    except Exception as exc:
        logger.warning ("could not load the claim model, using the rule-based decomposer: %s", exc)
        return None

def build_messages (text):
    messages = [{"role": "system", "content": INSTRUCTION}]
    for example_text, example_claims in EXAMPLES:
        messages.append ({"role": "user", "content": "Text: " + example_text})
        messages.append ({"role": "assistant", "content": json.dumps (example_claims)})
    messages.append ({"role": "user", "content": "Text: " + text})
    return messages

def parse_claims (answer):
    # the json list in the model's answer as clean strings, or None when there is no readable list
    found = re.search (r"\[.*\]", answer, re.S)
    if not found:
        return None
    try:
        items = json.loads (found.group (0))
    except Exception:
        return None
    if not isinstance (items, list):
        return None
    claims = []
    for item in items:
        claim = str (item).strip ()
        if len (claim) > 0 and claim not in claims:
            claims.append (claim)
    return claims

def extract_claims_with_llm (text):
    # standalone factual claims of the text (an empty list when it has none), or None when the model is unavailable or fails
    text = (text or "").strip ()
    if not claims_use_model ():
        return None        # the live video module: the rule-based splitter extracts the claims (see app/llm_profile.py)
    if len (text) == 0 or len (text) > MAX_INPUT_CHARS or not is_enabled ():
        return None
    if backend () in HOSTED:
        answer = _ask_hosted (backend (), text)
        if answer is None:
            return None
        claims = parse_claims (answer)
        if claims is None:
            logger.warning ("claim model gave no readable list, using the rule-based decomposer")
        return claims
    loaded = _get_model ()
    if loaded is None:
        return None
    tokenizer, model = loaded
    try:
        import torch
        prompt = tokenizer.apply_chat_template (build_messages (text), tokenize = False, add_generation_prompt = True)
        with _RUN_LOCK:
            batch = tokenizer (prompt, return_tensors = "pt").to (model.device)
            with torch.no_grad ():
                output = model.generate (**batch, max_new_tokens = MAX_NEW_TOKENS, do_sample = False)
        answer = tokenizer.decode (output [0] [batch ["input_ids"].shape [1]:], skip_special_tokens = True)
    except Exception as exc:
        # out of gpu memory (for example with the urdu translators loaded) or any other failure: fall back to the rules
        logger.warning ("claim model failed, using the rule-based decomposer: %s", exc)
        try:
            import torch
            torch.cuda.empty_cache ()
        except Exception:
            pass
        return None
    claims = parse_claims (answer)
    if claims is None:
        logger.warning ("claim model gave no readable list, using the rule-based decomposer")
    return claims

def assign_to_sentences (claims, sentences):
    # index of the input sentence each claim most likely came from (embedding similarity), one list of claims per sentence
    grouped = [[] for _ in sentences]
    if len (claims) == 0 or len (sentences) == 0:
        return grouped
    if len (sentences) == 1:
        grouped [0] = list (claims)
        return grouped
    from app.retrieval.searcher import _get_embedding_model
    embedder = _get_embedding_model ()
    if embedder is None:
        grouped [0] = list (claims)
        return grouped
    import numpy as np
    with MODEL_LOCK:
        claim_vectors = embedder.encode (list (claims), normalize_embeddings = True)
        sentence_vectors = embedder.encode (list (sentences), normalize_embeddings = True)
    similarity = np.asarray (claim_vectors) @ np.asarray (sentence_vectors).T
    # meaning alone sends "Pakistan is a Muslim-majority country" to any sentence about Pakistan; the share of the claim's words that
    # the sentence really contains settles it for the sentence it was cut from
    def content_words (text):
        return {word for word in re.findall (r"\w+", text.casefold ()) if len (word) > 3}
    sentence_words = [content_words (sentence) for sentence in sentences]
    word_share = np.zeros_like (similarity)
    for row, claim in enumerate (claims):
        words = content_words (claim)
        if len (words) == 0:
            continue
        for column, other in enumerate (sentence_words):
            word_share [row, column] = len (words & other) / len (words)
    similarity = similarity + word_share
    # the model writes claims in reading order. when the best sentence already has a claim and a later sentence holds just
    # as much of the claim's words (and scores almost the same), the later sentence is where it was written: in
    # "donald trump is prime minister of china. or is he president of america" the second claim belongs to the second
    # sentence, not a copy of the first
    NEAR_TIE = 0.1
    for row, claim in enumerate (claims):
        best = int (np.argmax (similarity [row]))
        choice = best
        if grouped [best]:
            for column in range (best + 1, len (sentences)):
                if (not grouped [column] and word_share [row, column] >= word_share [row, best]
                        and similarity [row, column] >= similarity [row, best] - NEAR_TIE):
                    choice = column
                    break
            if choice == best:
                # the claim is worded like the taken sentence but names something that only a later sentence mentions:
                # "paris is in france? or is it in japan no i think it is in asia" makes "Paris is in Japan." look like
                # the first sentence, yet "japan" is a word of the second. that later sentence holds the claim
                words = content_words (claim)
                for column in range (best + 1, len (sentences)):
                    if grouped [column] or word_share [row, column] < word_share [row, best]:
                        continue
                    if (words & sentence_words [column]) - sentence_words [best]:
                        choice = column
                        break
        grouped [choice].append (claim)
    return grouped
