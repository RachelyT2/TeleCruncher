import time
import asyncio
from functools import wraps
from src.utils.logging_config import setup_logging

logger = setup_logging()
timings = []  # Optional global list to collect timings

def log_latency(func):
    """
    Log function execution time.
    Supports both synchronous and asynchronous functions.
    Stores last_start_time and last_latency on the wrapper.
    Adds class name if the function is a method.
    """
    is_coroutine = asyncio.iscoroutinefunction(func)

    if is_coroutine:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            cls_name = args[0].__class__.__name__ if args else "Unknown"
            perf_start = time.perf_counter()
            real_start = time.time()
            try:
                return await func(*args, **kwargs)
            finally:
                perf_end = time.perf_counter()
                latency_ms = (perf_end - perf_start) * 1000
                async_wrapper.last_start_time = real_start
                async_wrapper.last_latency = latency_ms
                logger.info(f"[{cls_name}] {func.__name__} executed in {latency_ms:.2f} ms")
                timings.append({
                    "class": cls_name,
                    "func": func.__name__,
                    "duration_ms": latency_ms
                })
        async_wrapper.last_start_time = None
        async_wrapper.last_latency = None
        return async_wrapper
    else:
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            cls_name = args[0].__class__.__name__ if args else "Unknown"
            perf_start = time.perf_counter()
            real_start = time.time()
            try:
                return func(*args, **kwargs)
            finally:
                perf_end = time.perf_counter()
                latency_ms = (perf_end - perf_start) * 1000
                sync_wrapper.last_start_time = real_start
                sync_wrapper.last_latency = latency_ms
                logger.info(f"[{cls_name}] {func.__name__} executed in {latency_ms:.2f} ms")
                timings.append({
                    "class": cls_name,
                    "func": func.__name__,
                    "duration_ms": latency_ms
                })
        sync_wrapper.last_start_time = None
        sync_wrapper.last_latency = None
        return sync_wrapper