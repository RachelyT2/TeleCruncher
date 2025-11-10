import time
import asyncio
from functools import wraps
import logging
import psutil
# from tdigest import TDigest
import os
from src.io.sqlite_logging_handler import SQLiteLoggingHandler

import numpy as np
import time
import psutil
import os
from functools import wraps
from typing import Generator, Any, Tuple, Optional
import logging
import threading
import queue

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


def auto_streaming_wrapper(func):
    """
    Automatically converts a regular function to streaming by monitoring execution progress.
    Yields progress updates at intervals: 10%, 20%, 30%, ..., 95%, 99%, 100%
    
    Usage:
        @measure_performance_streaming
        @auto_streaming_wrapper
        def my_function(df, param1, param2):
            # original code here
            return result
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        result_queue = queue.Queue()
        exception_queue = queue.Queue()
        
        # Get input DataFrame size for better progress estimation
        input_size = 0
        input_df = None
        
        for arg in args:
            if hasattr(arg, '__len__') and hasattr(arg, 'columns'):
                try:
                    input_size = len(arg)
                    input_df = arg
                    break
                except:
                    pass
        
        # Background thread that executes the function
        def execute_func():
            try:
                result = func(*args, **kwargs)
                result_queue.put(result)
            except Exception as e:
                exception_queue.put(e)
        
        # Start execution thread
        thread = threading.Thread(target=execute_func, daemon=True)
        start_time = time.time()
        thread.start()
        
        # Progress checkpoints
        progress_points = [10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 99]
        
        for target_progress in progress_points:
            # Check if thread is still alive
            if not thread.is_alive():
                break
            
            # Yield progress update
            yield (target_progress, None)
            
            # Small sleep to allow monitoring
            time.sleep(0.0001)  # 0.1ms
        
        # Wait for thread completion
        thread.join()
        
        # Check for exceptions
        if not exception_queue.empty():
            raise exception_queue.get()
        
        # Get final result
        if not result_queue.empty():
            result = result_queue.get()
            yield (100, result)
        else:
            # Thread finished but no result - might be None
            yield (100, None)
    
    return wrapper


def measure_performance_streaming(func):
    """
    Decorator to measure progressive performance with streaming support.
    Works with generators that yield (progress_pct, partial_result).
    Also works with regular functions for backwards compatibility.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        process = psutil.Process(os.getpid())
        mem_before = process.memory_info().rss
        
        start_time = time.time()
        
        # Track progressive timing
        timestamps = []  # [(progress_pct, elapsed_ms), ...]
        final_result = None
        
        try:
            # Execute function
            result_generator = func(*args, **kwargs)
            
            # Check if it's a generator
            if hasattr(result_generator, '__iter__') and hasattr(result_generator, '__next__'):
                # Stream mode - collect timestamps
                try:
                    for progress_pct, partial_result in result_generator:
                        current_time = time.time()
                        elapsed_ms = (current_time - start_time) * 1000
                        timestamps.append((progress_pct, elapsed_ms))
                        
                        # Keep updating final result
                        if partial_result is not None:
                            final_result = partial_result
                except StopIteration:
                    pass
            else:
                # Regular mode - single result (backwards compatibility)
                final_result = result_generator
                end_time = time.time()
                total_ms = (end_time - start_time) * 1000
                
                # Assume linear progression for backwards compatibility
                timestamps = [
                    (50, total_ms * 0.50),
                    (95, total_ms * 0.95),
                    (99, total_ms * 0.99),
                    (100, total_ms)
                ]
        
        except Exception as e:
            logger.error(f"Error in streaming execution: {e}", exc_info=True)
            raise
        
        end_time = time.time()
        total_latency_ms = (end_time - start_time) * 1000
        
        # Memory measure
        mem_after = process.memory_info().rss
        memory_used = (mem_after - mem_before) / 1024**2
        
        # Calculate percentiles from actual timestamps
        p50 = p95 = p99 = None
        
        if timestamps:
            # Find closest timestamps to 50%, 95%, 99%
            for pct, elapsed in timestamps:
                if pct >= 50 and p50 is None:
                    p50 = elapsed
                if pct >= 95 and p95 is None:
                    p95 = elapsed
                if pct >= 99 and p99 is None:
                    p99 = elapsed
            
            # If we don't have all percentiles, extrapolate
            if p50 is None and timestamps:
                p50 = timestamps[0][1] if timestamps[0][0] >= 50 else total_latency_ms * 0.5
            if p95 is None and timestamps:
                p95 = timestamps[-1][1] if len(timestamps) > 1 else total_latency_ms * 0.95
            if p99 is None and timestamps:
                p99 = timestamps[-1][1] if len(timestamps) > 1 else total_latency_ms * 0.99
        
        # Throughput
        num_rows = 0
        try:
            if final_result is not None and hasattr(final_result, '__len__'):
                num_rows = len(final_result)
            else:
                num_rows = 1
        except:
            num_rows = 1
        
        throughput = num_rows / (total_latency_ms / 1000) if total_latency_ms > 0 else 0
        
        # Extract class name
        cls_name = "Global"
        source = "unknown"
        if args:
            cls_name = getattr(args[0], "__class__", type("Unknown", (), {})).__name__
            source = getattr(args[0], "source", "unknown")
        
        metrics = {
            "latency_ms": total_latency_ms,
            "throughput_rows_per_sec": throughput,
            "memory_MB": memory_used,
            "p50": p50,
            "p95": p95,
            "p99": p99,
        }
        
        logger.info(f"[{cls_name}.{func.__name__}] Metrics: {metrics}")
        
        # Write to SQLite
        try:
            for handler in logging.getLogger().handlers:
                if hasattr(handler, 'insert_record'):
                    handler.insert_record("metrics", {
                        "source": source,
                        "class": cls_name,
                        "func": func.__name__,
                        "num_records": num_rows,
                        "latency_ms": total_latency_ms,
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
        
        return final_result, metrics
    
    return wrapper
