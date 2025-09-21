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
        wrapper.last_start_time = time.perf_counter()
        try:
            return func(*args, **kwargs)  # Run function
        finally:
            wrapper.last_end_time = time.perf_counter()
            latency_ms = (wrapper.last_end_time - wrapper.last_start_time) * 1000
            wrapper.last_latency = latency_ms  # save in attribute
            logger.info(f"[{func.__name__}] executed in {latency_ms:.2f} ms",
                        stacklevel=2)

    wrapper.last_start_time = None
    wrapper.last_end_time = None
    wrapper.last_latency = None  
    return wrapper
