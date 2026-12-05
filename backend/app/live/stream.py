"""incremental audio decoding for the live module (PyAV)

why: faster-whisper's decode_audio (path) reads the whole file before the first sentence can be transcribed. a viewer of a long
video waits for the entire decode before any result appears, and only then does the fact-checker start. PyAV decodes frame by
frame, so the first utterance reaches the speech model within the first seconds and the checker starts while the rest of the
file is still being read. the samples are mono float32 at 16 kHz, exactly what decode_audio returns (checked against it).

the file is decoded only as fast as the consumer asks for chunks: a slow transcriber never makes the decoder read far ahead, so
even an hour-long video stays bounded (the session's segmenter keeps at most one utterance of audio, and the ASR queue holds
only a couple more while the speech model catches up).
"""

SAMPLE_RATE = 16000


class NoAudioStream (RuntimeError):
    # the container opened but has no audio stream (only video, or a broken file)
    pass


def _frames_of (result):
    # PyAV >= 12 returns a list of frames from AudioResampler.resample; older versions return one frame
    if result is None:
        return []
    if isinstance (result, (list, tuple)):
        return result
    return [result]


def _samples_of (frame):
    # one resampled frame -> float32 mono samples in [-1, 1]
    array = frame.to_ndarray ()
    if array.ndim > 1:
        array = array.reshape (-1)
    return array.astype ("float32") / 32768.0


def _duration_of (container, stream):
    # seconds, from the audio stream when it states one, else from the whole container; None when neither does
    try:
        if stream.duration and stream.time_base:
            return round (float (stream.duration * stream.time_base), 2)
        if container.duration:
            import av
            return round (float (container.duration) / av.time_base, 2)
    except (TypeError, ValueError, ZeroDivisionError):
        pass
    return None


class AudioStream:
    # an open audio stream: chunks () yields the samples as they are decoded; close () releases the container
    def __init__ (self, container, stream, duration = None):
        self._container = container
        self._stream = stream
        self.duration = duration
        self._closed = False

    def chunks (self, chunk_seconds = 0.5):
        # float32 mono samples at 16 kHz, about chunk_seconds long each (the last one may be shorter)
        import av
        import numpy as np
        resampler = av.AudioResampler (format = "s16", layout = "mono", rate = SAMPLE_RATE)
        target = max (1, int (SAMPLE_RATE * chunk_seconds))
        pending, count = [], 0
        try:
            for frame in self._container.decode (self._stream):
                for out in _frames_of (resampler.resample (frame)):
                    samples = _samples_of (out)
                    if samples.size:
                        pending.append (samples)
                        count += samples.size
                if count >= target:
                    yield np.concatenate (pending)
                    pending, count = [], 0
            for out in _frames_of (resampler.resample (None)):
                samples = _samples_of (out)
                if samples.size:
                    pending.append (samples)
                    count += samples.size
            if count:
                yield np.concatenate (pending)
        finally:
            self.close ()

    def close (self):
        if not self._closed:
            self._closed = True
            try:
                self._container.close ()
            except Exception:
                pass


def open_audio (path):
    # an AudioStream for any audio or video file PyAV can decode. raises NoAudioStream when there is no audio track
    import av
    container = av.open (path)
    stream = next ((item for item in container.streams if item.type == "audio"), None)
    if stream is None:
        container.close ()
        raise NoAudioStream ("The file has no audio stream.")
    return AudioStream (container, stream, _duration_of (container, stream))


def probe (path):
    # {"duration": seconds or None} for the progress bar, without decoding the audio. raises NoAudioStream like open_audio
    audio = open_audio (path)
    try:
        return {"duration": audio.duration}
    finally:
        audio.close ()


def read_all (path, should_stop = None):
    # the whole audio of a file as float32 samples, for batch processing (the whole file is read before transcription starts)
    import numpy as np
    audio = open_audio (path)
    pieces = []
    try:
        for chunk in audio.chunks ():
            if should_stop is not None and should_stop ():
                break
            pieces.append (chunk)
    finally:
        audio.close ()
    return np.concatenate (pieces) if pieces else np.zeros (0, dtype = np.float32)
