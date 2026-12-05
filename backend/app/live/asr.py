"""Speech recognition for the live module: faster-whisper, local, free

Supports English, Urdu, or auto language detection. Forcing the wrong language (e.g. Urdu on
English speech) makes Whisper hallucinate script and confidence — so the default is auto.

model: the first of large-v3-turbo, small, base that is already in the Hugging Face cache (FACTLENS_LIVE_ASR_MODEL names the one to try
first). it never downloads anything.

device (FACTLENS_LIVE_ASR_DEVICE = auto | gpu | cpu, default auto):
- GPU (int8_float16): measured on this machine, large-v3-turbo transcribed an 11.7 s clip in 0.6-0.7 s (0.05x real time), about 10x faster
  than the CPU (6.6-8.5 s), with the same transcript. it needs about 1 GB of the 6 GB card, which the English models already fill to
  about 4.9 GB. so the module keeps the speech model on the GPU only while it transcribes (a video takes seconds) and frees it
  afterwards (release_gpu_model), and any GPU problem (out of memory, missing library) falls back to the CPU for the rest of the session.
- CPU (int8): large-v3-turbo ran at about 0.4-0.6x real time when nothing else used the CPU, and slower while the checker ran

FACTLENS_LIVE_ASR_THREADS: CPU threads for the CPU model (default: all but 4, so the fact checker keeps some)
"""

import logging

import gc
import os
import threading

import numpy as np

DEFAULT_LANGUAGE = "auto"
URDU_PROMPT = "پاکستان، تاریخ، سائنس، جغرافیہ، سیاست، صحت اور عمومی معلومات پر مبنی مستند بیانات۔"
ENGLISH_PROMPT = "Clear spoken English about technology, industry, science, policy, and current affairs."
MODEL_CHAIN = ("large-v3-turbo", "small", "base")
# below this average word confidence a transcript is shown as "uncertain": names and numbers in it may be wrong
UNCERTAIN_BELOW = 0.55

class NoModel (RuntimeError):
    # none of the speech models is in the local cache (not a runtime failure of a loaded model)
    pass

_MODEL = None
_DEVICE = "cpu"
_FORCE_CPU = False
_LOCK = threading.Lock ()

def threads ():
    try:
        return max (1, int (os.environ ["FACTLENS_LIVE_ASR_THREADS"]))
    except (KeyError, ValueError):
        return max (2, (os.cpu_count () or 4) - 4)

def model_names ():
    first = os.environ.get ("FACTLENS_LIVE_ASR_MODEL", "").strip ()
    return ([first] if first else []) + [name for name in MODEL_CHAIN if name != first]

def normalize_language (language):
    # "auto" | "en" | "ur" (anything else becomes auto)
    choice = (language or DEFAULT_LANGUAGE).strip ().lower ()
    if choice in ("en", "eng", "english"):
        return "en"
    if choice in ("ur", "urd", "urdu"):
        return "ur"
    return "auto"

def _cuda_available ():
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count () > 0
    except Exception:
        return False

def wanted_device ():
    # "gpu" or "cpu": what get_model () will try first.
    # auto stays on the CPU. the fact-checker needs the GPU; putting Whisper on the same card
    # stalls both (the video ends, and no verdict comes back). FACTLENS_LIVE_ASR_DEVICE=gpu opts into the GPU.
    choice = os.environ.get ("FACTLENS_LIVE_ASR_DEVICE", "auto").strip ().lower ()
    if choice == "gpu" and not _FORCE_CPU:
        return "gpu"
    return "cpu"

def device_in_use ():
    return _DEVICE if _MODEL is not None else None

def describe ():
    # for the page: "large-v3-turbo on the GPU"
    if _MODEL is None:
        return "no speech model loaded"
    return _MODEL [1] + " on the " + ("GPU" if _DEVICE == "gpu" else "CPU")

def _load (names, device):
    from faster_whisper import WhisperModel
    errors = []
    for name in names:
        try:
            if device == "gpu":
                return WhisperModel (name, device = "cuda", compute_type = "int8_float16", local_files_only = True), name
            return WhisperModel (name, device = "cpu", compute_type = "int8", cpu_threads = threads (), local_files_only = True), name
        except Exception as exc:
            errors.append (name + ": " + type (exc).__name__)
    raise NoModel ("no speech model is available locally (" + "; ".join (errors) + ")")

def get_model ():
    # (model, name), loaded once from the local cache. raises RuntimeError when none of the models is cached
    global _MODEL, _DEVICE
    with _LOCK:
        if _MODEL is None:
            device = wanted_device ()
            try:
                _MODEL = _load (model_names (), device)
            except NoModel:
                if device != "gpu":
                    raise
                _MODEL = _load (model_names (), "cpu")          # the GPU could not take it: the CPU still can
                device = "cpu"
            _DEVICE = device
        return _MODEL

def preload ():
    # at startup: a CPU model is loaded ahead of the first session; a GPU model is not, the fact-checker needs that memory
    if wanted_device () == "cpu":
        try:
            get_model ()
        except NoModel as exc:
            # not an error for fact-checking text: only the live module needs the speech model, and it says so when a session starts
            logging.getLogger ("factlens").warning ("live speech model not preloaded: %s", exc)

def release_gpu_model ():
    # frees the speech model's GPU memory (the next session loads it again in a few seconds); a CPU model stays loaded
    global _MODEL
    with _LOCK:
        if _MODEL is not None and _DEVICE == "gpu":
            _MODEL = None
            gc.collect ()
            return True
    return False

def _fall_back_to_cpu ():
    global _MODEL, _FORCE_CPU
    with _LOCK:
        _FORCE_CPU = True
        _MODEL = None
        gc.collect ()

def _prompt_for (language):
    if language == "ur":
        return URDU_PROMPT
    if language == "en":
        return ENGLISH_PROMPT
    return None

def beam_size ():
    # 5 is Whisper's accurate setting. FACTLENS_LIVE_ASR_BEAM=1 is the fast setting.
    try:
        return max (1, int (os.environ.get ("FACTLENS_LIVE_ASR_BEAM", "5")))
    except ValueError:
        return 5

def _run (audio, language):
    model, name = get_model ()
    wanted = normalize_language (language)
    # None lets Whisper detect the spoken language — critical for English videos that used to be forced to Urdu
    whisper_language = None if wanted == "auto" else wanted
    segments, info = model.transcribe (
        audio,
        language = whisper_language,
        beam_size = beam_size (),
        vad_filter = False,
        condition_on_previous_text = False,
        temperature = 0.0,
        initial_prompt = _prompt_for (wanted),
        no_speech_threshold = 0.6,
        compression_ratio_threshold = 2.4,
        log_prob_threshold = -1.0,
    )
    detected = getattr (info, "language", None)
    if wanted != "auto":
        spoken = wanted
    elif detected in ("en", "ur"):
        spoken = detected
    else:
        spoken = "en"
    parts, logprobs = [], []
    for segment in segments:
        text = segment.text.strip ()
        if text:
            parts.append (text)
            logprobs.append (segment.avg_logprob)
    confidence = float (np.exp (np.mean (logprobs))) if logprobs else 0.0
    return {
        "text": " ".join (parts),
        "confidence": round (confidence, 2),
        "uncertain": confidence < UNCERTAIN_BELOW,
        "model": name,
        "language": spoken,
    }

def transcribe (audio, language = DEFAULT_LANGUAGE):
    # {"text", "confidence" (0-1), "uncertain", "model", "language"} for one utterance (float32 samples at 16 kHz)
    try:
        return _run (audio, language)
    except NoModel:
        raise
    except Exception:
        if _DEVICE != "gpu" or _MODEL is None:
            raise
        _fall_back_to_cpu ()        # out of GPU memory or a CUDA error in the middle of a session: continue on the CPU
        return _run (audio, language)

def _run_segments (audio, language):
    # the whole audio in one pass: Whisper's own segments keep their sentence boundaries and times, so a pause inside a
    # sentence no longer turns half a sentence into a "question" (the file mode path)
    model, name = get_model ()
    wanted = normalize_language (language)
    whisper_language = None if wanted == "auto" else wanted
    segments, info = model.transcribe (
        audio,
        language = whisper_language,
        beam_size = beam_size (),
        vad_filter = False,
        condition_on_previous_text = True,
        temperature = 0.0,
        initial_prompt = _prompt_for (wanted),
        no_speech_threshold = 0.6,
        compression_ratio_threshold = 2.4,
        log_prob_threshold = -1.0,
    )
    detected = getattr (info, "language", None)
    if wanted != "auto":
        spoken = wanted
    elif detected in ("en", "ur"):
        spoken = detected
    else:
        spoken = "en"
    found = []
    for segment in segments:
        text = (getattr (segment, "text", "") or "").strip ()
        if not text:
            continue
        logprob = getattr (segment, "avg_logprob", None)
        confidence = float (np.exp (logprob)) if logprob is not None else 0.0
        found.append ({
            "start": round (float (getattr (segment, "start", 0.0)), 3),
            "end": round (float (getattr (segment, "end", 0.0)), 3),
            "text": text,
            "confidence": round (confidence, 2),
            "uncertain": confidence < UNCERTAIN_BELOW,
        })
    return {"language": spoken, "model": name, "segments": found}

def transcribe_segments (audio, language = DEFAULT_LANGUAGE):
    # {"language", "model", "segments": [{"start", "end", "text", "confidence", "uncertain"}, ...]} for the whole audio
    try:
        return _run_segments (audio, language)
    except NoModel:
        raise
    except Exception:
        if _DEVICE != "gpu" or _MODEL is None:
            raise
        _fall_back_to_cpu ()
        return _run_segments (audio, language)
