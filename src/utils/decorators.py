import time
from functools import wraps
from src.utils.logging_config import setup_logging

# Global logger
logger = setup_logging()

def log_latency(func):
    """
    Log function execution time.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.perf_counter()  # Start timer
        try:
            return func(*args, **kwargs)  # Run function
        finally:
            end_time = time.perf_counter()  # End timer
            latency_ms = (end_time - start_time) * 1000
            logger.info(f"[{func.__name__}] executed in {latency_ms:.2f} ms",
                        stacklevel=2)
            
    return wrapper
