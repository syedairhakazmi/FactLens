"""cuts the audio of a video into utterances at the pauses in the speech

two ways, same settings, same unit (one utterance = one stretch of speech between pauses):

- StreamingSegmenter (the live module's default): the audio arrives in chunks while it is decoded and each complete utterance is
  returned at once, so the speech model and the fact-checker start with the first sentence instead of after the whole file.
  it measures the energy of 32 ms frames with an adaptive noise floor and runs a small state machine (speech starts after voiced
  frames, an utterance ends after a pause at least FACTLENS_LIVE_MIN_SILENCE_MS long, or is cut at FACTLENS_LIVE_MAX_UTTERANCE_S).
  it is O(1) per sample and keeps at most one utterance of audio, so latency and memory stay bounded for a long video.

- split_speech (the whole-file path): faster-whisper's Silero VAD finds the stretches in one pass over the complete audio. kept for
  callers that already hold the audio and as a cross-check; the live session uses the streaming segmenter.

why not fixed chunks either way: Whisper is built for whole utterances. a fixed window cuts words in half and loses the context of a
sentence, and a half sentence cannot be fact-checked.

settings (environment): FACTLENS_LIVE_MIN_SILENCE_MS (default 450: a short pause ends an utterance so claims start while speech continues),
FACTLENS_LIVE_MAX_UTTERANCE_S (streaming default 8, whole-file detector default 25: a shorter live cut so a sentence is
transcribed and checked while the next one is still being spoken)
"""

import os

import numpy as np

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
        min_silence_duration_ms = int (_number ("FACTLENS_LIVE_MIN_SILENCE_MS", 450)),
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

# one analysis frame: 32 ms at 16 kHz, the window Silero VAD itself uses
FRAME = 512

class StreamingSegmenter:
    # feed (chunk) returns the utterances that became complete with this chunk; flush () returns the last one.
    # an utterance's times are seconds from the start of the file and "audio" is its float32 samples
    def __init__ (self, sample_rate = SAMPLE_RATE, min_silence_ms = 450, min_speech_ms = 300, max_utterance_s = 25.0,
                  pad_ms = 200, noise_margin_db = 8.0, floor_db = -50.0):
        self.rate = sample_rate
        self._min_silence = int (sample_rate * min_silence_ms / 1000)
        self._min_speech = int (sample_rate * min_speech_ms / 1000)
        self._max_speech = int (sample_rate * max_utterance_s)
        self._pad = int (sample_rate * pad_ms / 1000)
        self._min_emit = int (sample_rate * 0.05)
        self._margin = float (noise_margin_db)
        self._floor = float (floor_db)
        self._noise_db = -55.0
        self._total = 0                 # samples received so far
        self._carry = np.zeros (0, dtype = np.float32)   # samples not yet forming a whole frame
        self._audio = np.zeros (0, dtype = np.float32)   # samples kept for the utterances still being built
        self._audio_start = 0           # file sample index of self._audio [0]
        self._frame = 0                 # whole frames seen so far
        self._open = False              # an utterance is being built
        self._speech_start = 0          # file sample index where the open utterance's first voiced frame starts
        self._voiced = 0                # voiced samples in the open utterance
        self._last_voiced_end = 0       # file sample index where the last voiced frame of the open utterance ends
        self._emitted = 0               # no utterance starts before this file sample index (they never overlap)
        self._energies = []             # (frame start, db) of the open utterance, to cut a too-long one at its quietest point

    def feed (self, samples):
        samples = np.asarray (samples, dtype = np.float32).reshape (-1)
        if samples.size == 0:
            return []
        self._audio = np.concatenate ([self._audio, samples])
        self._carry = np.concatenate ([self._carry, samples])
        self._total += samples.size
        found = []
        while self._carry.size >= FRAME:
            block, self._carry = self._carry [:FRAME], self._carry [FRAME:]
            start, end = self._frame * FRAME, (self._frame + 1) * FRAME
            self._frame += 1
            item = self._frame_step (start, end, block)
            if item is not None:
                found.append (item)
        self._trim ()
        return found

    def flush (self):
        # the end of the file: an utterance still open after real speech is returned
        found = []
        if self._open and self._voiced >= self._min_speech:
            item = self._slice (self._speech_start - self._pad, self._last_voiced_end + self._pad)
            if item is not None:
                found.append (item)
        self._open = False
        return found

    def _frame_step (self, start, end, block):
        # one 32 ms frame: voiced or not, then the state machine (a completed utterance, or None)
        rms = float (np.sqrt (np.mean (block.astype (np.float64) ** 2)))
        decibels = 20.0 * np.log10 (rms + 1e-9)
        threshold = max (self._floor, self._noise_db + self._margin)
        voiced = decibels >= threshold
        if not voiced:
            # only silence teaches the noise floor; the clamp keeps a quietly hissing file from raising it forever
            self._noise_db = min (-30.0, max (-70.0, 0.98 * self._noise_db + 0.02 * decibels))
        if voiced:
            if not self._open:
                self._open = True
                self._speech_start = start
                self._voiced = 0
                self._energies = []
            self._voiced += end - start
            self._last_voiced_end = end
            self._energies.append ((start, decibels))
            # too long for one Whisper window: cut where the speech is quietest in its last third, so a word is less likely cut
            if end - self._speech_start >= self._max_speech:
                cut = self._quiet_cut ()
                item = self._slice (self._speech_start - self._pad, cut)
                self._energies = [entry for entry in self._energies if entry [0] >= cut]
                self._speech_start = cut
                self._voiced = end - cut
                self._last_voiced_end = end
                return item
            return None
        if not self._open:
            return None
        silence = end - self._last_voiced_end
        if silence < self._min_silence:
            return None
        if self._voiced < self._min_speech:
            self._open = False          # a cough or a door: too short to be a sentence
            return None
        item = self._slice (self._speech_start - self._pad, self._last_voiced_end + self._pad)
        self._open = False
        return item

    def _quiet_cut (self):
        # the start of the quietest frame in the last third of a too-long utterance; the latest one wins a tie (flat energy)
        earliest = self._speech_start + int (self._max_speech * 0.7)
        candidates = [entry for entry in self._energies if entry [0] >= earliest]
        if not candidates:
            return self._last_voiced_end
        cut = min (candidates, key = lambda entry: (entry [1], -entry [0])) [0]
        return cut if cut > self._speech_start else self._last_voiced_end

    def _slice (self, start, end):
        # the utterance [start, end) in file samples as a dict, or None when nothing usable is left after clamping
        start = max (start, self._emitted)
        end = min (end, self._total)
        if end - start < self._min_emit:
            return None
        offset = start - self._audio_start
        if offset < 0:
            # a voiced frame straddled the last chunk boundary: its padding is already dropped, keep what is left
            start, offset = self._audio_start, 0
        audio = self._audio [offset:offset + (end - start)].copy ()
        if audio.size == 0:
            return None
        self._emitted = end
        return {"start": round (start / self.rate, 3), "end": round (end / self.rate, 3), "audio": audio}

    def _trim (self):
        # drop audio that no future utterance can use: before the last emitted end, and before the padding the open utterance (or a
        # speech start in the next chunk) may still need. one extra frame is kept because a frame can straddle two chunks
        if self._open:
            keep = max (self._emitted, self._speech_start - self._pad - FRAME)
        else:
            keep = max (self._emitted, self._total - self._pad - FRAME)
        cut = keep - self._audio_start
        if cut > 0:
            self._audio = self._audio [cut:]
            self._audio_start = keep


def streaming_segmenter ():
    # the live session's segmenter, with the same environment settings as split_speech
    # 450 ms pause is short enough that the next sentence is already being heard while the last one is checked
    return StreamingSegmenter (
        min_silence_ms = _number ("FACTLENS_LIVE_MIN_SILENCE_MS", 450),
        max_utterance_s = _number ("FACTLENS_LIVE_MAX_UTTERANCE_S", 8),
    )
