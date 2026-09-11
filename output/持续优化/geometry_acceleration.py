"""Opt-in, scoped memoization of deterministic enclosing-circle geometry.

No rounding, approximate keys, observation changes, or global permanent patch.
One active context per process; controllers already execute serially per process.
"""
import bootstrap
from contextlib import contextmanager
from functools import lru_cache
from threading import Lock
import numpy as np
import geometry3,geometry4,controller,controller4,improvements

_context_lock=Lock()


@contextmanager
def cached_geometry(maxsize=1024):
    if not isinstance(maxsize,int) or maxsize<1:
        raise ValueError('maxsize must be a positive integer')
    if not _context_lock.acquire(blocking=False):
        raise RuntimeError('Only one cache context is allowed per process; use separate processes for parallel runs')
    modules=(geometry3,geometry4,controller,controller4,improvements)
    originals=[m.circle for m in modules]
    compute=geometry3.circle
    @lru_cache(maxsize=maxsize)
    def evaluate(shape,data):
        poly=np.frombuffer(data,dtype=np.float64).reshape(shape)
        c,r=compute(poly)
        return tuple(map(float,c)),r
    def memo(poly):
        p=np.ascontiguousarray(poly,dtype=np.float64)
        c,r=evaluate(p.shape,p.tobytes())
        return np.array(c),r  # caller cannot mutate the stored value
    try:
        for m in modules:m.circle=memo
        yield evaluate.cache_info
    finally:
        for m,original in zip(modules,originals):m.circle=original
        evaluate.cache_clear()
        _context_lock.release()
