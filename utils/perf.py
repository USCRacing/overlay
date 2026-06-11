import logging
import os
import time
from contextlib import contextmanager


ENABLED = os.environ.get("OVERLAY_PERF", "").lower() in {"1", "true", "yes", "on"}
logger = logging.getLogger("overlay.perf")


def log_timing(label, elapsed_seconds, **fields):
    if not ENABLED:
        return
    detail = " ".join(f"{key}={value}" for key, value in fields.items())
    logger.info("%s %.2fms %s", label, elapsed_seconds * 1000.0, detail)


@contextmanager
def timed(label, **fields):
    if not ENABLED:
        yield
        return
    start = time.perf_counter()
    try:
        yield
    finally:
        log_timing(label, time.perf_counter() - start, **fields)
