import time
from functools import wraps
from src.utils.logging_config import setup_logging

# Global logger
logger = setup_logging()

import time
from functools import wraps

def log_latency(func):
    """
    Log function execution time and store it as attribute on the wrapper.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        perf_start = time.perf_counter()
        real_start = time.time()  # real time for logging
        try:
            return func(*args, **kwargs)
        finally:
            perf_end = time.perf_counter()

            # High precision timing with perf_counter
            latency_ms = (perf_end - perf_start) * 1000

            # Save the values
            wrapper.last_start_time = real_start
            wrapper.last_latency = latency_ms
            
            logger.info(f"[{func.__name__}] executed in {latency_ms:.2f} ms",
                        stacklevel=2)

    wrapper.last_start_time = None
    wrapper.last_latency = None
    return wrapper