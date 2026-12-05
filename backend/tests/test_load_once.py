import threading
import time

from app.concurrency import load_once

def test_a_loader_runs_once_even_when_threads_ask_at_the_same_time ():
    calls = []
    @load_once
    def load ():
        calls.append (1)
        time.sleep (0.05)
        return object ()
    results = []
    threads = [threading.Thread (target = lambda: results.append (load ())) for _ in range (8)]
    [t.start () for t in threads]
    [t.join () for t in threads]
    assert len (calls) == 1 and len (set (map (id, results))) == 1

def test_two_different_loaders_never_load_at_the_same_time ():
    active, peak, lock = [0], [0], threading.Lock ()
    def slow_loader ():
        with lock:
            active [0] += 1
            peak [0] = max (peak [0], active [0])
        time.sleep (0.05)
        with lock:
            active [0] -= 1
        return object ()
    first, second = load_once (lambda: slow_loader ()), load_once (lambda: slow_loader ())
    threads = [threading.Thread (target = first), threading.Thread (target = second)]
    [t.start () for t in threads]
    [t.join () for t in threads]
    assert peak [0] == 1

def test_the_cache_can_be_cleared_like_lru_cache ():
    calls = []
    @load_once
    def load ():
        calls.append (1)
        return len (calls)
    assert load () == 1 and load () == 1
    load.cache_clear ()
    assert load () == 2
