"""shared locks for checking several claims at the same time

claims are checked in parallel threads so the slow parts that wait on the network (wikipedia searches and page
fetches) overlap. the models are not meant to be called from several threads at once, so every model call goes
through MODEL_LOCK: the gpu work of two claims is taken in turns, the waiting for wikipedia is not.
"""

import functools
import os
import threading

MODEL_LOCK = threading.RLock ()

DEFAULT_CLAIM_WORKERS = 1

def claim_workers ():
    # claims checked at the same time. the default is one: claim 1 is finished (verdict and all) before claim 2 starts, which is
    # also what the case file shows. the models take turns behind MODEL_LOCK anyway, so on a cpu several workers mostly slow
    # every claim down; FACTLENS_CLAIM_WORKERS=3 overlaps the wikipedia waits of several claims
    try:
        return max (1, int (os.environ.get ("FACTLENS_CLAIM_WORKERS", DEFAULT_CLAIM_WORKERS)))
    except ValueError:
        return DEFAULT_CLAIM_WORKERS

# models are loaded lazily, and loading is not thread-safe (transformers' meta-device loading is process-wide state: two threads loading at
# once give "Cannot copy out of meta tensor" and a model that silently stays missing). every lazy loader goes through load_once: it caches
# like lru_cache (maxsize 1) and no two loads, of the same or of different models, ever run at the same time.
LOAD_LOCK = threading.RLock ()

def load_once (function):
    cached = functools.lru_cache (maxsize = 1) (function)
    @functools.wraps (function)
    def wrapper (*args, **kwargs):
        with LOAD_LOCK:
            return cached (*args, **kwargs)
    wrapper.cache_clear = cached.cache_clear
    wrapper.cache_info = cached.cache_info
    return wrapper
