"""shared locks for checking several claims at the same time

claims are checked in parallel threads so the slow parts that wait on the network (wikipedia searches and page
fetches) overlap. the models are not meant to be called from several threads at once, so every model call goes
through MODEL_LOCK: the gpu work of two claims is taken in turns, the waiting for wikipedia is not.
"""

import os
import threading

MODEL_LOCK = threading.RLock ()

DEFAULT_CLAIM_WORKERS = 3

def claim_workers ():
    # claims checked at the same time. each claim already runs up to ~5 wikipedia searches at once, so the default stays
    # small to be polite to wikipedia. FACTLENS_CLAIM_WORKERS=1 checks one claim after another
    try:
        return max (1, int (os.environ.get ("FACTLENS_CLAIM_WORKERS", DEFAULT_CLAIM_WORKERS)))
    except ValueError:
        return DEFAULT_CLAIM_WORKERS
