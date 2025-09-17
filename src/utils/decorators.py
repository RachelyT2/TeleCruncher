import time
import asyncio
from functools import wraps
from src.utils.logging_config import setup_logging

# Global logger
logger = setup_logging()

# Optional: global list to collect timings
timings = []

def log_latency(func):
    """
    Log function execution time.
    Supports both synchronous and asynchronous functions.
    Adds class name if the function is a method.
    """
    is_coroutine = asyncio.iscoroutinefunction(func)

    if is_coroutine:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            cls_name = args[0].__class__.__name__ if args else "Unknown"
            start_time = time.perf_counter()
            try:
                return await func(*args, **kwargs)
            finally:
                end_time = time.perf_counter()
                latency_ms = (end_time - start_time) * 1000
                logger.info(f"[{cls_name}] {func.__name__} executed in {latency_ms:.2f} ms")
                timings.append({
                    "class": cls_name,
                    "func": func.__name__,
                    "duration_ms": latency_ms
                })
        return async_wrapper
    else:
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            cls_name = args[0].__class__.__name__ if args else "Unknown"
            start_time = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                end_time = time.perf_counter()
                latency_ms = (end_time - start_time) * 1000
                logger.info(f"[{cls_name}] {func.__name__} executed in {latency_ms:.2f} ms")
                timings.append({
                    "class": cls_name,
                    "func": func.__name__,
                    "duration_ms": latency_ms
                })
        return sync_wrapper
