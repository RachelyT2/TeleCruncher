import time
import asyncio
from functools import wraps
import logging
import psutil
from tdigest import TDigest
import os
from src.io.sqlite_logging_handler import SQLiteLoggingHandler

logger = logging.getLogger(__name__)
timings = []


def log_latency(func):
    """
    Decorator to measure execution time and log to SQLite.
    Supports sync and async functions and passes all arguments.
    """
    is_coroutine = asyncio.iscoroutinefunction(func)

    def resolve_source_and_class(args):
        """Try to get class name and source from args or from logger handlers."""
        cls_name = "Global"
        source = None

        if args:
            cls_name = getattr(args[0], "__class__", type("Global", (), {})).__name__
            source = getattr(args[0], "source", None)

        # Fallback to handler.source if not defined
        if not source:
            for handler in logging.getLogger().handlers:
                if isinstance(handler, SQLiteLoggingHandler):
                    source = handler.source
                    break

        return cls_name, source or "unknown"

    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        cls_name, source = resolve_source_and_class(args)
        start_time = time.perf_counter()
        real_start = time.time()

        try:
            return await func(*args, **kwargs)
        finally:
            latency_ms = (time.perf_counter() - start_time) * 1000
            logger.info(f"[{cls_name}] {func.__name__} executed in {latency_ms:.2f} ms")

            try:
                for handler in logging.getLogger().handlers:
                    if isinstance(handler, SQLiteLoggingHandler):
                        handler.insert_record("latency_metrics", {
                            "source": source,
                            "class": cls_name,
                            "func": func.__name__,
                            "latency_ms": latency_ms,
                            "time": int(real_start * 1000)
                        })
                        break
            except Exception as e:
                logger.warning(f"Failed to write metrics to SQLite: {e}")

            timings.append({
                "class": cls_name,
                "func": func.__name__,
                "duration_ms": latency_ms
            })

    @wraps(func)
    def sync_wrapper(*args, **kwargs):
        cls_name, source = resolve_source_and_class(args)
        start_time = time.perf_counter()
        real_start = time.time()

        try:
            return func(*args, **kwargs)
        finally:
            latency_ms = (time.perf_counter() - start_time) * 1000
            logger.info(f"[{cls_name}] {func.__name__} executed in {latency_ms:.2f} ms")

            try:
                for handler in logging.getLogger().handlers:
                    if isinstance(handler, SQLiteLoggingHandler):
                        handler.insert_record("latency_metrics", {
                            "source": source,
                            "class": cls_name,
                            "func": func.__name__,
                            "latency_ms": latency_ms,
                            "time": int(real_start * 1000)
                        })
                        break
            except Exception as e:
                logger.warning(f"Failed to write metrics to SQLite: {e}")

            timings.append({
                "class": cls_name,
                "func": func.__name__,
                "duration_ms": latency_ms
            })

    return async_wrapper if is_coroutine else sync_wrapper


def measure_performance(func):
    """
    Decorator to measure latency, memory, throughput, and percentiles (p50/p95/p99).
    Works for synchronous functions.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        # memory measure
        process = psutil.Process(os.getpid())
        mem_before = process.memory_info().rss

        # time measure
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()

        # memory measure after
        mem_after = process.memory_info().rss
        memory_used = (mem_after - mem_before) / 1024**2  # MB

        # Latency
        latency_ms = (end_time - start_time) * 1000

        # Throughput: number of rows in DataFrame
        try:
            num_rows = len(result)
        except TypeError:
            num_rows = 1
        throughput = num_rows / (end_time - start_time) if end_time > start_time else 0

        # Percentiles with t-digest
        td = TDigest()
        try:
            for v in result["value_numeric"]:
                td.update(float(v))
            p50 = td.percentile(50)
            p95 = td.percentile(95)
            p99 = td.percentile(99)
        except (KeyError, TypeError):
            p50 = p95 = p99 = None

        # Safe class name extraction
        cls_name = "Global"
        source = "unknown"
        
        if args:
            cls_name = getattr(args[0], "__class__", type("Unknown", (), {})).__name__
            source = getattr(args[0], "source", "unknown")

        metrics = {
            "latency_ms": latency_ms,
            "throughput_rows_per_sec": throughput,
            "memory_MB": memory_used,
            "p50": p50,
            "p95": p95,
            "p99": p99
        }
        
        logger.info(f"[{cls_name}.{func.__name__}] Metrics: {metrics}")
        
        # Try to write to SQLite
        try:
            for handler in logging.getLogger().handlers:
                if isinstance(handler, SQLiteLoggingHandler):
                    # In decorator
                    handler.insert_record("metrics", {
                        "source": source,
                        "class": cls_name,
                        "func": func.__name__,
                        "latency_ms": latency_ms,
                        "throughput": throughput,
                        "memory_MB": memory_used,
                        "p50": p50,
                        "p95": p95,
                        "p99": p99,
                        "time": int(start_time * 1000)
                    })
                    break
        except Exception as e:
            logger.warning(f"Failed to write metrics to SQLite: {e}")
        
        return result, metrics

    return wrapper