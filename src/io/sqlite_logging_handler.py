import logging
import threading
import time
import sqlite3
from queue import Queue, Empty

class SQLiteLoggingHandler(logging.Handler):
    def __init__(self, db_path="logs.db", batch_size=50, flush_interval=1.0):
        super().__init__()
        self.db_path = db_path
        self.batch_size = batch_size
        self.flush_interval = flush_interval
        self.queue = Queue()
        self._stop_event = threading.Event()
        
        # Initialize the database and table in the main thread
        self._init_database()
        
        # Thread to handle batch inserts
        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()
    
    def _init_database(self):
        """Initialize the database and create table if it doesn't exist."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                func TEXT,
                level TEXT,
                lineno INTEGER,
                logger TEXT,
                message TEXT,
                module TEXT,
                process INTEGER,
                thread INTEGER,
                time INTEGER
            )
        """)
        conn.commit()
        conn.close()
    def emit(self, record):
        try:
            ts = int(record.created * 1000)  # Unix timestamp ב־ms
            self.queue.put((
                record.funcName,
                record.levelname,
                record.lineno,
                record.name,
                record.getMessage(),
                record.module,
                record.process,
                record.thread,
                ts
            ))
        except Exception:
            self.handleError(record)
        
    # def emit(self, record):
    #     """Add log record to queue for batch processing."""
    #     try:
    #         formatter = self.formatter or logging.Formatter(
    #             fmt="%(message)s",
    #             datefmt="%Y-%m-%d %H:%M:%S"
    #         )
    #         ts = formatter.formatTime(record, formatter.datefmt)
            
    #         self.queue.put((
    #             record.funcName,
    #             record.levelname,
    #             record.lineno,
    #             record.name,
    #             record.getMessage(),
    #             record.module,
    #             record.process,
    #             record.thread,
    #             ts
    #         ))
    #     except Exception:
    #         self.handleError(record)
    
    def _worker(self):
        """Worker thread that processes log records in batches."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        buffer = []
        last_flush = time.time()
        
        try:
            while not self._stop_event.is_set() or not self.queue.empty():
                try:
                    log_item = self.queue.get(timeout=0.1)
                    buffer.append(log_item)
                    self.queue.task_done()
                except Empty:
                    pass
                
                now = time.time()
                if len(buffer) >= self.batch_size or (buffer and now - last_flush >= self.flush_interval):
                    self._flush_buffer(cursor, conn, buffer)
                    buffer.clear()
                    last_flush = now
            
            if buffer:
                self._flush_buffer(cursor, conn, buffer)
                
        except Exception as e:
            print(f"SQLiteLoggingHandler worker error: {e}")
        finally:
            try:
                conn.close()
            except:
                pass
    
    def _flush_buffer(self, cursor, conn, buffer):
        """Flush a buffer of log records to the database."""
        if not buffer:
            return
        try:
            cursor.executemany(
                "INSERT INTO logs (func, level, lineno, logger, message, module, process, thread, time) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                buffer
            )
            conn.commit()
        except sqlite3.Error as e:
            print(f"SQLite error during flush: {e}")
    
    def close(self):
        """Close the handler and stop the worker thread."""
        self._stop_event.set()
        if self.worker_thread.is_alive():
            self.worker_thread.join(timeout=5.0)
        super().close()
