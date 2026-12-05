# FactLens: model loading, Qwen, hardware and performance

All numbers below were measured on 2026-12-02 on the machine described in section 3, using the current code
(the pre-zip files restored, plus the Wikipedia context step, related information and Qwen claim extraction).

---

## 1. Model loading and initialization

**Short answer: everything is loaded at application startup (warm-up).** Each model is behind a load-once function
(`lru_cache` or a module-level singleton), so the first call loads it and later calls reuse it. The startup warm-up
(`warm_up_models` in `backend/app/api/main.py`) calls those functions on purpose so no user request pays the load time.
Startup takes ~70 s without Qwen and ~100 s with Qwen. `FACTLENS_WARMUP=0` skips the warm-up, and then each model loads
on the first request that needs it.

Startup order (chosen so the models used on every claim get GPU memory first and Qwen last):

```python
# backend/app/api/main.py
@app.on_event ("startup")
def warm_up_models ():
    if os.environ.get ("FACTLENS_WARMUP", "1") == "0":
        return
    # 1. coreference first
    from app.coreference.resolver import _get_model as _load_coreference
    _load_coreference ()
    # 2. one english + one urdu sample through the whole pipeline, with the claim model held back
    #    (loads subjectivity, bge, deberta nli, ms-marco relevance, indictrans2)
    os.environ ["FACTLENS_CLAIM_LLM"] = "0"
    for sample in ["Paris is the capital of France.", "پیرس فرانس کا دارالحکومت ہے۔"]:
        analyze_pipeline (AnalyzeRequest (text = sample))
    # (setting restored afterwards)
    # 3. qwen last
    extract_claims_with_llm ("The Eiffel Tower is in Paris.")
    # 4. nllb (english -> urdu)
    translate_many (["The warm-up sentence."], "en", "ur")
```

### Qwen 3B: `backend/app/claims/llm_extractor.py`
```python
DEFAULT_MODEL_PATH = ~/.cache/factlens_models/Qwen2.5-3B-Instruct

@lru_cache (maxsize = 1)
def _get_model ():
    import torch
    if not torch.cuda.is_available ():
        return None                      # too slow on cpu: rule-based decomposer is used instead
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
    tokenizer = AutoTokenizer.from_pretrained (model_path ())
    model = AutoModelForCausalLM.from_pretrained (model_path (), device_map = "cuda",
        quantization_config = BitsAndBytesConfig (load_in_4bit = True, bnb_4bit_compute_dtype = torch.float16,
                                                  bnb_4bit_quant_type = "nf4")).eval ()
    return tokenizer, model
```

### FastCoref (LingMess, 590M parameters): `backend/app/coreference/resolver.py`
```python
from fastcoref import LingMessCoref        # attention patched to "eager" at import time

@lru_cache (maxsize = 1)
def _get_model ():
    return LingMessCoref ()                # default device: cuda if available; full precision (fp32)
```
Used twice: on the input text (pronouns in the user's claim) and on Wikipedia page context (`wiki_context.py`, all
candidate sentences of a claim in one `predict (texts = [...])` call).

### DeBERTa NLI and ms-marco relevance: `backend/app/verification/verifier.py`
```python
_NLI_MODEL_NAME = "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli"

@lru_cache (maxsize = 1)
def _get_model ():
    model = CrossEncoder (_NLI_MODEL_NAME)          # sentence-transformers
    if str (model.model.device).startswith ("cuda"):
        model.model.half ()                          # fp16 after loading in fp32
    return model

_RELEVANCE_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"

@lru_cache (maxsize = 1)
def _get_relevance_model ():
    return CrossEncoder (_RELEVANCE_MODEL_NAME)
```

### BGE embeddings: `backend/app/retrieval/searcher.py`
```python
@lru_cache (maxsize = 1)
def _get_embedding_model ():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer ("BAAI/bge-base-en-v1.5")
```
Corpus embeddings are precomputed (`data/*_embeddings.npy`); at request time only the claim (and Wikipedia sentences)
are embedded.

### Subjectivity classifier (claim detector): `backend/app/claims/detector.py`
```python
_SUBJECTIVITY_MODEL = "GroNLP/mdebertav3-subjectivity-english"

@lru_cache (maxsize = 1)
def _get_model ():
    from transformers import pipeline
    return pipeline ("text-classification", model = _SUBJECTIVITY_MODEL, top_k = None)
```

### IndicTrans2 (Urdu -> English): `backend/app/translation/indictrans.py`
```python
INDICTRANS_MODEL = "ai4bharat/indictrans2-indic-en-1B"

class IndicTransTranslator:
    def __init__ (self, device = None, batch_size = 16, num_beams = 2):
        device = "cuda" if torch.cuda.is_available () else "cpu"
        dtype = torch.float16 if device == "cuda" else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained (INDICTRANS_MODEL, trust_remote_code = True)
        self.model = AutoModelForSeq2SeqLM.from_pretrained (INDICTRANS_MODEL, trust_remote_code = True, dtype = dtype).to (device)

def get_shared_indictrans ():               # module singleton, created once under a lock
```

### NLLB (English -> Urdu, display only): `backend/app/translation/nllb.py`
```python
NLLB_MODEL = "facebook/nllb-200-distilled-600M"

class NllbTranslator:
    def __init__ (self, device = None, batch_size = 16, num_beams = 2):
        dtype = torch.float16 if device == "cuda" else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained (NLLB_MODEL)
        self.model = AutoModelForSeq2SeqLM.from_pretrained (NLLB_MODEL, dtype = dtype).to (device)

def get_shared_translator ():               # module singleton
```

### GPU memory per model (measured at startup, in load order)

| Model | Precision | GPU memory |
|---|---|---|
| FastCoref (LingMess, 590M) | fp32 | 2,335 MB |
| BGE-base embeddings | fp32 | 450 MB |
| DeBERTa-v3-large NLI | fp16 (loaded fp32, then halved) | 1,908 MB |
| ms-marco MiniLM relevance | fp32 | ~12 MB |
| Subjectivity (mDeBERTa-v3) | fp32 | not measured separately |
| IndicTrans2 1B | fp16 | card already full |
| Qwen2.5-3B-Instruct | 4-bit nf4 | card already full (~2.2 GB when measured alone) |
| NLLB-600M | fp16 | card already full |

**PyTorch allocated 10.35 GB with Qwen on, 8.17 GB with Qwen off, on a 6.44 GB card.** Windows keeps the overflow in
system RAM ("shared GPU memory") and moves it back and forth, which makes every GPU model several times slower.
With Qwen off and the Urdu translators not loaded, everything fits.

---

## 2. Qwen claim extraction

- **Model:** `Qwen/Qwen2.5-3B-Instruct`, 4-bit (bitsandbytes nf4), fp16 compute, on the GPU only.
- **Used for:** claim decomposition only. Nothing else in the pipeline uses Qwen.
- **Decoding:** greedy (`do_sample = False`), one run per input (no sampling / voting).
- **Limits:** input up to `MAX_INPUT_CHARS = 2000` characters of text (longer input -> rule-based decomposer);
  output up to `MAX_NEW_TOKENS = 256` tokens. The prompt with its 4 worked examples is ~600 tokens before the input.
- **Fallback:** switched off (`FACTLENS_CLAIM_LLM=0`), model folder missing, no GPU, any exception (including CUDA out
  of memory), or output that is not a JSON list -> `None`, and the rule-based (spaCy) decomposer is used.

Inference function:
```python
def extract_claims_with_llm (text):
    text = (text or "").strip ()
    if len (text) == 0 or len (text) > MAX_INPUT_CHARS or not is_enabled ():
        return None
    loaded = _get_model ()
    if loaded is None:
        return None
    tokenizer, model = loaded
    try:
        prompt = tokenizer.apply_chat_template (build_messages (text), tokenize = False, add_generation_prompt = True)
        with _RUN_LOCK:
            batch = tokenizer (prompt, return_tensors = "pt").to (model.device)
            with torch.no_grad ():
                output = model.generate (**batch, max_new_tokens = MAX_NEW_TOKENS, do_sample = False)
        answer = tokenizer.decode (output [0] [batch ["input_ids"].shape [1]:], skip_special_tokens = True)
    except Exception:
        torch.cuda.empty_cache ()
        return None
    return parse_claims (answer)       # json list -> list of strings, or None
```

Prompt (system message + 4 worked examples as user/assistant turns + the input):
```text
SYSTEM:
You prepare text for a fact-checker. List every factual claim in the text, including claims the writer reports
from other people and claims the writer believes. Write each claim as one standalone sentence that states only
the claim itself, not who said or believed it. Replace pronouns with what they refer to and fill in what a sentence
leaves implicit from the rest of the text. Leave out questions, requests and opinions. Keep every claim exactly as
the text states it, even if you think it is false: do not correct it, negate it or add facts.
Answer only with a JSON list of strings.

USER: Text: My cousin insists the Amazon River is in Africa, but I'm fairly sure it's in South America. Which is it?
ASSISTANT: ["The Amazon River is in Africa.", "The Amazon River is in South America."]

USER: Text: I heard on the radio that the Sydney Opera House opened in 1990, though my teacher said it was 1973. Is that right?
ASSISTANT: ["The Sydney Opera House opened in 1990.", "The Sydney Opera House opened in 1973."]

USER: Text: Honey never spoils, and archaeologists found edible honey in ancient Egyptian tombs. Amazing, right?
ASSISTANT: ["Honey never spoils.", "Archaeologists found edible honey in ancient Egyptian tombs."]

USER: Text: Can you help me with something? I'm really curious.
ASSISTANT: []

USER: Text: <the user's text, in English; Urdu input is translated first>
```

Known issue: for "Water boils at 100 degrees Celsius at sea level." the 4-bit model writes a junk word into the claim
("Water boils at  forget 100 ...") even with greedy decoding.

---

## 3. Hardware

| Part | Value |
|---|---|
| GPU | NVIDIA GeForce RTX 3050 6GB Laptop GPU (6,144 MiB, driver 572.40 / 32.0.15.7240, CUDA 12.8) |
| Integrated GPU | Intel Graphics |
| CPU | Intel Core 5 210H, 8 cores / 12 threads |
| System RAM | 15.6 GB |
| OS | Windows 11 Home (WDDM driver model: GPU memory overflow goes to shared system RAM instead of failing) |
| Software | Python 3.11, PyTorch 2.11.0+cu128, transformers 4.57.6, bitsandbytes 0.50.2 |

---

## 4. Current performance measurements

Per-stage times in seconds, measured with the real `/api/analyze` after the normal startup warm-up. Wikipedia answers
were already cached on disk for these claims, so network time is ~0.

**Configuration A: current default (Qwen on, every model loaded, GPU overloaded: 10.35 GB on 6.44 GB)**

| Pipeline stage | Urdu: "Paris is the capital of France" | Urdu: "Everest is on the Nepal-China border" | English: "Babies are born with more bones than adults" | English paragraph, 4 claims |
|---|---|---|---|---|
| Language detection | 0.00 | 0.00 | 0.00 | 0.00 |
| Translation ur->en (IndicTrans2) | 0.00 (cached) | 10.67 | - | - |
| Qwen decomposition | 12.63 | 14.69 | 14.09 | 33.09 (1 call) |
| Coreference on the input | 0.00 (no pronoun) | 0.00 | 0.00 | 4.47 |
| Claim detector (subjectivity) | 0.82 | 0.52 | 0.45 | 1.09 |
| Corpus retrieval (BM25 + BGE) | 0.11 | 0.26 | 0.08 | 0.30 |
| NLI, all calls (corpus + Wikipedia) | 0.43 | 1.28 | 0.00 | 2.24 |
| Wikipedia fetch (network / disk cache) | - | 2.16 | 0.01 | 0.08 |
| Wikipedia sentence ranking (BGE) | - | 3.98 | 1.24 | 10.77 |
| Wikipedia context coreference | - | 25.85 | 33.67 | 67.54 |
| Relevance (ms-marco) | 0.05 | 0.02 | 0.00 | 0.05 |
| **Total** | **14.2** | **63.0** | **51.1** | **124.3** |

**Configuration B: Qwen off, every other model loaded (still overloaded: 8.17 GB on 6.44 GB)**

| Pipeline stage | Urdu Paris | Urdu Everest | English babies | English paragraph, 4 claims |
|---|---|---|---|---|
| Translation ur->en | 0.00 | 9.20 | - | - |
| Rule decomposer | 0.01 | 0.01 | 0.02 | 0.07 |
| Wikipedia context coreference | - | 24.46 | 31.70 | 71.97 |
| Wikipedia sentence ranking | - | 3.55 | 1.17 | 8.95 |
| **Total** | **0.5** | **41.9** | **34.2** | **92.1** |

**Configuration C: Qwen off and Urdu translators not loaded (everything fits on the GPU)**

| Pipeline stage | English: "Everest is on the Nepal-China border" |
|---|---|
| Claim detector | 0.47 |
| Corpus retrieval + NLI | 0.14 |
| Wikipedia sentence ranking | 0.27 |
| Wikipedia context coreference (8 sentences, one call) | 1.40 |
| Wikipedia NLI | 0.09 |
| **Total** | **2.4** |

What this shows:
- The same Wikipedia context step takes **1.4 s when the models fit** and **24-72 s when the GPU is overloaded**.
- Qwen costs **~13-15 s per input** (33 s for a 4-claim paragraph) on the overloaded GPU. Measured alone on a free
  GPU it produced ~7 tokens/s, so a 2-3 claim answer (~50-70 tokens) plus the ~600-token prompt is still ~6-10 s.
- Urdu translation (IndicTrans2) took ~10 s for one sentence on the overloaded GPU; on a free GPU it was ~0.06 s per
  sentence in the FLORES evaluation.

---

## 5. Architecture: how Qwen is run on a paragraph

**Qwen runs once on the entire input** (the whole paragraph, in English; Urdu input is translated first). It returns
all claims as one JSON list. There is no second per-sentence run.

After that:
1. The input is split into sentences (spaCy) and each sentence gets a subjectivity label (claim detector).
2. Each Qwen claim is placed under the sentence it most likely came from (BGE embedding similarity, one batch).
3. A sentence that received Qwen claims is checked claim by claim; a sentence that received none (e.g. "Who's right?")
   is shown as "no standalone factual claim" and not checked.
4. Each claim then goes through the evidence chain independently: (Urdu corpus for Urdu input) -> English corpus ->
   translated tier -> Wikipedia (only when still "Not Enough Evidence"). The claims are processed one after another,
   not in parallel.

So for a 3-5 claim paragraph: **1 Qwen call**, plus up to 3-5 Wikipedia lookups (each with one batched coreference call).
