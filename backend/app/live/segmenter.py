"""cuts the audio of a video into utterances at the pauses in the speech

why not fixed chunks: Whisper is built for whole utterances. a fixed window cuts words in half and loses the context of a sentence, and
a half sentence cannot be fact-checked. the voice detector that ships with faster-whisper (Silero VAD, runs on the CPU in a fraction of
real time) finds where speech starts and stops, and each stretch between pauses becomes one utterance.

settings (environment): FACTLENS_LIVE_MIN_SILENCE_MS (default 600: a pause at least this long ends an utterance),
FACTLENS_LIVE_MAX_UTTERANCE_S (default 25: Whisper reads 30-second windows, so a longer stretch is cut at its quietest point by the detector)
"""

import os

SAMPLE_RATE = 16000

def _number (name, default):
    try:
        return float (os.environ.get (name, default))
    except ValueError:
        return float (default)

def _speech_timestamps (audio):
    # [{"start": sample, "end": sample}, ...] from the voice detector (a function of its own so the tests can replace it)
    from faster_whisper.vad import get_speech_timestamps, VadOptions
    options = VadOptions (
        min_silence_duration_ms = int (_number ("FACTLENS_LIVE_MIN_SILENCE_MS", 600)),
        max_speech_duration_s = _number ("FACTLENS_LIVE_MAX_UTTERANCE_S", 25),
        min_speech_duration_ms = 300,
        speech_pad_ms = 200,
    )
    return get_speech_timestamps (audio, options, sampling_rate = SAMPLE_RATE)

def merge_short (utterances, min_length = 1.0, max_gap = 1.0, max_length = 25.0):
    # a very short utterance (a clipped word) is joined to the next one when the pause between them is small and the result is not too
    # long: Whisper invents text for audio under about a second
    merged = []
    pending = None
    for item in utterances:
        if pending is None:
            pending = dict (item)
            continue
        short = (pending ["end"] - pending ["start"]) < min_length
        close = (item ["start"] - pending ["end"]) <= max_gap
        fits = (item ["end"] - pending ["start"]) <= max_length
        if short and close and fits:
            pending ["end"] = item ["end"]
        else:
            merged.append (pending)
            pending = dict (item)
    if pending is not None:
        merged.append (pending)
    return merged

def split_speech (audio):
    # [{"start": seconds, "end": seconds, "audio": float32 samples}, ...] in time order
    stamps = _speech_timestamps (audio)
    utterances = [{"start": stamp ["start"] / SAMPLE_RATE, "end": stamp ["end"] / SAMPLE_RATE} for stamp in stamps]
    utterances = merge_short (utterances, max_length = _number ("FACTLENS_LIVE_MAX_UTTERANCE_S", 25))
    for item in utterances:
        item ["audio"] = audio [int (item ["start"] * SAMPLE_RATE):int (item ["end"] * SAMPLE_RATE)]
    return utterances
